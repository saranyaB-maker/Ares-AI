from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.orm import AgentExecution, EvidenceLedgerEntry, RescueRecommendation

router = APIRouter(tags=["Agents & Evidence Ledger"])


@router.get("/api/agents/status")
def get_agents_status(incident_id: str = Query(...), db: Session = Depends(get_db)):
    rows = (
        db.query(AgentExecution)
        .filter(AgentExecution.incident_id == incident_id)
        .order_by(AgentExecution.step_order)
        .all()
    )
    return [
        {
            "id": r.id,
            "incident_id": r.incident_id,
            "agent_name": r.agent_name,
            "agent_role": r.agent_role,
            "step_order": r.step_order,
            "status": r.status,
            "processing_time_ms": r.processing_time_ms,
            "input_summary": r.input_summary,
            "output_json": r.output_json,
            "logs_json": r.logs_json,
            "confidence": r.confidence,
            "limitations": r.limitations,
            "error_message": r.error_message,
            "evidence_refs_json": r.evidence_refs_json,
            "is_demo": r.is_demo,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/api/ledger/{incident_id}")
def get_evidence_ledger(
    incident_id: str,
    limit: int = Query(150, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(EvidenceLedgerEntry)
        .filter(EvidenceLedgerEntry.incident_id == incident_id)
        .order_by(EvidenceLedgerEntry.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "observation": r.observation,
            "source": r.source,
            "method": r.method,
            "model_confidence": r.model_confidence,
            "location_quality": r.location_quality,
            "acquisition_or_timestamp": r.acquisition_or_timestamp,
            "classification": r.classification,
            "verification_status": r.verification_status,
            "reference_id": r.reference_id,
            "is_demo": r.is_demo,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/api/recommendations/{incident_id}")
def get_recommendations(incident_id: str, db: Session = Depends(get_db)):
    rows = (
        db.query(RescueRecommendation)
        .filter(RescueRecommendation.incident_id == incident_id)
        .order_by(RescueRecommendation.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "zone_id": r.zone_id,
            "title": r.title,
            "priority_level": r.priority_level,
            "action_type": r.action_type,
            "summary": r.summary,
            "source_trail_json": r.source_trail_json,
            "status_classification": r.status_classification,
            "confidence": r.confidence,
            "is_demo": r.is_demo,
        }
        for r in rows
    ]
