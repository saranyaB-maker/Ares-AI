import json
from typing import Any, Dict
from sqlalchemy.orm import Session
from app.ai.gemini_service import gemini_service
from app.models.orm import (
    AgentExecution,
    DamageAssessment,
    EmergencyFacility,
    EvidenceFile,
    Incident,
    RescueGap,
    Resource,
    ResourceAssignment,
    RiskAssessment,
    SatelliteAnalysis,
    UAVDetection,
)


def build_incident_context_snapshot(db: Session, incident_id: str) -> Dict[str, Any]:
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        return {}

    evidence = db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident_id).all()
    sat = db.query(SatelliteAnalysis).filter(SatelliteAnalysis.incident_id == incident_id).all()
    dets = db.query(UAVDetection).filter(UAVDetection.incident_id == incident_id).all()
    dmgs = db.query(DamageAssessment).filter(DamageAssessment.incident_id == incident_id).all()
    zones = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.incident_id == incident_id)
        .order_by(RiskAssessment.priority_score.desc())
        .all()
    )
    gaps = (
        db.query(RescueGap)
        .filter(RescueGap.incident_id == incident_id)
        .order_by(RescueGap.gap_score.desc())
        .all()
    )
    facs = db.query(EmergencyFacility).filter(EmergencyFacility.incident_id == incident_id).all()
    resources = db.query(Resource).filter(Resource.incident_id == incident_id).all()
    assigns = db.query(ResourceAssignment).filter(ResourceAssignment.incident_id == incident_id).all()
    agents = (
        db.query(AgentExecution)
        .filter(AgentExecution.incident_id == incident_id)
        .order_by(AgentExecution.step_order)
        .all()
    )

    class_counts: Dict[str, int] = {}
    for d in dets:
        class_counts[d.object_class] = class_counts.get(d.object_class, 0) + 1

    return {
        "incident": {
            "id": inc.id,
            "title": inc.title,
            "disaster_type": inc.disaster_type,
            "location_name": inc.location_name,
            "latitude": inc.latitude,
            "longitude": inc.longitude,
            "is_demo": inc.is_demo,
            "status": inc.status,
        },
        "evidence_count": len(evidence),
        "satellite_analyses": [
            {
                "dataset": s.dataset,
                "pre_date": s.pre_acquisition_date,
                "post_date": s.post_acquisition_date,
                "affected_area_sqkm": s.affected_area_sqkm,
                "change_percentage": s.change_percentage,
                "status": s.status,
            }
            for s in sat
        ],
        "detection_totals": class_counts,
        "people_detected_coords": [
            {
                "source": d.source_file,
                "confidence": d.confidence,
                "lat": d.latitude,
                "lon": d.longitude,
                "location_quality": d.location_quality,
            }
            for d in dets
            if d.object_class.lower() == "person"
        ][:15],
        "severe_damage_observations": [
            {
                "target": dm.target_label,
                "severity": dm.severity,
                "is_preliminary": dm.is_preliminary,
                "human_verified": dm.human_verified,
                "provenance": dm.provenance,
            }
            for dm in dmgs
            if dm.severity in ("Severe visible damage", "Possible structural collapse", "Uncertain")
        ][:10],
        "priority_zones": [
            {
                "zone_code": z.zone_code,
                "zone_name": z.zone_name,
                "priority_score": z.priority_score,
                "risk_category": z.risk_category,
                "detected_people": z.detected_people,
                "missing_factors": z.missing_factors_json,
                "recommended_action": z.recommended_action,
            }
            for z in zones[:8]
        ],
        "rescue_gaps": [
            {
                "zone_name": g.zone_name,
                "gap_score": g.gap_score,
                "gap_category": g.gap_category,
                "nearest_facility": g.nearest_facility_name,
                "nearest_km": g.nearest_facility_km,
                "flags": g.flags_json,
            }
            for g in gaps[:6]
        ],
        "facilities_count": len(facs),
        "resources": [
            {
                "name": r.name,
                "category": r.category,
                "available": r.available_quantity,
                "total": r.quantity,
            }
            for r in resources
        ],
        "assignments": [
            {
                "zone": a.zone_name,
                "quantity": a.quantity_assigned,
                "status": a.status,
                "route_km": a.route_distance_km,
            }
            for a in assigns
        ],
        "agent_statuses": [
            {"agent": ag.agent_name, "status": ag.status, "limitations": ag.limitations}
            for ag in agents
        ],
    }


def _deterministic_commander_reply(ctx: Dict[str, Any], question: str) -> str:
    inc = ctx.get("incident", {})
    zones = ctx.get("priority_zones", [])
    gaps = ctx.get("rescue_gaps", [])
    people = ctx.get("people_detected_coords", [])
    dmgs = ctx.get("severe_damage_observations", [])
    assigns = ctx.get("assignments", [])
    q = question.lower()

    demo_tag = "[DEMO MODE] " if inc.get("is_demo") else ""
    header = f"{demo_tag}Deterministic Incident Summary (Gemini AI chat is currently offline/unconfigured):\n\n"

    if "people" in q or "person" in q:
        if not people:
            return header + "No person detections are currently recorded in the database for this incident."
        lines = [
            f"- {p['source']}: confidence {p['confidence']*100:.0f}%, coords=({p['lat']}, {p['lon']}) [{p['location_quality']}]"
            for p in people[:8]
        ]
        return header + f"Recorded {len(people)} person detection(s):\n" + "\n".join(lines)

    if "damage" in q or "building" in q:
        if not dmgs:
            return header + "No severe visible damage or collapse observations are currently recorded."
        lines = [
            f"- {d['target']}: {d['severity']} (Preliminary={d['is_preliminary']}, Verified={d['human_verified']}) — {d['provenance']}"
            for d in dmgs
        ]
        return header + "Recorded damage observations:\n" + "\n".join(lines)

    if "gap" in q or "coverage" in q:
        if not gaps:
            return header + "No Rescue Gap Radar assessments have been computed yet. Run multi-agent analysis first."
        lines = [
            f"- {g['zone_name']}: Gap Score {g['gap_score']}/100 ({g['gap_category']}); flags: {', '.join(g['flags'])}"
            for g in gaps[:4]
        ]
        return header + "Rescue Gap Radar findings (Note: facility presence does not confirm capacity):\n" + "\n".join(lines)

    if "critical" in q or "first" in q or "priority" in q:
        if not zones:
            return header + "No priority zones scored yet. Upload evidence and run Multi-Agent Analysis."
        top = zones[0]
        return (
            header
            + f"Highest priority zone: {top['zone_name']} ({top['zone_code']}) with Priority Score {top['priority_score']}/100 ({top['risk_category']}). "
            + f"Detected people: {top['detected_people']}. Missing factors: {top['missing_factors'] or 'None'}. "
            + f"Recommended action: {top['recommended_action']}"
        )

    top_zone_str = (
        f"{zones[0]['zone_name']} ({zones[0]['priority_score']}/100 {zones[0]['risk_category']})"
        if zones
        else "None scored yet"
    )
    return (
        header
        + f"Incident: {inc.get('title')} ({inc.get('disaster_type')}) at {inc.get('location_name')}.\n"
        + f"- Evidence files: {ctx.get('evidence_count', 0)}\n"
        + f"- Detections: {ctx.get('detection_totals') or 'None'}\n"
        + f"- Top priority zone: {top_zone_str}\n"
        + f"- Mapped emergency facilities: {ctx.get('facilities_count', 0)} (availability unverified)\n"
        + f"- Planned resource assignments: {len(assigns)}\n"
        + "Disclaimer: ARES AI is a decision-support prototype; verify all findings in the field."
    )


async def query_mission_commander(db: Session, incident_id: str, question: str) -> Dict[str, Any]:
    ctx = build_incident_context_snapshot(db, incident_id)
    if not ctx:
        return {"answer": "Incident not found.", "mode": "error", "context_used": False}

    sys_instr = (
        "You are ARES MISSION COMMANDER, an emergency intelligence decision-support assistant. "
        "ONLY cite facts, numbers, coordinates, detections, facilities, and gaps present in the provided JSON context. "
        "NEVER invent casualties, bed availability, team locations, or unrecorded detections. "
        "Always clearly distinguish preliminary/model-detected estimates from verified facts, and note missing data."
    )
    prompt = (
        f"INCIDENT DATABASE CONTEXT:\n{json.dumps(ctx, indent=2)}\n\n"
        f"COMMANDER QUESTION:\n{question}\n\n"
        "Provide a clear, structured, actionable response grounded strictly in the context above."
    )

    res = await gemini_service.generate_text(prompt=prompt, system_instruction=sys_instr)
    if res["ok"] and res["text"]:
        return {
            "answer": res["text"],
            "mode": "gemini",
            "context_used": True,
        }

    return {
        "answer": _deterministic_commander_reply(ctx, question),
        "mode": "deterministic_offline_fallback",
        "gemini_error": res.get("error"),
        "context_used": True,
    }
