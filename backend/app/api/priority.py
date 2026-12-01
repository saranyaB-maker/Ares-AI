import json
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.agents.orchestrator import run_multi_agent_pipeline
from app.ai.gemini_service import gemini_service
from app.database.session import get_db
from app.models.orm import RescueGap, RiskAssessment
from app.models.schemas import PriorityRecalculateRequest

router = APIRouter(tags=["Priority Radar & Rescue Gaps"])


def _serialize_zone(z: RiskAssessment) -> dict:
    return {
        "id": z.id,
        "incident_id": z.incident_id,
        "zone_code": z.zone_code,
        "zone_name": z.zone_name,
        "latitude": z.latitude,
        "longitude": z.longitude,
        "radius_m": z.radius_m,
        "priority_score": z.priority_score,
        "risk_category": z.risk_category,
        "weights_json": z.weights_json,
        "factors_json": z.factors_json,
        "missing_factors_json": z.missing_factors_json,
        "detected_people": z.detected_people,
        "damage_observations": z.damage_observations,
        "accessibility_status": z.accessibility_status,
        "recommended_action": z.recommended_action,
        "confidence_score": z.confidence_score,
        "explanation_text": z.explanation_text,
        "supporting_evidence_json": z.supporting_evidence_json,
        "is_demo": z.is_demo,
    }


@router.get("/api/priority-zones")
def list_priority_zones(incident_id: str = Query(...), db: Session = Depends(get_db)):
    rows = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.incident_id == incident_id)
        .order_by(RiskAssessment.priority_score.desc())
        .all()
    )
    return [_serialize_zone(r) for r in rows]


@router.post("/api/priority-zones/recalculate")
async def recalculate_priority_zones(payload: PriorityRecalculateRequest, db: Session = Depends(get_db)):
    weights_dict = payload.weights.model_dump()
    await run_multi_agent_pipeline(db, payload.incident_id, weights=weights_dict)
    rows = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.incident_id == payload.incident_id)
        .order_by(RiskAssessment.priority_score.desc())
        .all()
    )
    return [_serialize_zone(r) for r in rows]


@router.post("/api/priority-zones/{zone_id}/explain")
async def explain_priority_zone(zone_id: str, db: Session = Depends(get_db)):
    """
    'WHY THIS AREA FIRST?' button endpoint.
    Uses Gemini when configured, strictly grounded in recorded evidence and factor contributions.
    Falls back to deterministic factor-contribution breakdown when Gemini is offline.
    """
    z = db.query(RiskAssessment).filter(RiskAssessment.id == zone_id).first()
    if not z:
        raise HTTPException(status_code=404, detail="Priority zone not found")

    fact_payload = {
        "zone_code": z.zone_code,
        "zone_name": z.zone_name,
        "priority_score": z.priority_score,
        "risk_category": z.risk_category,
        "detected_people": z.detected_people,
        "damage_observations": z.damage_observations,
        "accessibility_status": z.accessibility_status,
        "factors": z.factors_json,
        "missing_factors": z.missing_factors_json,
        "supporting_evidence": z.supporting_evidence_json,
    }

    explanation = None
    mode = "deterministic"
    if gemini_service.is_configured():
        prompt = (
            "Explain WHY this disaster zone received this priority ranking in 3-5 clear bullet points. "
            "Cite ONLY the recorded factor contributions, detected people, damage observations, supporting evidence, "
            "and explicitly state any missing factors. Do not invent facts.\n\n"
            f"{json.dumps(fact_payload, indent=2)}"
        )
        res = await gemini_service.generate_text(prompt)
        if res["ok"] and res["text"]:
            explanation = res["text"]
            mode = "gemini"

    if not explanation:
        available_parts = []
        for k, v in (z.factors_json or {}).items():
            if v.get("raw_score") is not None:
                available_parts.append(
                    f"{k.replace('_', ' ').title()}: {v['raw_score']}/100 (effective weight {v['effective_weight']*100:.0f}%, +{v['contribution']} pts)"
                )
        missing_str = ", ".join(m.replace("_", " ") for m in (z.missing_factors_json or [])) or "None"
        explanation = (
            f"Priority Score {z.priority_score}/100 ({z.risk_category}) for {z.zone_name}:\n"
            f"• Evidence Breakdown: {'; '.join(available_parts)}.\n"
            f"• Recorded Observations: {z.detected_people} detected person(s), {z.damage_observations} damage observation(s). "
            f"Accessibility: {z.accessibility_status}.\n"
            f"• Supporting Sources: {', '.join(z.supporting_evidence_json or ['Incident Record'])}.\n"
            f"• Disclosed Missing Factors (excluded, not assumed safe): {missing_str}."
        )

    z.explanation_text = explanation
    db.commit()
    return {"zone_id": z.id, "mode": mode, "explanation": explanation}


@router.get("/api/rescue-gaps")
def list_rescue_gaps(incident_id: str = Query(...), db: Session = Depends(get_db)):
    rows = (
        db.query(RescueGap)
        .filter(RescueGap.incident_id == incident_id)
        .order_by(RescueGap.gap_score.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "incident_id": r.incident_id,
            "zone_id": r.zone_id,
            "zone_name": r.zone_name,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "gap_score": r.gap_score,
            "gap_category": r.gap_category,
            "nearest_facility_name": r.nearest_facility_name,
            "nearest_facility_km": r.nearest_facility_km,
            "road_access_status": r.road_access_status,
            "flags_json": r.flags_json,
            "rationale": r.rationale,
            "availability_disclaimer": r.availability_disclaimer,
            "is_demo": r.is_demo,
        }
        for r in rows
    ]
