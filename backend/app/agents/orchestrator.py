from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from app.agents.base import AgentInput
from app.agents.damage_agent import DamageAssessmentAgent
from app.agents.evidence_analyst import EvidenceAnalystAgent
from app.agents.geoint_agent import GeointAgent
from app.agents.mission_commander import MissionCommanderAgent
from app.agents.object_detector import ObjectDetectionAgent
from app.agents.response_agent import EmergencyResponseAgent
from app.agents.risk_agent import RiskPrioritisationAgent
from app.models.orm import AgentExecution, Incident


ACTIVATION_STAGES = [
    "INCIDENT REGISTERED",
    "GEOGRAPHIC ANALYSIS",
    "SATELLITE DATA SEARCH",
    "EVIDENCE PROCESSING",
    "AI ASSESSMENT",
    "RISK PRIORITISATION",
    "RESCUE PLANNING",
]


def update_incident_stage(db: Session, incident: Incident, stage: str, detail: str = "") -> None:
    incident.activation_stage = stage
    timeline = list(incident.timeline_json or [])
    now_iso = datetime.now(timezone.utc).isoformat()
    found = False
    for item in timeline:
        if item.get("stage") == stage:
            item["status"] = "completed"
            item["timestamp"] = now_iso
            if detail:
                item["detail"] = detail
            found = True
            break
    if not found:
        timeline.append({"stage": stage, "status": "completed", "timestamp": now_iso, "detail": detail})
    incident.timeline_json = timeline
    db.flush()


async def run_multi_agent_pipeline(
    db: Session,
    incident_id: str,
    weights: Optional[Dict[str, float]] = None,
) -> List[Dict[str, Any]]:
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise ValueError("Incident not found")

    # Remove previous agent execution logs for clean pipeline trace
    db.query(AgentExecution).filter(AgentExecution.incident_id == incident_id).delete()
    db.flush()

    agents = [
        EvidenceAnalystAgent(),
        ObjectDetectionAgent(),
        DamageAssessmentAgent(),
        GeointAgent(),
        RiskPrioritisationAgent(),
        EmergencyResponseAgent(),
    ]

    prior_outputs: List[Dict[str, Any]] = []
    stage_by_step = {
        1: "EVIDENCE PROCESSING",
        3: "AI ASSESSMENT",
        4: "GEOGRAPHIC ANALYSIS",
        5: "RISK PRIORITISATION",
        6: "RESCUE PLANNING",
    }

    for ag in agents:
        ctx: Dict[str, Any] = {}
        if weights and ag.step_order == 5:
            ctx["weights"] = weights

        out = await ag.execute(db, AgentInput(incident_id=incident_id, context=ctx))
        out_dict = out.model_dump()
        prior_outputs.append(out_dict)

        db.add(AgentExecution(
            incident_id=incident_id,
            agent_name=out.agent_name,
            agent_role=out.agent_role,
            step_order=out.step_order,
            status=out.status,
            processing_time_ms=out.processing_time_ms,
            input_summary=out.input_summary,
            output_json=out.output_data,
            logs_json=out.logs,
            confidence=out.confidence,
            limitations=out.limitations,
            error_message=out.error_message,
            evidence_refs_json=out.evidence_refs,
            is_demo=inc.is_demo,
        ))
        if ag.step_order in stage_by_step:
            update_incident_stage(db, inc, stage_by_step[ag.step_order], f"{out.agent_name}: {out.status}")

    # Agent 7: Mission Commander
    commander = MissionCommanderAgent()
    cmd_out = await commander.execute(
        db,
        AgentInput(incident_id=incident_id, context={"prior_outputs": prior_outputs}),
    )
    cmd_dict = cmd_out.model_dump()
    prior_outputs.append(cmd_dict)
    db.add(AgentExecution(
        incident_id=incident_id,
        agent_name=cmd_out.agent_name,
        agent_role=cmd_out.agent_role,
        step_order=cmd_out.step_order,
        status=cmd_out.status,
        processing_time_ms=cmd_out.processing_time_ms,
        input_summary=cmd_out.input_summary,
        output_json=cmd_out.output_data,
        logs_json=cmd_out.logs,
        confidence=cmd_out.confidence,
        limitations=cmd_out.limitations,
        error_message=cmd_out.error_message,
        evidence_refs_json=cmd_out.evidence_refs,
        is_demo=inc.is_demo,
    ))
    update_incident_stage(db, inc, "RESCUE PLANNING", "All 7 specialist agents consolidated")
    db.commit()

    return prior_outputs
