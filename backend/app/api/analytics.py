from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database.session import get_db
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

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/overview")
def get_command_overview(
    include_demo: bool = Query(True),
    db: Session = Depends(get_db),
):
    inc_q = db.query(Incident)
    if not include_demo:
        inc_q = inc_q.filter(Incident.is_demo == False)  # noqa: E712
    incidents = inc_q.order_by(Incident.created_at.desc()).all()
    inc_ids = [i.id for i in incidents]

    if not inc_ids:
        return {
            "total_active_incidents": 0,
            "critical_priority_zones": 0,
            "detected_people": 0,
            "damaged_infrastructure": 0,
            "evidence_processed": 0,
            "available_facilities": 0,
            "pending_agent_tasks": 0,
            "latest_updates": [],
        }

    crit_zones = db.query(RiskAssessment).filter(
        RiskAssessment.incident_id.in_(inc_ids),
        RiskAssessment.risk_category == "CRITICAL",
    ).count()
    people = db.query(UAVDetection).filter(
        UAVDetection.incident_id.in_(inc_ids),
        UAVDetection.object_class == "person",
    ).count()
    damaged = db.query(DamageAssessment).filter(
        DamageAssessment.incident_id.in_(inc_ids),
        DamageAssessment.severity.in_(["Minor visible damage", "Severe visible damage", "Possible structural collapse"]),
    ).count()
    ev_cnt = db.query(EvidenceFile).filter(EvidenceFile.incident_id.in_(inc_ids)).count()
    fac_cnt = db.query(EmergencyFacility).filter(EmergencyFacility.incident_id.in_(inc_ids)).count()
    pending_agents = db.query(AgentExecution).filter(
        AgentExecution.incident_id.in_(inc_ids),
        AgentExecution.status.in_(["pending", "running"]),
    ).count()

    return {
        "total_active_incidents": sum(1 for i in incidents if i.status == "active"),
        "critical_priority_zones": crit_zones,
        "detected_people": people,
        "damaged_infrastructure": damaged,
        "evidence_processed": ev_cnt,
        "available_facilities": fac_cnt,
        "pending_agent_tasks": pending_agents,
        "latest_updates": [
            {
                "id": i.id,
                "title": i.title,
                "disaster_type": i.disaster_type,
                "location_name": i.location_name,
                "activation_stage": i.activation_stage,
                "is_demo": i.is_demo,
                "updated_at": i.updated_at,
            }
            for i in incidents[:6]
        ],
    }


@router.get("/incident/{incident_id}")
def get_incident_analytics(incident_id: str, db: Session = Depends(get_db)):
    dets = db.query(UAVDetection).filter(UAVDetection.incident_id == incident_id).all()
    zones = db.query(RiskAssessment).filter(RiskAssessment.incident_id == incident_id).all()
    dmgs = db.query(DamageAssessment).filter(DamageAssessment.incident_id == incident_id).all()
    agents = db.query(AgentExecution).filter(AgentExecution.incident_id == incident_id).order_by(AgentExecution.step_order).all()
    ev = db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident_id).all()
    res = db.query(Resource).filter(Resource.incident_id == incident_id).all()
    assigns = db.query(ResourceAssignment).filter(ResourceAssignment.incident_id == incident_id).all()
    sats = db.query(SatelliteAnalysis).filter(SatelliteAnalysis.incident_id == incident_id).all()
    gaps = db.query(RescueGap).filter(RescueGap.incident_id == incident_id).all()

    def _count_by(items, key_fn):
        d = {}
        for x in items:
            k = key_fn(x)
            d[k] = d.get(k, 0) + 1
        return [{"name": k, "value": v} for k, v in d.items()]

    return {
        "detection_distribution": _count_by(dets, lambda x: x.object_class),
        "priority_distribution": _count_by(zones, lambda x: x.risk_category),
        "damage_distribution": _count_by(dmgs, lambda x: x.severity),
        "evidence_status": _count_by(ev, lambda x: x.processing_status),
        "resource_allocation": [
            {"name": r.name, "available": r.available_quantity, "assigned": max(0, r.quantity - r.available_quantity)}
            for r in res
        ],
        "agent_execution": [
            {"agent": a.agent_name, "ms": a.processing_time_ms, "status": a.status, "confidence": round(a.confidence * 100, 1)}
            for a in agents
        ],
        "geographic_risk": [
            {"zone": z.zone_code, "priority": z.priority_score, "people": z.detected_people}
            for z in zones
        ],
        "rescue_gaps": [
            {"zone": g.zone_name[:22], "gap_score": g.gap_score}
            for g in gaps
        ],
        "satellite_change": [
            {"dataset": s.dataset[:24], "change_pct": s.change_percentage, "area_sqkm": s.affected_area_sqkm}
            for s in sats
        ],
        "assignments_count": len(assigns),
    }
