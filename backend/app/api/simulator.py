from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.orm import Incident, RescueGap, RiskAssessment
from app.models.schemas import SimulatorRequest
from app.simulator.what_if import run_what_if_simulation

router = APIRouter(prefix="/api/simulator", tags=["What-If Rescue Simulator"])


@router.post("/run")
def run_simulator(payload: SimulatorRequest, db: Session = Depends(get_db)):
    inc = db.query(Incident).filter(Incident.id == payload.incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    zones_orm = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.incident_id == payload.incident_id)
        .order_by(RiskAssessment.priority_score.desc())
        .all()
    )
    gaps_orm = (
        db.query(RescueGap)
        .filter(RescueGap.incident_id == payload.incident_id)
        .all()
    )

    zones = [
        {
            "zone_code": z.zone_code,
            "zone_name": z.zone_name,
            "latitude": z.latitude,
            "longitude": z.longitude,
            "priority_score": z.priority_score,
            "risk_category": z.risk_category,
            "detected_people": z.detected_people,
            "accessibility_status": z.accessibility_status,
        }
        for z in zones_orm
    ]
    gaps = [
        {"zone_name": g.zone_name, "gap_score": g.gap_score, "gap_category": g.gap_category}
        for g in gaps_orm
    ]

    if not zones:
        # Provide an explicit empty-zone response rather than inventing fake zones
        return {
            "disclaimer": "No priority zones scored yet. Run Multi-Agent Analysis first.",
            "inputs": payload.model_dump(),
            "selected_plan": None,
            "recommended_plan": None,
            "alternative_plan": None,
            "unaddressed_needs": [],
            "scenario_comparison": [],
            "explanation": "Cannot run simulation without at least one scored priority zone.",
        }

    return run_what_if_simulation(
        zones=zones,
        gaps=gaps,
        rescue_teams=payload.rescue_teams,
        ambulances=payload.ambulances,
        supply_units=payload.supply_units,
        selected_strategy=payload.strategy,
        start_lat=payload.start_lat if payload.start_lat is not None else inc.latitude,
        start_lon=payload.start_lon if payload.start_lon is not None else inc.longitude,
    )
