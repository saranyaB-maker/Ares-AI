from sqlalchemy.orm import Session
from app.agents.base import AgentInput, AgentOutput, BaseAgent
from app.geospatial.facilities_service import discover_nearby_facilities
from app.models.orm import EmergencyFacility, Incident, UAVDetection


class GeointAgent(BaseAgent):
    name = "GEOINT Agent"
    role = "Spatial Coordinates, Map Layers & Facility Discovery"
    step_order = 4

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

        existing_facs = db.query(EmergencyFacility).filter(EmergencyFacility.incident_id == inc_id).all()
        discovered_new = 0

        if not existing_facs and inc.latitude is not None and inc.longitude is not None and not inc.is_demo:
            fac_list = await discover_nearby_facilities(inc.latitude, inc.longitude, radius_m=8000)
            for f in fac_list:
                db.add(EmergencyFacility(
                    incident_id=inc_id,
                    name=f["name"],
                    facility_type=f["facility_type"],
                    latitude=f["latitude"],
                    longitude=f["longitude"],
                    address=f["address"],
                    distance_km=f["distance_km"],
                    travel_time_min=f["travel_time_min"],
                    source=f["source"],
                    availability_note=f["availability_note"],
                    is_demo=inc.is_demo,
                ))
                discovered_new += 1
            db.flush()

        all_facs = db.query(EmergencyFacility).filter(EmergencyFacility.incident_id == inc_id).all()
        dets = db.query(UAVDetection).filter(UAVDetection.incident_id == inc_id).all()
        georef_stats = {}
        for d in dets:
            georef_stats[d.location_quality] = georef_stats.get(d.location_quality, 0) + 1

        fac_by_type = {}
        for f in all_facs:
            fac_by_type[f.facility_type] = fac_by_type.get(f.facility_type, 0) + 1

        logs = [
            f"Incident coordinates: ({inc.latitude}, {inc.longitude}) via {inc.geocoding_source}.",
            f"Emergency facilities mapped: {len(all_facs)} ({fac_by_type or 'None found'}). Newly discovered: {discovered_new}.",
            f"Detection georeferencing quality breakdown: {georef_stats or 'No detections'}.",
        ]

        return AgentOutput(
            agent_name=self.name,
            agent_role=self.role,
            step_order=self.step_order,
            status="completed",
            input_summary={"lat": inc.latitude, "lon": inc.longitude, "detections": len(dets)},
            output_data={
                "coordinates_resolved": inc.latitude is not None and inc.longitude is not None,
                "facilities_mapped": len(all_facs),
                "facilities_by_type": fac_by_type,
                "georeferencing_quality": georef_stats,
            },
            logs=logs,
            confidence=0.88 if inc.latitude is not None else 0.25,
            limitations="Facility discovery confirms geographic presence only; bed capacity, crew status, and road passability are unverified.",
            evidence_refs=[inc.id],
        )
