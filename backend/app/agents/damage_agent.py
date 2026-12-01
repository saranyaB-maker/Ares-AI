from pathlib import Path
from sqlalchemy.orm import Session
from app.agents.base import AgentInput, AgentOutput, BaseAgent
from app.models.orm import DamageAssessment, EvidenceFile, Incident, SatelliteAnalysis
from app.services.ledger_service import add_ledger_entry
from app.vision.damage_assessor import assess_structural_damage


class DamageAssessmentAgent(BaseAgent):
    name = "Damage Assessment Agent"
    role = "Structural & Surface Change Evaluation"
    step_order = 3

    async def run(self, db: Session, agent_input: AgentInput) -> AgentOutput:
        inc_id = agent_input.incident_id
        inc = db.query(Incident).filter(Incident.id == inc_id).first()
        disaster_type = inc.disaster_type if inc else "other"

        images = (
            db.query(EvidenceFile)
            .filter(EvidenceFile.incident_id == inc_id, EvidenceFile.file_type == "image")
            .all()
        )
        sats = db.query(SatelliteAnalysis).filter(SatelliteAnalysis.incident_id == inc_id).all()
        existing = db.query(DamageAssessment).filter(DamageAssessment.incident_id == inc_id).all()

        created = 0
        assessed_ev_ids = {d.evidence_id for d in existing if d.evidence_id}
        refs = []

        for img in images:
            if img.id in assessed_ev_ids or img.is_demo:
                continue
            p = Path(img.file_path)
            if not p.exists():
                continue
            obs_list = assess_structural_damage(p, disaster_type=disaster_type)
            for obs in obs_list:
                row = DamageAssessment(
                    incident_id=inc_id,
                    evidence_id=img.id,
                    target_label=f"{img.original_filename} — {obs['target_label']}",
                    severity=obs["severity"],
                    confidence=obs["confidence"],
                    model_used=obs["model_used"],
                    is_preliminary=obs["is_preliminary"],
                    requires_human_review=obs["requires_human_review"],
                    latitude=img.gps_lat,
                    longitude=img.gps_lon,
                    region_json=obs["region_json"],
                    provenance=obs["provenance"],
                    is_demo=img.is_demo,
                )
                db.add(row)
                add_ledger_entry(
                    db=db,
                    incident_id=inc_id,
                    observation=f"{obs['severity']} ({obs['target_label']})",
                    source=f"Image: {img.original_filename}",
                    method=obs["model_used"],
                    classification="REQUIRES VERIFICATION" if obs["requires_human_review"] else "MODEL DETECTED",
                    location_quality="Verified Metadata" if img.gps_lat is not None else "Location Unavailable",
                    model_confidence=obs["confidence"],
                    acquisition_or_timestamp=img.capture_timestamp or str(img.uploaded_at),
                    verification_status="Preliminary visual assessment — human review required",
                    reference_id=img.id,
                    is_demo=img.is_demo,
                )
                created += 1
            refs.append(img.id)

        db.flush()
        all_dmg = db.query(DamageAssessment).filter(DamageAssessment.incident_id == inc_id).all()
        sev_counts = {}
        for d in all_dmg:
            sev_counts[d.severity] = sev_counts.get(d.severity, 0) + 1

        sat_summary = [
            f"{s.dataset}: {s.change_percentage}% surface change (~{s.affected_area_sqkm} sq km)"
            for s in sats
            if s.status == "completed"
        ]

        logs = [
            f"Evaluated {len(images)} visual image(s) and {len(sats)} satellite scene(s).",
            f"Newly recorded {created} preliminary damage observation(s); total {len(all_dmg)}.",
            f"Severity breakdown: {sev_counts or 'None'}.",
        ]

        return AgentOutput(
            agent_name=self.name,
            agent_role=self.role,
            step_order=self.step_order,
            status="completed",
            input_summary={"images": len(images), "satellite_analyses": len(sats)},
            output_data={
                "new_damage_observations": created,
                "total_damage_observations": len(all_dmg),
                "severity_distribution": sev_counts,
                "satellite_change_notes": sat_summary,
                "preliminary_flag": True,
            },
            logs=logs,
            confidence=0.48 if all_dmg else 0.35,
            limitations=(
                "Without a validated structural-collapse neural classifier, visual damage assessments are preliminary "
                "heuristics and MUST undergo human review. Visual change does not prove structural damage."
            ),
            evidence_refs=refs,
        )
