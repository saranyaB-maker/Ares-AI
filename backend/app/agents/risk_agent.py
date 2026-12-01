from sqlalchemy.orm import Session
from app.agents.base import AgentInput, AgentOutput, BaseAgent
from app.geospatial.priority_radar import build_priority_zones
from app.geospatial.rescue_gaps import analyze_rescue_gaps
from app.models.orm import (
    DamageAssessment,
    EmergencyFacility,
    Incident,
    RescueGap,
    Resource,
    RiskAssessment,
    SatelliteAnalysis,
    UAVDetection,
)
from app.services.ledger_service import add_ledger_entry


class RiskPrioritisationAgent(BaseAgent):
    name = "Risk Prioritisation Agent"
    role = "Multi-Factor Priority Scoring & Gap Radar"
    step_order = 5

    async def run(self, db: Session, agent_input: AgentInput) -> AgentOutput:
        inc_id = agent_input.incident_id
        inc = db.query(Incident).filter(Incident.id == inc_id).first()
        if not inc:
            return AgentOutput(
                agent_name=self.name,
                agent_role=self.role,
                step_order=self.step_order,
                status="failed",
                error_message="Incident not found",
            )

        dets = db.query(UAVDetection).filter(UAVDetection.incident_id == inc_id).all()
        dmgs = db.query(DamageAssessment).filter(DamageAssessment.incident_id == inc_id).all()
        facs = db.query(EmergencyFacility).filter(EmergencyFacility.incident_id == inc_id).all()
        sats = db.query(SatelliteAnalysis).filter(SatelliteAnalysis.incident_id == inc_id).all()
        resources = db.query(Resource).filter(Resource.incident_id == inc_id).all()

        det_dicts = [
            {
                "object_class": d.object_class,
                "confidence": d.confidence,
                "latitude": d.latitude,
                "longitude": d.longitude,
                "source_file": d.source_file,
            }
            for d in dets
        ]
        dmg_dicts = [
            {
                "severity": dm.severity,
                "latitude": dm.latitude,
                "longitude": dm.longitude,
                "provenance": dm.provenance,
            }
            for dm in dmgs
        ]
        fac_dicts = [
            {"name": f.name, "facility_type": f.facility_type, "latitude": f.latitude, "longitude": f.longitude}
            for f in facs
        ]
        sat_dicts = [
            {"status": s.status, "change_percentage": s.change_percentage}
            for s in sats
        ]
        res_dicts = [
            {"available_quantity": r.available_quantity}
            for r in resources
        ]

        weights = agent_input.context.get("weights")
        zones_data = build_priority_zones(
            incident_lat=inc.latitude,
            incident_lon=inc.longitude,
            disaster_type=inc.disaster_type,
            detections=det_dicts,
            damage_assessments=dmg_dicts,
            facilities=fac_dicts,
            satellite_analyses=sat_dicts,
            weights=weights,
        )

        # Replace prior risk assessments and rescue gaps for clean re-scoring
        db.query(RiskAssessment).filter(RiskAssessment.incident_id == inc_id).delete()
        db.query(RescueGap).filter(RescueGap.incident_id == inc_id).delete()
        db.flush()

        saved_zones = []
        for z in zones_data:
            row = RiskAssessment(
                incident_id=inc_id,
                zone_code=z["zone_code"],
                zone_name=z["zone_name"],
                latitude=z["latitude"],
                longitude=z["longitude"],
                radius_m=z["radius_m"],
                priority_score=z["priority_score"],
                risk_category=z["risk_category"],
                weights_json=z["weights_json"],
                factors_json=z["factors_json"],
                missing_factors_json=z["missing_factors_json"],
                detected_people=z["detected_people"],
                damage_observations=z["damage_observations"],
                accessibility_status=z["accessibility_status"],
                recommended_action=z["recommended_action"],
                confidence_score=z["confidence_score"],
                supporting_evidence_json=z["supporting_evidence_json"],
                is_demo=inc.is_demo,
            )
            db.add(row)
            db.flush()
            z["id"] = row.id
            saved_zones.append(z)

            add_ledger_entry(
                db=db,
                incident_id=inc_id,
                observation=f"{z['zone_code']} Priority Score {z['priority_score']}/100 ({z['risk_category']})",
                source=f"Multi-factor fusion ({len(z['supporting_evidence_json'])} source(s))",
                method="Re-normalized Configurable Weight Scoring (missing factors excluded)",
                classification="ESTIMATED",
                location_quality="Estimated Projection" if dets else "User-Provided Reference",
                model_confidence=round(z["confidence_score"] / 100.0, 2),
                verification_status=(
                    f"Missing factors disclosed: {', '.join(z['missing_factors_json'])}"
                    if z["missing_factors_json"]
                    else "All weighted factors observed"
                ),
                reference_id=row.id,
                is_demo=inc.is_demo,
            )

        gaps_data = analyze_rescue_gaps(saved_zones, fac_dicts, res_dicts)
        for g in gaps_data:
            db.add(RescueGap(
                incident_id=inc_id,
                zone_id=g.get("zone_id"),
                zone_name=g["zone_name"],
                latitude=g["latitude"],
                longitude=g["longitude"],
                gap_score=g["gap_score"],
                gap_category=g["gap_category"],
                nearest_facility_name=g["nearest_facility_name"],
                nearest_facility_km=g["nearest_facility_km"],
                road_access_status=g["road_access_status"],
                flags_json=g["flags_json"],
                rationale=g["rationale"],
                availability_disclaimer=g["availability_disclaimer"],
                is_demo=inc.is_demo,
            ))

        db.flush()
        critical_cnt = sum(1 for z in saved_zones if z["risk_category"] == "CRITICAL")
        severe_gap_cnt = sum(1 for g in gaps_data if g["gap_category"] == "SEVERE GAP")

        logs = [
            f"Evaluated {len(saved_zones)} rescue priority zone(s); {critical_cnt} CRITICAL.",
            f"Computed Rescue Gap Radar across {len(gaps_data)} zone(s); {severe_gap_cnt} SEVERE GAP(s).",
        ]

        return AgentOutput(
            agent_name=self.name,
            agent_role=self.role,
            step_order=self.step_order,
            status="completed",
            input_summary={"detections": len(dets), "damages": len(dmgs), "facilities": len(facs)},
            output_data={
                "zones_scored": len(saved_zones),
                "critical_zones": critical_cnt,
                "severe_gaps": severe_gap_cnt,
                "top_zone": saved_zones[0] if saved_zones else None,
            },
            logs=logs,
            confidence=0.80 if saved_zones else 0.30,
            limitations="Unavailable scoring factors are excluded and disclosed rather than assumed safe; census population exposure requires external demographic GIS layers.",
            evidence_refs=[z["id"] for z in saved_zones],
        )
