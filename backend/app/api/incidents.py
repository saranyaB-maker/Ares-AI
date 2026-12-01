from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.geospatial.facilities_service import discover_nearby_facilities
from app.geospatial.maps_adapter import fetch_weather_context, geocode_location
from app.models.orm import (
    AgentExecution,
    DamageAssessment,
    EmergencyFacility,
    EvidenceFile,
    Incident,
    RescueGap,
    RiskAssessment,
    UAVDetection,
)
from app.models.schemas import IncidentCreateRequest, IncidentOut
from app.services.ledger_service import add_ledger_entry
from app.services.security import require_operator_auth, sanitize_text

router = APIRouter(prefix="/api/incidents", tags=["Incidents"])


@router.post("", response_model=IncidentOut)
async def create_incident(
    payload: IncidentCreateRequest,
    _auth: dict = Depends(require_operator_auth),
    db: Session = Depends(get_db),
):
    """
    One-Minute Disaster Activation:
    Only location_name and disaster_type are mandatory.
    Automatically resolves coordinates, weather, nearby facilities, and initializes timeline.
    """
    now = datetime.now(timezone.utc)
    clean_location = sanitize_text(payload.location_name, 300)
    geo = await geocode_location(clean_location, payload.latitude, payload.longitude)
    lat = geo.get("latitude")
    lon = geo.get("longitude")
    weather = await fetch_weather_context(lat, lon)

    timeline = [
        {
            "stage": "INCIDENT REGISTERED",
            "status": "completed",
            "timestamp": now.isoformat(),
            "detail": f"Disaster type: {payload.disaster_type}",
        },
        {
            "stage": "GEOGRAPHIC ANALYSIS",
            "status": "completed" if geo.get("resolved") else "unavailable",
            "timestamp": now.isoformat(),
            "detail": f"{geo.get('source')} -> ({lat}, {lon})" if geo.get("resolved") else "Coordinates unavailable",
        },
        {
            "stage": "SATELLITE DATA SEARCH",
            "status": "pending",
            "timestamp": now.isoformat(),
            "detail": "Ready for satellite/optical comparison",
        },
    ]

    title = sanitize_text(payload.title, 200) if payload.title else f"{payload.disaster_type.replace('_', ' ').title()} — {clean_location}"
    inc = Incident(
        title=title,
        disaster_type=payload.disaster_type.lower().strip(),
        location_name=geo.get("formatted_address") or clean_location,
        latitude=lat,
        longitude=lon,
        geocoding_source=geo.get("source", "Unavailable"),
        status="active",
        activation_stage="GEOGRAPHIC ANALYSIS" if geo.get("resolved") else "INCIDENT REGISTERED",
        timeline_json=timeline,
        weather_json=weather,
        is_demo=False,
    )
    db.add(inc)
    db.flush()

    add_ledger_entry(
        db=db,
        incident_id=inc.id,
        observation=f"Incident activated: {inc.disaster_type} at {inc.location_name}",
        source="One-Minute Disaster Activation",
        method=geo.get("source", "User input"),
        classification="USER PROVIDED" if payload.latitude is not None else ("ESTIMATED" if geo.get("resolved") else "UNAVAILABLE"),
        location_quality="User-Provided Reference" if payload.latitude is not None else ("Estimated Projection" if geo.get("resolved") else "Location Unavailable"),
        acquisition_or_timestamp=now.isoformat(),
        verification_status="Active operational incident record",
        reference_id=inc.id,
        is_demo=False,
    )

    # Auto-discover nearby emergency facilities if coordinates resolved
    if lat is not None and lon is not None:
        facilities = await discover_nearby_facilities(lat, lon, radius_m=8000)
        for fac in facilities:
            db.add(EmergencyFacility(
                incident_id=inc.id,
                name=fac["name"],
                facility_type=fac["facility_type"],
                latitude=fac["latitude"],
                longitude=fac["longitude"],
                address=fac["address"],
                distance_km=fac["distance_km"],
                travel_time_min=fac["travel_time_min"],
                source=fac["source"],
                availability_note=fac["availability_note"],
                is_demo=False,
            ))

    db.commit()
    db.refresh(inc)
    return inc


@router.get("", response_model=List[IncidentOut])
def list_incidents(
    include_demo: bool = Query(True),
    only_demo: bool = Query(False),
    db: Session = Depends(get_db),
):
    q = db.query(Incident)
    if only_demo:
        q = q.filter(Incident.is_demo == True)  # noqa: E712
    elif not include_demo:
        q = q.filter(Incident.is_demo == False)  # noqa: E712
    return q.order_by(Incident.created_at.desc()).all()


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(incident_id: str, db: Session = Depends(get_db)):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    return inc


@router.get("/{incident_id}/summary")
def get_incident_summary(incident_id: str, db: Session = Depends(get_db)):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    ev_cnt = db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident_id).count()
    det_people = (
        db.query(UAVDetection)
        .filter(UAVDetection.incident_id == incident_id, UAVDetection.object_class == "person")
        .count()
    )
    dmg_cnt = (
        db.query(DamageAssessment)
        .filter(
            DamageAssessment.incident_id == incident_id,
            DamageAssessment.severity.in_(["Minor visible damage", "Severe visible damage", "Possible structural collapse"]),
        )
        .count()
    )
    crit_zones = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.incident_id == incident_id, RiskAssessment.risk_category == "CRITICAL")
        .count()
    )
    fac_cnt = db.query(EmergencyFacility).filter(EmergencyFacility.incident_id == incident_id).count()
    pending_agents = (
        db.query(AgentExecution)
        .filter(AgentExecution.incident_id == incident_id, AgentExecution.status.in_(["pending", "running"]))
        .count()
    )
    gap_cnt = db.query(RescueGap).filter(RescueGap.incident_id == incident_id).count()

    return {
        "incident": IncidentOut.model_validate(inc),
        "metrics": {
            "evidence_processed": ev_cnt,
            "detected_people": det_people,
            "damaged_infrastructure": dmg_cnt,
            "critical_priority_zones": crit_zones,
            "available_facilities": fac_cnt,
            "pending_agent_tasks": pending_agents,
            "rescue_gaps_flagged": gap_cnt,
        },
    }


@router.delete("/{incident_id}")
def delete_incident(
    incident_id: str,
    _auth: dict = Depends(require_operator_auth),
    db: Session = Depends(get_db),
):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    db.delete(inc)
    db.commit()
    return {"deleted": True, "incident_id": incident_id}
