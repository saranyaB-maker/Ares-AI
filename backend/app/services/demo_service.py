from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List
import cv2
import numpy as np
from sqlalchemy.orm import Session
from app.agents.orchestrator import run_multi_agent_pipeline
from app.config.settings import settings
from app.geospatial.georeferencer import georeference_detection
from app.models.orm import (
    DamageAssessment,
    EmergencyFacility,
    EvidenceFile,
    GeospatialRecord,
    Incident,
    Resource,
    SatelliteAnalysis,
    UAVDetection,
)
from app.reports.generator import generate_mission_reports
from app.satellite.analyzer import run_satellite_comparison
from app.services.ledger_service import add_ledger_entry
from app.vision.detector import detect_objects_in_image, draw_detections_on_frame


def _generate_demo_satellite_pair(demo_dir: Path) -> tuple[Path, Path]:
    """Generate clean synthetic pre/post flood satellite-style imagery for offline demo."""
    demo_dir.mkdir(parents=True, exist_ok=True)
    pre_path = demo_dir / "demo_sentinel2_pre_flood.png"
    post_path = demo_dir / "demo_sentinel2_post_flood.png"

    h, w = 512, 640
    # Pre-disaster: green vegetation, urban grid, narrow blue river channel
    rng = np.random.default_rng(42)
    pre = np.zeros((h, w, 3), dtype=np.uint8)
    pre[:, :] = (46, 98, 52)  # BGR green terrain
    noise = rng.integers(-12, 12, (h, w, 3), dtype=np.int16)
    pre = np.clip(pre.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    # Urban road grid & rooftops
    for x in range(80, 560, 60):
        cv2.line(pre, (x, 60), (x, 460), (135, 140, 145), 4)
    for y in range(80, 440, 55):
        cv2.line(pre, (70, y), (570, y), (135, 140, 145), 4)
    for bx in range(95, 530, 60):
        for by in range(95, 410, 55):
            cv2.rectangle(pre, (bx, by), (bx + 28, by + 22), (175, 180, 190), -1)

    # Normal river channel
    pts = np.array([[0, 320], [180, 300], [360, 340], [520, 310], [640, 330]], np.int32)
    cv2.polylines(pre, [pts], False, (150, 105, 45), 24)

    # Post-disaster: expanded turbid floodwater inundating lower & central sectors
    post = pre.copy()
    flood_poly1 = np.array([[0, 240], [220, 215], [410, 260], [640, 235], [640, 512], [0, 512]], np.int32)
    flood_overlay = post.copy()
    cv2.fillPoly(flood_overlay, [flood_poly1], (140, 115, 65))  # Turbid floodwater BGR
    cv2.circle(flood_overlay, (260, 185), 72, (135, 110, 60), -1)
    cv2.circle(flood_overlay, (465, 200), 58, (135, 110, 60), -1)
    post = cv2.addWeighted(post, 0.25, flood_overlay, 0.75, 0)

    cv2.imwrite(str(pre_path), pre)
    cv2.imwrite(str(post_path), post)
    return pre_path, post_path


def _generate_demo_uav_image(demo_dir: Path) -> Path:
    """Create a synthetic UAV nadir aerial frame showing flooded street, rooftops, vehicles, and people."""
    demo_dir.mkdir(parents=True, exist_ok=True)
    uav_path = demo_dir / "demo_uav_nadir_sectorA.jpg"
    h, w = 720, 1280
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :] = (118, 104, 72)  # Muddy floodwater base

    # Elevated road strip & damaged bridge
    cv2.rectangle(img, (120, 240), (1160, 340), (110, 115, 120), -1)
    cv2.line(img, (120, 290), (1160, 290), (210, 210, 210), 2)

    # Flooded rooftops
    cv2.rectangle(img, (210, 110), (430, 225), (150, 155, 165), -1)
    cv2.rectangle(img, (540, 400), (800, 575), (145, 150, 160), -1)
    cv2.rectangle(img, (900, 120), (1120, 225), (155, 145, 140), -1)

    # Stranded vehicles & people silhouettes
    cv2.rectangle(img, (260, 260), (355, 310), (50, 90, 200), -1)   # car 1
    cv2.rectangle(img, (720, 255), (840, 320), (210, 210, 220), -1) # truck
    cv2.circle(img, (320, 165), 11, (40, 50, 235), -1)              # person on roof 1
    cv2.circle(img, (355, 170), 11, (40, 190, 245), -1)             # person on roof 2
    cv2.circle(img, (650, 475), 11, (50, 70, 240), -1)              # person on roof 3

    cv2.putText(
        img,
        "SYNTHETIC DEMO UAV FRAME | ALT 85m | NADIR",
        (24, 42),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.75,
        (240, 248, 255),
        2,
        cv2.LINE_AA,
    )
    cv2.imwrite(str(uav_path), img)
    return uav_path


def reset_demo_data(db: Session) -> int:
    """Delete all clearly marked demo incidents and cascaded child records."""
    demo_incidents = db.query(Incident).filter(Incident.is_demo == True).all()  # noqa: E712
    count = len(demo_incidents)
    for inc in demo_incidents:
        db.delete(inc)
    db.commit()
    return count


async def launch_live_demo(db: Session) -> Dict[str, Any]:
    """
    Launch a clean, isolated, clearly labelled Flood Disaster Demonstration.
    Uses real YOLO if weights exist, otherwise loads explicitly labelled sample detections.
    """
    # Clear previous demo run so demo stays crisp and isolated from real incidents
    reset_demo_data(db)

    now = datetime.now(timezone.utc)
    base_lat, base_lon = 26.1852, 91.7458

    inc = Incident(
        title="[DEMO] Brahmaputra Flood Emergency — Guwahati Sector",
        disaster_type="flood",
        location_name="Guwahati Riverfront Flood Basin, Assam (DEMO)",
        latitude=base_lat,
        longitude=base_lon,
        geocoding_source="DEMO Reference Coordinates",
        status="active",
        activation_stage="INCIDENT REGISTERED",
        timeline_json=[
            {"stage": "INCIDENT REGISTERED", "status": "completed", "timestamp": now.isoformat(), "detail": "Synthetic demo incident initialized"},
        ],
        weather_json={
            "available": True,
            "source": "DEMO Weather Snapshot",
            "temperature_c": 27.4,
            "precipitation_mm": 42.5,
            "wind_speed_kmh": 24.0,
            "humidity_pct": 91,
        },
        is_demo=True,
    )
    db.add(inc)
    db.flush()

    demo_dir = settings.processed_path / "demo" / inc.id
    pre_path, post_path = _generate_demo_satellite_pair(demo_dir)
    uav_path = _generate_demo_uav_image(demo_dir)

    # 1. Satellite Analysis (Real NDWI-proxy & heatmap computation on synthetic demo pair)
    sat_res = run_satellite_comparison(
        incident_id=inc.id,
        disaster_type="flood",
        lat=base_lat,
        lon=base_lon,
        pre_image_path=pre_path,
        post_image_path=post_path,
        pre_date=(now - timedelta(days=38)).strftime("%Y-%m-%d"),
        post_date=(now - timedelta(days=1)).strftime("%Y-%m-%d"),
        dataset="Sentinel-2 L2A (DEMO Synthetic Scene)",
        aoi_radius_km=3.0,
    )
    sat_row = SatelliteAnalysis(
        incident_id=inc.id,
        dataset=sat_res["dataset"],
        pre_acquisition_date=sat_res["pre_acquisition_date"],
        post_acquisition_date=sat_res["post_acquisition_date"],
        is_historical=True,
        index_method=sat_res["index_method"],
        affected_area_sqkm=sat_res["affected_area_sqkm"],
        change_percentage=sat_res["change_percentage"],
        mean_index_delta=sat_res["mean_index_delta"],
        alignment_status=sat_res["alignment_status"],
        pre_image_path=sat_res["pre_image_path"],
        post_image_path=sat_res["post_image_path"],
        diff_heatmap_path=sat_res["diff_heatmap_path"],
        flood_overlay_path=sat_res["flood_overlay_path"],
        geojson_overlay=sat_res["geojson_overlay"],
        uncertainty_note="[DEMO] " + sat_res["uncertainty_note"],
        status=sat_res["status"],
        is_demo=True,
    )
    db.add(sat_row)
    add_ledger_entry(
        db=db,
        incident_id=inc.id,
        observation=f"[DEMO] Potential flooded surface change ({sat_res['change_percentage']}% / ~{sat_res['affected_area_sqkm']} sq km)",
        source="DEMO Sentinel-2 Scene Pair",
        method=sat_res["index_method"],
        classification="ESTIMATED",
        location_quality="User-Provided Reference",
        acquisition_or_timestamp=f"Pre {sat_res['pre_acquisition_date']} vs Post {sat_res['post_acquisition_date']}",
        verification_status="Preliminary DEMO estimate — requires field verification",
        is_demo=True,
    )

    # 2. Simulated UAV Evidence + YOLO (real if weights available, else explicitly labelled sample detections)
    ev = EvidenceFile(
        incident_id=inc.id,
        filename=uav_path.name,
        original_filename="[DEMO] uav_nadir_sectorA.jpg",
        file_path=str(uav_path),
        file_type="image",
        category="drone_photo",
        source="DEMO UAV Sortie-01",
        file_size_bytes=uav_path.stat().st_size,
        processing_status="completed",
        processing_progress=100,
        metadata_status="verified_exif",
        exif_json={"focal_length_mm": 24.0, "pitch_deg": -90.0, "roll_deg": 0.0, "yaw_deg": 12.0},
        width=1280,
        height=720,
        gps_lat=base_lat + 0.0022,
        gps_lon=base_lon - 0.0018,
        altitude_m=85.0,
        camera_make="DJI (DEMO)",
        camera_model="Mavic 3 Enterprise (DEMO)",
        capture_timestamp=now.isoformat(),
        is_demo=True,
    )
    db.add(ev)
    db.flush()

    ann_path = demo_dir / "demo_uav_annotated.jpg"
    yolo_res = detect_objects_in_image(uav_path, output_annotated_path=ann_path)

    sample_dets: List[Dict[str, Any]] = []
    used_real_yolo = False
    if yolo_res.get("success") and yolo_res.get("detections"):
        sample_dets = yolo_res["detections"]
        used_real_yolo = True
        ev.annotated_path = yolo_res["annotated_path"]
    else:
        # Explicitly labelled synthetic sample detections for offline demonstration
        sample_dets = [
            {"object_class": "person", "confidence": 0.92, "bbox_x1": 302, "bbox_y1": 148, "bbox_x2": 338, "bbox_y2": 186},
            {"object_class": "person", "confidence": 0.88, "bbox_x1": 338, "bbox_y1": 152, "bbox_x2": 374, "bbox_y2": 190},
            {"object_class": "person", "confidence": 0.85, "bbox_x1": 632, "bbox_y1": 456, "bbox_x2": 668, "bbox_y2": 496},
            {"object_class": "car", "confidence": 0.91, "bbox_x1": 255, "bbox_y1": 255, "bbox_x2": 360, "bbox_y2": 315},
            {"object_class": "truck", "confidence": 0.87, "bbox_x1": 715, "bbox_y1": 250, "bbox_x2": 845, "bbox_y2": 325},
        ]
        raw_img = cv2.imread(str(uav_path))
        ann_img = draw_detections_on_frame(
            raw_img,
            sample_dets,
            header_text="ARES AI [DEMO SAMPLE DETECTIONS] | Georeferenced Projection",
        )
        cv2.imwrite(str(ann_path), ann_img)
        ev.annotated_path = str(ann_path)

    exif_meta = {"gps_lat": ev.gps_lat, "gps_lon": ev.gps_lon, "altitude_m": ev.altitude_m, "focal_length_mm": 24.0, "pitch_deg": -90.0}
    for d in sample_dets:
        geo = georeference_detection(
            exif_meta=exif_meta,
            image_width=1280,
            image_height=720,
            bbox_x1=d["bbox_x1"],
            bbox_y1=d["bbox_y1"],
            bbox_x2=d["bbox_x2"],
            bbox_y2=d["bbox_y2"],
        )
        db.add(UAVDetection(
            incident_id=inc.id,
            evidence_id=ev.id,
            object_class=d["object_class"],
            confidence=d["confidence"],
            bbox_x1=d["bbox_x1"],
            bbox_y1=d["bbox_y1"],
            bbox_x2=d["bbox_x2"],
            bbox_y2=d["bbox_y2"],
            frame_number=0,
            timestamp_sec=0.0,
            latitude=geo.get("latitude"),
            longitude=geo.get("longitude"),
            georef_method=geo.get("georef_method", "Estimated Projection"),
            location_quality=geo.get("location_quality", "Estimated Projection"),
            source_file=ev.original_filename,
            priority_level="CRITICAL" if d["object_class"] == "person" else "HIGH",
            model_name=yolo_res["model_used"] if used_real_yolo else "DEMO Sample Detections (YOLO weights not loaded)",
            is_demo=True,
        ))
        add_ledger_entry(
            db=db,
            incident_id=inc.id,
            observation=f"[DEMO] Possible {d['object_class']} detected",
            source=ev.original_filename,
            method="YOLO" if used_real_yolo else "DEMO Synthetic Sample Detection + Pinhole Projection",
            classification="MODEL DETECTED" if used_real_yolo else "ESTIMATED",
            location_quality=geo.get("location_quality", "Estimated Projection"),
            model_confidence=d["confidence"],
            acquisition_or_timestamp=now.isoformat(),
            verification_status="DEMO observation — requires field verification",
            reference_id=ev.id,
            is_demo=True,
        )

    # 3. Demo Damage Observations (explicitly marked preliminary & DEMO)
    demo_damages = [
        ("North Embankment Access Road", "Severe visible damage", 0.61, base_lat + 0.0024, base_lon - 0.0014),
        ("Low-lying Residential Cluster B", "Possible structural collapse", 0.54, base_lat - 0.0045, base_lon + 0.0052),
        ("East Substation Perimeter", "Minor visible damage", 0.58, base_lat + 0.0011, base_lon + 0.0068),
    ]
    for label, sev, conf, dlat, dlon in demo_damages:
        db.add(DamageAssessment(
            incident_id=inc.id,
            evidence_id=ev.id,
            target_label=f"[DEMO] {label}",
            severity=sev,
            confidence=conf,
            model_used="DEMO Preliminary Assessment (Requires human review)",
            is_preliminary=True,
            requires_human_review=True,
            latitude=dlat,
            longitude=dlon,
            provenance=f"[DEMO] Derived from {ev.original_filename} & satellite flood overlay.",
            is_demo=True,
        ))

    # 4. Demo Emergency Facilities (presence only; availability NOT verified)
    demo_facilities = [
        ("[DEMO] Gauhati Medical College Hospital", "hospital", base_lat + 0.018, base_lon + 0.015, 2.5),
        ("[DEMO] Panbazar Fire & Rescue Station", "fire_station", base_lat - 0.012, base_lon - 0.016, 2.1),
        ("[DEMO] Fancy Bazar Relief Shelter", "shelter", base_lat + 0.008, base_lon - 0.022, 2.3),
        ("[DEMO] Dispur Community Clinic", "clinic", base_lat - 0.032, base_lon + 0.028, 4.6),
    ]
    for fname, ftype, flat, flon, dkm in demo_facilities:
        db.add(EmergencyFacility(
            incident_id=inc.id,
            name=fname,
            facility_type=ftype,
            latitude=flat,
            longitude=flon,
            address="DEMO Mapped Facility",
            distance_km=dkm,
            travel_time_min=round(dkm * 2.6, 1),
            source="DEMO Facility Dataset",
            availability_note="DEMO facility presence only; bed/crew availability NOT verified",
            is_demo=True,
        ))

    # 5. Demo Resources
    demo_resources = [
        ("[DEMO] Swift-Water Rescue Boat Alpha", "boat", 2, 2, "boats", "Panbazar Staging", base_lat - 0.012, base_lon - 0.016),
        ("[DEMO] NDRF Search & Rescue Squad-1", "rescue_team", 3, 3, "teams", "Guwahati Command Post", base_lat + 0.014, base_lon + 0.012),
        ("[DEMO] Emergency Ambulance Unit-4", "ambulance", 2, 2, "ambulances", "GMC Staging", base_lat + 0.018, base_lon + 0.015),
        ("[DEMO] Medical & Clean Water Kit", "water_supply", 5, 5, "pallets", "Relief Depot", base_lat + 0.008, base_lon - 0.022),
    ]
    for rname, rcat, qty, avail, unit, bloc, rlat, rlon in demo_resources:
        db.add(Resource(
            incident_id=inc.id,
            name=rname,
            category=rcat,
            quantity=qty,
            available_quantity=avail,
            unit=unit,
            base_location=bloc,
            latitude=rlat,
            longitude=rlon,
            status="available",
            is_demo=True,
        ))

    db.add(GeospatialRecord(
        incident_id=inc.id,
        record_type="flood_polygon",
        name="[DEMO] Estimated Inundation Extent",
        latitude=base_lat,
        longitude=base_lon,
        geometry_geojson=sat_res["geojson_overlay"].get("features", [{}])[0].get("geometry", {}),
        properties_json={"source": "DEMO Sentinel-2 NDWI Proxy"},
        source="DEMO Satellite Analysis",
        location_quality="Estimated Projection",
        is_demo=True,
    ))
    db.commit()

    # 6. Run the real 7-Agent Orchestrator & Generate PDF/CSV/GeoJSON Reports
    agent_results = await run_multi_agent_pipeline(db, inc.id)
    report_files = generate_mission_reports(db, inc.id)

    return {
        "incident_id": inc.id,
        "title": inc.title,
        "is_demo": True,
        "used_real_yolo": used_real_yolo,
        "agents_executed": len(agent_results),
        "reports_generated": report_files,
    }
