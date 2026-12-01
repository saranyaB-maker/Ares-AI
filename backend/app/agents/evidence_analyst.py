from sqlalchemy.orm import Session
from app.agents.base import AgentInput, AgentOutput, BaseAgent
from app.models.orm import EvidenceFile, SatelliteAnalysis


class EvidenceAnalystAgent(BaseAgent):
    name = "Evidence Analyst"
    role = "Evidence Triage & Metadata Integrity"
    step_order = 1

    async def run(self, db: Session, agent_input: AgentInput) -> AgentOutput:
        inc_id = agent_input.incident_id
        files = db.query(EvidenceFile).filter(EvidenceFile.incident_id == inc_id).all()
        sats = db.query(SatelliteAnalysis).filter(SatelliteAnalysis.incident_id == inc_id).all()

        by_category = {}
        missing_gps = []
        verified_gps = []
        refs = []

        for f in files:
            by_category[f.category] = by_category.get(f.category, 0) + 1
            refs.append(f.id)
            if f.gps_lat is not None and f.gps_lon is not None:
                verified_gps.append(f.original_filename)
            elif f.file_type in ("image", "video"):
                missing_gps.append(f.original_filename)

        missing_gaps = []
        if not files:
            missing_gaps.append("No UAV/ground evidence uploaded yet")
        if not sats:
            missing_gaps.append("No satellite comparison run recorded")
        if missing_gps:
            missing_gaps.append(f"{len(missing_gps)} visual file(s) lack EXIF GPS coordinates")

        logs = [
            f"Catalogued {len(files)} evidence file(s) and {len(sats)} satellite analysis record(s).",
            f"Categories: {by_category or 'None'}.",
            f"Verified EXIF GPS files: {len(verified_gps)}; Missing GPS: {len(missing_gps)}.",
        ]

        return AgentOutput(
            agent_name=self.name,
            agent_role=self.role,
            step_order=self.step_order,
            status="completed",
            input_summary={"evidence_files": len(files), "satellite_records": len(sats)},
            output_data={
                "total_evidence_files": len(files),
                "total_satellite_runs": len(sats),
                "categories": by_category,
                "verified_gps_files": verified_gps,
                "missing_gps_files": missing_gps,
                "missing_data_flags": missing_gaps,
            },
            logs=logs,
            confidence=0.95 if files or sats else 0.4,
            limitations=(
                "Metadata completeness depends on camera EXIF headers; files lacking GNSS require manual map reference."
                if missing_gps
                else "All uploaded visual files contained usable metadata or none uploaded."
            ),
            evidence_refs=refs,
        )
