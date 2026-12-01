from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.geospatial.facilities_service import discover_nearby_facilities
from app.geospatial.georeferencer import evaluate_georef_accuracy, project_pixel_to_ground
from app.geospatial.maps_adapter import search_location_suggestions
from app.geospatial.routing_service import compute_rescue_route
from app.models.orm import EmergencyFacility, GeospatialRecord, Incident
from app.models.schemas import GeorefEvaluateRequest

router = APIRouter(prefix="/api/geospatial", tags=["Geospatial & Georeferencing"])


class RouteRequest(BaseModel):
    origin_lat: float = Field(..., ge=-90, le=90)
    origin_lon: float = Field(..., ge=-180, le=180)
    dest_lat: float = Field(..., ge=-90, le=90)
    dest_lon: float = Field(..., ge=-180, le=180)


class AccuracyBatchRequest(BaseModel):
    samples: List[Dict[str, float]] = Field(default_factory=list)


@router.get("/search")
async def search_locations(q: str = Query(..., min_length=2)):
    return await search_location_suggestions(q)


@router.get("/records")
def get_geospatial_records(
    incident_id: str = Query(...),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(GeospatialRecord)
        .filter(GeospatialRecord.incident_id == incident_id)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "incident_id": r.incident_id,
            "record_type": r.record_type,
            "name": r.name,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "geometry_geojson": r.geometry_geojson,
            "properties_json": r.properties_json,
            "source": r.source,
            "location_quality": r.location_quality,
            "is_demo": r.is_demo,
        }
        for r in rows
    ]


@router.get("/facilities")
async def get_facilities(
    incident_id: str = Query(...),
    refresh: bool = Query(False),
    db: Session = Depends(get_db),
):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    if refresh and inc.latitude is not None and inc.longitude is not None and not inc.is_demo:
        db.query(EmergencyFacility).filter(EmergencyFacility.incident_id == incident_id).delete()
        discovered = await discover_nearby_facilities(inc.latitude, inc.longitude)
        for f in discovered:
            db.add(EmergencyFacility(
                incident_id=incident_id,
                name=f["name"],
                facility_type=f["facility_type"],
                latitude=f["latitude"],
                longitude=f["longitude"],
                address=f["address"],
                distance_km=f["distance_km"],
                travel_time_min=f["travel_time_min"],
                source=f["source"],
                availability_note=f["availability_note"],
                is_demo=inc.is_demo,
            ))
        db.commit()

    facs = db.query(EmergencyFacility).filter(EmergencyFacility.incident_id == incident_id).all()
    return [
        {
            "id": f.id,
            "name": f.name,
            "facility_type": f.facility_type,
            "latitude": f.latitude,
            "longitude": f.longitude,
            "address": f.address,
            "distance_km": f.distance_km,
            "travel_time_min": f.travel_time_min,
            "source": f.source,
            "availability_note": f.availability_note,
            "is_demo": f.is_demo,
        }
        for f in facs
    ]


@router.post("/route")
async def calculate_route(payload: RouteRequest):
    return await compute_rescue_route(
        origin_lat=payload.origin_lat,
        origin_lon=payload.origin_lon,
        dest_lat=payload.dest_lat,
        dest_lon=payload.dest_lon,
    )


@router.post("/project")
def project_single_point(payload: GeorefEvaluateRequest) -> Dict[str, Any]:
    proj = project_pixel_to_ground(
        uav_lat=payload.uav_lat,
        uav_lon=payload.uav_lon,
        altitude_m=payload.altitude_m,
        image_width=payload.image_width,
        image_height=payload.image_height,
        pixel_x=payload.bbox_cx,
        pixel_y=payload.bbox_cy,
        focal_length_mm=payload.focal_length_mm,
        sensor_width_mm=payload.sensor_width_mm,
        pitch_deg=payload.pitch_deg,
        roll_deg=payload.roll_deg,
        yaw_deg=payload.yaw_deg,
    )
    eval_res = None
    if (
        proj.get("latitude") is not None
        and payload.ground_truth_lat is not None
        and payload.ground_truth_lon is not None
    ):
        eval_res = evaluate_georef_accuracy([{
            "est_lat": proj["latitude"],
            "est_lon": proj["longitude"],
            "gt_lat": payload.ground_truth_lat,
            "gt_lon": payload.ground_truth_lon,
        }])
    return {"projection": proj, "accuracy_evaluation": eval_res}


@router.post("/evaluate-accuracy")
def evaluate_accuracy_batch(payload: AccuracyBatchRequest):
    return evaluate_georef_accuracy(payload.samples)
