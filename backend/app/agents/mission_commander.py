import json
from sqlalchemy.orm import Session
from app.agents.base import AgentInput, AgentOutput, BaseAgent
from app.ai.gemini_service import gemini_service
from app.models.orm import Incident


class MissionCommanderAgent(BaseAgent):
    name = "Mission Commander"
    role = "Multi-Agent Consolidation & Situation Briefing"
    step_order = 7

    async def run(self, db: Session, agent_input: AgentInput) -> AgentOutput:
        inc_id = agent_input.incident_id
        inc = db.query(Incident).filter(Incident.id == inc_id).first()
        prior_outputs = agent_input.context.get("prior_outputs", [])

        consolidated = {
            "incident_id": inc_id,
            "location": inc.location_name if inc else "Unknown",
            "disaster_type": inc.disaster_type if inc else "unknown",
            "is_demo": inc.is_demo if inc else False,
            "agent_summaries": [
                {
                    "agent": o.get("agent_name"),
                    "status": o.get("status"),
                    "output": o.get("output_data"),
                    "limitations": o.get("limitations"),
                }
                for o in prior_outputs
            ],
        }

        # Try Gemini for natural-language executive briefing grounded strictly in consolidated JSON
        briefing_text = None
        llm_mode = "deterministic"
        if gemini_service.is_configured():
            prompt = (
                "Generate a concise, high-precision emergency situation briefing (max 220 words) from the verified "
                "multi-agent outputs below. Highlight top priority zones, rescue gaps, missing information, and "
                "explicitly state that this is decision-support requiring field verification.\n\n"
                f"{json.dumps(consolidated, indent=2)}"
            )
            res = await gemini_service.generate_text(prompt=prompt)
            if res["ok"] and res["text"]:
                briefing_text = res["text"]
                llm_mode = "gemini"

        if not briefing_text:
            risk_out = next((o["output_data"] for o in prior_outputs if o.get("agent_name") == "Risk Prioritisation Agent"), {})
            det_out = next((o["output_data"] for o in prior_outputs if o.get("agent_name") == "Object Detection Agent"), {})
            resp_out = next((o["output_data"] for o in prior_outputs if o.get("agent_name") == "Emergency Response Agent"), {})
            top_zone = risk_out.get("top_zone")
            top_str = (
                f"{top_zone['zone_code']} ({top_zone['priority_score']}/100 {top_zone['risk_category']})"
                if top_zone
                else "No zones scored"
            )
            briefing_text = (
                f"ARES MISSION BRIEFING — {inc.location_name if inc else inc_id} ({inc.disaster_type.upper() if inc else ''}). "
                f"Detections: {det_out.get('total_detections', 0)} object(s). "
                f"Priority Zones: {risk_out.get('zones_scored', 0)} evaluated ({risk_out.get('critical_zones', 0)} CRITICAL; top: {top_str}). "
                f"Severe Rescue Gaps: {risk_out.get('severe_gaps', 0)}. "
                f"Response Plan: {resp_out.get('recommendations_generated', 0)} recommendation(s), "
                f"{resp_out.get('proposed_assignments', 0)} proposed assignment(s). "
                "NOTE: Preliminary decision-support summary; verify detections, structural damage, and routes on site."
            )

        logs = [
            f"Consolidated outputs from {len(prior_outputs)} upstream specialist agents.",
            f"Situation briefing generated via mode='{llm_mode}'.",
        ]

        return AgentOutput(
            agent_name=self.name,
            agent_role=self.role,
            step_order=self.step_order,
            status="completed",
            input_summary={"upstream_agents": len(prior_outputs)},
            output_data={
                "briefing_mode": llm_mode,
                "situation_briefing": briefing_text,
                "consolidated_metrics": {
                    "agents_completed": sum(1 for o in prior_outputs if o.get("status") == "completed"),
                    "agents_failed": sum(1 for o in prior_outputs if o.get("status") == "failed"),
                },
            },
            logs=logs,
            confidence=0.86,
            limitations="Consolidated briefing reflects only available database evidence and unverified preliminary assessments.",
            evidence_refs=[inc_id],
        )
