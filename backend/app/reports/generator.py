import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session
from app.config.settings import settings
from app.models.orm import (
    AgentExecution,
    DamageAssessment,
    EmergencyFacility,
    EvidenceFile,
    GeospatialRecord,
    Incident,
    RescueGap,
    ResourceAssignment,
    RiskAssessment,
    SatelliteAnalysis,
    UAVDetection,
)


def generate_mission_reports(db: Session, incident_id: str) -> Dict[str, Any]:
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise ValueError("Incident not found")

    evidence = db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident_id).all()
    satellites = db.query(SatelliteAnalysis).filter(SatelliteAnalysis.incident_id == incident_id).all()
    detections = db.query(UAVDetection).filter(UAVDetection.incident_id == incident_id).all()
    damages = db.query(DamageAssessment).filter(DamageAssessment.incident_id == incident_id).all()
    geo_recs = db.query(GeospatialRecord).filter(GeospatialRecord.incident_id == incident_id).all()
    zones = db.query(RiskAssessment).filter(RiskAssessment.incident_id == incident_id).order_by(RiskAssessment.priority_score.desc()).all()
    gaps = db.query(RescueGap).filter(RescueGap.incident_id == incident_id).order_by(RescueGap.gap_score.desc()).all()
    facilities = db.query(EmergencyFacility).filter(EmergencyFacility.incident_id == incident_id).all()
    assignments = db.query(ResourceAssignment).filter(ResourceAssignment.incident_id == incident_id).all()
    agents = db.query(AgentExecution).filter(AgentExecution.incident_id == incident_id).order_by(AgentExecution.step_order).all()

    out_dir = settings.processed_path / "reports" / incident_id
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    # 1. CSV Export with exact PART 19 columns
    csv_path = out_dir / f"ares_detections_{incident_id}_{ts}.csv"
    zone_top_level = zones[0].risk_category if zones else "UNASSESSED"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "incident_id",
            "object_class",
            "confidence",
            "latitude",
            "longitude",
            "bounding_box",
            "source_file",
            "timestamp",
            "georeferencing_status",
            "priority_level",
        ])
        for d in detections:
            writer.writerow([
                d.incident_id,
                d.object_class,
                round(d.confidence, 4),
                d.latitude if d.latitude is not None else "",
                d.longitude if d.longitude is not None else "",
                json.dumps([d.bbox_x1, d.bbox_y1, d.bbox_x2, d.bbox_y2]),
                d.source_file,
                d.timestamp_sec,
                d.location_quality,
                d.priority_level or zone_top_level,
            ])

    # 2. GeoJSON Export (strict [longitude, latitude] coordinate order!)
    geojson_path = out_dir / f"ares_geospatial_{incident_id}_{ts}.geojson"
    features: List[Dict[str, Any]] = []

    if inc.latitude is not None and inc.longitude is not None:
        features.append({
            "type": "Feature",
            "properties": {
                "feature_type": "incident_origin",
                "incident_id": inc.id,
                "title": inc.title,
                "disaster_type": inc.disaster_type,
                "location_name": inc.location_name,
                "is_demo": inc.is_demo,
            },
            "geometry": {
                "type": "Point",
                "coordinates": [float(inc.longitude), float(inc.latitude)],
            },
        })

    for d in detections:
        if d.latitude is not None and d.longitude is not None:
            features.append({
                "type": "Feature",
                "properties": {
                    "feature_type": "uav_detection",
                    "object_class": d.object_class,
                    "confidence": d.confidence,
                    "source_file": d.source_file,
                    "georeferencing_status": d.location_quality,
                    "priority_level": d.priority_level,
                    "is_demo": d.is_demo,
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(d.longitude), float(d.latitude)],
                },
            })

    for z in zones:
        features.append({
            "type": "Feature",
            "properties": {
                "feature_type": "priority_zone",
                "zone_code": z.zone_code,
                "zone_name": z.zone_name,
                "priority_score": z.priority_score,
                "risk_category": z.risk_category,
                "detected_people": z.detected_people,
                "missing_factors": z.missing_factors_json,
                "is_demo": z.is_demo,
            },
            "geometry": {
                "type": "Point",
                "coordinates": [float(z.longitude), float(z.latitude)],
            },
        })

    for g in gaps:
        features.append({
            "type": "Feature",
            "properties": {
                "feature_type": "rescue_gap",
                "zone_name": g.zone_name,
                "gap_score": g.gap_score,
                "gap_category": g.gap_category,
                "flags": g.flags_json,
                "is_demo": g.is_demo,
            },
            "geometry": {
                "type": "Point",
                "coordinates": [float(g.longitude), float(g.latitude)],
            },
        })

    for fac in facilities:
        features.append({
            "type": "Feature",
            "properties": {
                "feature_type": "emergency_facility",
                "name": fac.name,
                "facility_type": fac.facility_type,
                "distance_km": fac.distance_km,
                "availability_note": fac.availability_note,
            },
            "geometry": {
                "type": "Point",
                "coordinates": [float(fac.longitude), float(fac.latitude)],
            },
        })

    for sat in satellites:
        if sat.geojson_overlay and isinstance(sat.geojson_overlay, dict):
            for feat in sat.geojson_overlay.get("features", []):
                features.append(feat)

    for rec in geo_recs:
        if rec.geometry_geojson and rec.geometry_geojson.get("type"):
            features.append({
                "type": "Feature",
                "properties": {
                    "feature_type": rec.record_type,
                    "name": rec.name,
                    "source": rec.source,
                },
                "geometry": rec.geometry_geojson,
            })

    geojson_obj = {
        "type": "FeatureCollection",
        "metadata": {
            "incident_id": inc.id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "is_demo": inc.is_demo,
            "disclaimer": "ARES AI decision-support prototype export. Verify coordinates and hazards in field.",
        },
        "features": features,
    }
    with open(geojson_path, "w", encoding="utf-8") as f:
        json.dump(geojson_obj, f, indent=2)

    # 3. Professional PDF Report via ReportLab
    pdf_path = out_dir / f"ares_mission_report_{incident_id}_{ts}.pdf"
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("AresTitle", parent=styles["Heading1"], fontSize=16, textColor=colors.HexColor("#0f172a"), spaceAfter=6)
    h2_style = ParagraphStyle("AresH2", parent=styles["Heading2"], fontSize=11, textColor=colors.HexColor("#0369a1"), spaceBefore=10, spaceAfter=4)
    body_style = ParagraphStyle("AresBody", parent=styles["Normal"], fontSize=9, leading=13, textColor=colors.HexColor("#1e293b"))

    demo_banner = " [SYNTHETIC DEMONSTRATION DATA]" if inc.is_demo else ""
    elements: List[Any] = [
        Paragraph(f"ARES AI — DISASTER INTELLIGENCE & RESCUE REPORT{demo_banner}", title_style),
        Paragraph(f"<b>Incident ID:</b> {inc.id} &nbsp;|&nbsp; <b>Category:</b> {inc.disaster_type.upper()} &nbsp;|&nbsp; <b>Location:</b> {inc.location_name}", body_style),
        Paragraph(f"<b>Coordinates:</b> ({inc.latitude}, {inc.longitude}) [{inc.geocoding_source}] &nbsp;|&nbsp; <b>Generated:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", body_style),
        Spacer(1, 8),
        Paragraph("<b>IMPORTANT PROTOTYPE DISCLAIMER:</b> ARES AI is a decision-support prototype and not a replacement for trained emergency responders or official emergency coordination. Facility existence does not confirm bed/crew availability; suggested routes are not verified safe.", body_style),
    ]

    # Section: Evidence & Satellite
    elements.append(Paragraph("1. Evidence & Satellite Analysis Summary", h2_style))
    elements.append(Paragraph(f"Uploaded/Recorded Evidence Files: {len(evidence)} | Satellite Runs: {len(satellites)}", body_style))
    for sat in satellites[:3]:
        elements.append(Paragraph(
            f"- Dataset: {sat.dataset} | Pre: {sat.pre_acquisition_date} vs Post: {sat.post_acquisition_date} | "
            f"Method: {sat.index_method} | Change: {sat.change_percentage}% (~{sat.affected_area_sqkm} sq km). "
            f"Note: {sat.uncertainty_note}",
            body_style,
        ))

    # Section: Detections & Damage
    elements.append(Paragraph("2. UAV Object Detections & Damage Observations", h2_style))
    class_counts: Dict[str, int] = {}
    for d in detections:
        class_counts[d.object_class] = class_counts.get(d.object_class, 0) + 1
    elements.append(Paragraph(f"Total Object Detections: {len(detections)} | Breakdown: {class_counts or 'None'}", body_style))
    elements.append(Paragraph(f"Damage Observations: {len(damages)} (Preliminary assessments require human review unless verified).", body_style))

    # Section: Priority Zones Table
    elements.append(Paragraph("3. Rescue Priority Radar Zones", h2_style))
    if zones:
        z_rows = [["Zone", "Score", "Category", "People", "Missing Factors", "Recommended Action"]]
        for z in zones[:8]:
            z_rows.append([
                z.zone_code,
                f"{z.priority_score:.1f}",
                z.risk_category,
                str(z.detected_people),
                ", ".join(z.missing_factors_json or [])[:35] or "None",
                z.recommended_action[:55],
            ])
        t = Table(z_rows, colWidths=[50, 40, 62, 40, 115, 210])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        elements.append(t)
    else:
        elements.append(Paragraph("No priority zones generated yet.", body_style))

    # Section: Rescue Gaps & Facilities
    elements.append(Paragraph("4. Rescue Gap Radar & Nearby Facilities", h2_style))
    elements.append(Paragraph(f"Discovered Nearby Facilities: {len(facilities)} (presence only; capacity unverified).", body_style))
    for g in gaps[:5]:
        elements.append(Paragraph(
            f"- {g.zone_name}: Gap Score {g.gap_score}/100 ({g.gap_category}) | Nearest: {g.nearest_facility_name or 'None'} ({g.nearest_facility_km or 'N/A'} km) | {g.rationale}",
            body_style,
        ))

    # Section: Resource Deployment & Routes
    elements.append(Paragraph("5. Recommended Resource Deployment & Routes", h2_style))
    if assignments:
        for a in assignments[:8]:
            elements.append(Paragraph(
                f"- Target: {a.zone_name} | Qty: {a.quantity_assigned} | Status: {a.status} | "
                f"Route: {a.route_distance_km or 'N/A'} km / {a.route_duration_min or 'N/A'} min | {a.route_safety_note}",
                body_style,
            ))
    else:
        elements.append(Paragraph("No resource assignments recorded.", body_style))

    # Section: Multi-Agent Execution Summary
    elements.append(Paragraph("6. Multi-Agent Execution Summary", h2_style))
    for ag in agents:
        elements.append(Paragraph(
            f"- {ag.agent_name} ({ag.agent_role}): {ag.status.upper()} in {ag.processing_time_ms} ms. Limitations: {ag.limitations}",
            body_style,
        ))

    doc.build(elements)

    return {
        "pdf_path": str(pdf_path),
        "csv_path": str(csv_path),
        "geojson_path": str(geojson_path),
        "summary_json": {
            "evidence_count": len(evidence),
            "detections_count": len(detections),
            "priority_zones_count": len(zones),
            "rescue_gaps_count": len(gaps),
            "facilities_count": len(facilities),
            "assignments_count": len(assignments),
            "geojson_features": len(features),
        },
    }
