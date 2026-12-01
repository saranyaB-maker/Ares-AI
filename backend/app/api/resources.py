from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.geospatial.routing_service import compute_rescue_route
from app.models.orm import Incident, Resource, ResourceAssignment, RiskAssessment
from app.models.schemas import AssignmentActionRequest, ResourceAssignRequest, ResourceCreateRequest
from app.services.security import require_operator_auth, sanitize_text

router = APIRouter(prefix="/api/resources", tags=["Resource Deployment"])


@router.get("")
def list_resources(incident_id: str = Query(...), db: Session = Depends(get_db)):
    rows = db.query(Resource).filter(Resource.incident_id == incident_id).all()
    return [
        {
            "id": r.id,
            "incident_id": r.incident_id,
            "name": r.name,
            "category": r.category,
            "quantity": r.quantity,
            "available_quantity": r.available_quantity,
            "unit": r.unit,
            "base_location": r.base_location,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "status": r.status,
            "is_demo": r.is_demo,
        }
        for r in rows
    ]


@router.post("")
def create_resource(
    payload: ResourceCreateRequest,
    _auth: dict = Depends(require_operator_auth),
    db: Session = Depends(get_db),
):
    inc = db.query(Incident).filter(Incident.id == payload.incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    res = Resource(
        incident_id=payload.incident_id,
        name=sanitize_text(payload.name, 120),
        category=payload.category.lower().strip(),
        quantity=payload.quantity,
        available_quantity=payload.quantity,
        unit=sanitize_text(payload.unit, 40),
        base_location=sanitize_text(payload.base_location, 180),
        latitude=payload.latitude if payload.latitude is not None else inc.latitude,
        longitude=payload.longitude if payload.longitude is not None else inc.longitude,
        status="available",
        is_demo=inc.is_demo,
    )
    db.add(res)
    db.commit()
    db.refresh(res)
    return res


@router.post("/assign")
async def assign_resource(payload: ResourceAssignRequest, db: Session = Depends(get_db)):
    res = db.query(Resource).filter(Resource.id == payload.resource_id).first()
    if not res:
        raise HTTPException(status_code=404, detail="Resource not found")
    if res.available_quantity < payload.quantity_assigned:
        raise HTTPException(status_code=400, detail="Insufficient available quantity for this resource")

    dest_lat = payload.dest_lat
    dest_lon = payload.dest_lon
    if payload.zone_id and (dest_lat is None or dest_lon is None):
        zone = db.query(RiskAssessment).filter(RiskAssessment.id == payload.zone_id).first()
        if zone:
            dest_lat, dest_lon = zone.latitude, zone.longitude

    route = await compute_rescue_route(res.latitude, res.longitude, dest_lat, dest_lon)
    res.available_quantity -= payload.quantity_assigned
    if res.available_quantity == 0:
        res.status = "assigned"

    assignment = ResourceAssignment(
        incident_id=payload.incident_id,
        resource_id=res.id,
        zone_id=payload.zone_id,
        zone_name=sanitize_text(payload.zone_name, 160),
        quantity_assigned=payload.quantity_assigned,
        status="recommended",
        route_distance_km=route.get("distance_km"),
        route_duration_min=route.get("duration_min"),
        route_geojson=route.get("geometry") or {},
        route_source=route.get("source", "Unavailable"),
        route_safety_note=route.get("safety_note"),
        rationale=payload.rationale or f"Prototype planning assignment of {res.name} to {payload.zone_name}.",
        is_demo=res.is_demo,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment


@router.get("/assignments")
def list_assignments(incident_id: str = Query(...), db: Session = Depends(get_db)):
    rows = db.query(ResourceAssignment).filter(ResourceAssignment.incident_id == incident_id).all()
    return [
        {
            "id": a.id,
            "incident_id": a.incident_id,
            "resource_id": a.resource_id,
            "zone_id": a.zone_id,
            "zone_name": a.zone_name,
            "quantity_assigned": a.quantity_assigned,
            "status": a.status,
            "route_distance_km": a.route_distance_km,
            "route_duration_min": a.route_duration_min,
            "route_geojson": a.route_geojson,
            "route_source": a.route_source,
            "route_safety_note": a.route_safety_note,
            "rationale": a.rationale,
            "approved_by": a.approved_by,
            "is_demo": a.is_demo,
        }
        for a in rows
    ]


@router.patch("/assignments/{assignment_id}")
def update_assignment_status(
    assignment_id: str,
    payload: AssignmentActionRequest,
    _auth: dict = Depends(require_operator_auth),
    db: Session = Depends(get_db),
):
    a = db.query(ResourceAssignment).filter(ResourceAssignment.id == assignment_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Assignment not found")

    if payload.status == "cancelled" and a.status != "cancelled":
        res = db.query(Resource).filter(Resource.id == a.resource_id).first()
        if res:
            res.available_quantity += a.quantity_assigned
            res.status = "available"

    a.status = payload.status
    if payload.zone_id:
        a.zone_id = payload.zone_id
    if payload.zone_name:
        a.zone_name = payload.zone_name
    if payload.approved_by:
        a.approved_by = payload.approved_by

    db.commit()
    db.refresh(a)
    return a
