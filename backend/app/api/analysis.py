from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.agents.orchestrator import run_multi_agent_pipeline
from app.database.session import get_db
from app.models.orm import AgentExecution, DamageAssessment, Incident, UAVDetection
from app.models.schemas import DamageAssessmentOut, DamageReviewRequest, DetectionOut
from app.services.security import require_operator_auth, validate_safe_id

router = APIRouter(tags=["Analysis & Detections"])


class StartAnalysisRequest(BaseModel):
    incident_id: str


@router.post("/api/analysis/start")
async def start_analysis(
    payload: StartAnalysisRequest,
    _auth: dict = Depends(require_operator_auth),
    db: Session = Depends(get_db),
):
    validate_safe_id(payload.incident_id, "incident_id")
    inc = db.query(Incident).filter(Incident.id == payload.incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    results = await run_multi_agent_pipeline(db, inc.id)
    return {
        "incident_id": inc.id,
        "status": "completed",
        "agents": results,
    }


@router.get("/api/analysis/{incident_id}/status")
def get_analysis_status(incident_id: str, db: Session = Depends(get_db)):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    agents = (
        db.query(AgentExecution)
        .filter(AgentExecution.incident_id == incident_id)
        .order_by(AgentExecution.step_order)
        .all()
    )
    return {
        "incident_id": inc.id,
        "activation_stage": inc.activation_stage,
        "timeline": inc.timeline_json,
        "agents_count": len(agents),
        "completed": sum(1 for a in agents if a.status == "completed"),
        "failed": sum(1 for a in agents if a.status == "failed"),
    }


@router.get("/api/detections", response_model=List[DetectionOut])
def list_detections(
    incident_id: str = Query(...),
    object_class: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(UAVDetection).filter(UAVDetection.incident_id == incident_id)
    if object_class and object_class.lower() != "all":
        q = q.filter(UAVDetection.object_class == object_class.lower())
    return q.order_by(UAVDetection.created_at.desc()).all()


@router.get("/api/damage/{incident_id}", response_model=List[DamageAssessmentOut])
def list_damage_assessments(incident_id: str, db: Session = Depends(get_db)):
    return (
        db.query(DamageAssessment)
        .filter(DamageAssessment.incident_id == incident_id)
        .order_by(DamageAssessment.created_at.desc())
        .all()
    )


@router.patch("/api/damage/{damage_id}/review", response_model=DamageAssessmentOut)
def human_review_damage(
    damage_id: str,
    payload: DamageReviewRequest,
    _auth: dict = Depends(require_operator_auth),
    db: Session = Depends(get_db),
):
    validate_safe_id(damage_id, "damage_id")
    row = db.query(DamageAssessment).filter(DamageAssessment.id == damage_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Damage observation not found")
    row.severity = payload.severity
    row.human_verified = payload.human_verified
    row.requires_human_review = not payload.human_verified
    row.is_preliminary = not payload.human_verified
    row.human_reviewer_notes = payload.human_reviewer_notes
    db.commit()
    db.refresh(row)
    return row
