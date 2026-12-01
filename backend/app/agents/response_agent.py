from sqlalchemy.orm import Session
from app.agents.base import AgentInput, AgentOutput, BaseAgent
from app.geospatial.routing_service import compute_rescue_route
from app.models.orm import (
    Incident,
    RescueGap,
    RescueRecommendation,
    Resource,
    ResourceAssignment,
    RiskAssessment,
)


class EmergencyResponseAgent(BaseAgent):
    name = "Emergency Response Agent"
    role = "Resource Allocation & Route Planning"
    step_order = 6

    async def run(self, db: Session, agent_input: AgentInput) -> AgentOutput:
        inc_id = agent_input.incident_id
        inc = db.query(Incident).filter(Incident.id == inc_id).first()
        zones = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.incident_id == inc_id)
            .order_by(RiskAssessment.priority_score.desc())
            .all()
        )
        gaps = (
            db.query(RescueGap)
            .filter(RescueGap.incident_id == inc_id)
            .order_by(RescueGap.gap_score.desc())
            .all()
        )
        resources = db.query(Resource).filter(Resource.incident_id == inc_id).all()

        # Clear unapproved automatic recommendations before regenerating
        db.query(RescueRecommendation).filter(RescueRecommendation.incident_id == inc_id).delete()
        db.query(ResourceAssignment).filter(
            ResourceAssignment.incident_id == inc_id,
            ResourceAssignment.status == "recommended",
        ).delete()
        db.flush()

        recommendations = []
        assignments_created = 0
        route_count = 0

        for idx, z in enumerate(zones[:5]):
            rec_title = f"Dispatch & Reconnaissance Plan: {z.zone_code}"
            summary = (
                f"Zone {z.zone_name} scored {z.priority_score}/100 ({z.risk_category}). "
                f"People detected: {z.detected_people}; Damage observations: {z.damage_observations}. "
                f"Action: {z.recommended_action}."
            )
            rec = RescueRecommendation(
                incident_id=inc_id,
                zone_id=z.id,
                title=rec_title,
                priority_level=z.risk_category,
                action_type="Targeted Rescue & Field Verification",
                summary=summary,
                source_trail_json=z.supporting_evidence_json or [],
                status_classification="REQUIRES VERIFICATION",
                confidence=round(z.confidence_score / 100.0, 2),
                is_demo=inc.is_demo if inc else False,
            )
            db.add(rec)
            recommendations.append(rec_title)

            # Match available resources to top priority zones
            avail_res = [r for r in resources if r.available_quantity > 0]
            if avail_res and idx < len(avail_res):
                res_obj = avail_res[idx]
                route = await compute_rescue_route(
                    origin_lat=res_obj.latitude or (inc.latitude if inc else None),
                    origin_lon=res_obj.longitude or (inc.longitude if inc else None),
                    dest_lat=z.latitude,
                    dest_lon=z.longitude,
                )
                if route.get("available"):
                    route_count += 1
                db.add(ResourceAssignment(
                    incident_id=inc_id,
                    resource_id=res_obj.id,
                    zone_id=z.id,
                    zone_name=z.zone_name,
                    quantity_assigned=1,
                    status="recommended",
                    route_distance_km=route.get("distance_km"),
                    route_duration_min=route.get("duration_min"),
                    route_geojson=route.get("geometry") or {},
                    route_source=route.get("source", "Unavailable"),
                    route_safety_note=route.get("safety_note"),
                    rationale=f"Prototype recommendation matching {res_obj.name} ({res_obj.category}) to {z.zone_code} ({z.risk_category}).",
                    is_demo=inc.is_demo if inc else False,
                ))
                assignments_created += 1

        resource_gaps = []
        if not resources:
            resource_gaps.append("No emergency resources entered for this incident yet.")
        if gaps and gaps[0].gap_score >= 65:
            resource_gaps.append(f"High coverage deficit in {gaps[0].zone_name} (Gap Score {gaps[0].gap_score}/100).")

        db.flush()
        logs = [
            f"Generated {len(recommendations)} rescue recommendation(s).",
            f"Proposed {assignments_created} resource allocation plan(s) with {route_count} computed route(s).",
            f"Resource gap alerts: {resource_gaps or 'None'}",
        ]

        return AgentOutput(
            agent_name=self.name,
            agent_role=self.role,
            step_order=self.step_order,
            status="completed",
            input_summary={"zones": len(zones), "available_resources": len(resources)},
            output_data={
                "recommendations_generated": len(recommendations),
                "proposed_assignments": assignments_created,
                "routes_computed": route_count,
                "resource_gaps": resource_gaps,
            },
            logs=logs,
            confidence=0.78 if recommendations else 0.40,
            limitations="All deployments are prototype recommendations requiring human approval; routes are NOT verified safe against debris/flooding.",
            evidence_refs=[z.id for z in zones[:5]],
        )
