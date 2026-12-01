import csv
import io
import json
import os
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from PIL.TiffImagePlugin import IFDRational

from app.database.session import Base, SessionLocal, engine
from app.geospatial.georeferencer import evaluate_georef_accuracy, haversine_m, project_pixel_to_ground
from app.geospatial.priority_radar import calculate_zone_priority
from app.geospatial.rescue_gaps import analyze_rescue_gaps
from app.main import app
from app.models.orm import Incident
from app.simulator.what_if import run_what_if_simulation


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c


def _make_png_bytes(width=320, height=240) -> bytes:
    img = np.zeros((height, width, 3), dtype=np.uint8)
    img[:, :] = (60, 120, 180)
    cv2.rectangle(img, (40, 40), (140, 140), (200, 200, 210), -1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _make_jpeg_with_exif_bytes() -> bytes:
    pil_img = Image.new("RGB", (640, 480), color=(45, 95, 135))
    exif = pil_img.getexif()
    # Standard EXIF tags: Make (271), Model (272), DateTime (306)
    exif[271] = "DJI"
    exif[272] = "Mavic 3E"
    exif[306] = "2026:11:28 10:15:00"
    # GPS IFD (0x8825 = 34853)
    gps_ifd = {
        1: "N",
        2: (IFDRational(26, 1), IFDRational(11, 1), IFDRational(6, 1)),  # 26.185 deg
        3: "E",
        4: (IFDRational(91, 1), IFDRational(44, 1), IFDRational(45, 1)),  # 91.7458333 deg
        5: 0,
        6: IFDRational(90, 1),  # 90m altitude
    }
    exif[34853] = gps_ifd
    out = io.BytesIO()
    pil_img.save(out, format="JPEG", exif=exif.tobytes())
    return out.getvalue()


def _make_mp4_bytes(tmp_path: Path) -> bytes:
    vid_path = tmp_path / "sample_uav.mp4"
    writer = cv2.VideoWriter(str(vid_path), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (320, 240))
    for i in range(12):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        frame[:, :] = (40, 80, 120)
        cv2.circle(frame, (30 + i * 15, 120), 15, (255, 255, 255), -1)
        writer.write(frame)
    writer.release()
    return vid_path.read_bytes()


def test_health_and_integrations_without_keys(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    r_int = client.get("/api/integrations/status")
    assert r_int.status_code == 200
    keys = {x["integration_key"] for x in r_int.json()}
    assert {"gemini", "google_maps", "earth_engine", "yolo"}.issubset(keys)


def test_georeferencing_and_10m_accuracy_validation():
    # Nadir projection directly under UAV must equal UAV coordinates
    proj_center = project_pixel_to_ground(
        uav_lat=26.1852,
        uav_lon=91.7458,
        altitude_m=85.0,
        image_width=1280,
        image_height=720,
        pixel_x=640.0,
        pixel_y=360.0,
        pitch_deg=-90.0,
    )
    assert proj_center["location_quality"] == "Estimated Projection"
    assert abs(proj_center["latitude"] - 26.1852) < 1e-5
    assert abs(proj_center["longitude"] - 91.7458) < 1e-5

    # Verify accuracy evaluator computes real haversine error
    acc = evaluate_georef_accuracy([
        {"est_lat": proj_center["latitude"], "est_lon": proj_center["longitude"], "gt_lat": 26.18522, "gt_lon": 91.74582}
    ])
    assert acc["validated"] is True
    assert acc["mean_error_m"] < 10.0
    assert acc["meets_10m_target"] is True

    # Verify empty evaluation never claims 10m accuracy
    empty_acc = evaluate_georef_accuracy([])
    assert empty_acc["validated"] is False
    assert empty_acc["meets_10m_target"] is False


def test_priority_scoring_missing_factors_and_rescue_gaps():
    # Missing factors must NOT be silently given favourable values; weights must re-normalize
    res_full = calculate_zone_priority({
        "human_presence": 90.0,
        "damage_severity": 80.0,
        "critical_facility_exposure": 70.0,
        "population_exposure": 60.0,
        "road_accessibility": 50.0,
        "evidence_confidence": 85.0,
    })
    assert res_full["priority_score"] > 70.0
    assert res_full["missing_factors"] == []

    res_partial = calculate_zone_priority({
        "human_presence": 90.0,
        "damage_severity": None,
        "critical_facility_exposure": None,
        "population_exposure": None,
        "road_accessibility": None,
        "evidence_confidence": 80.0,
    })
    assert "damage_severity" in res_partial["missing_factors"]
    assert res_partial["available_weight_coverage_pct"] == 30.0
    assert res_partial["priority_score"] > 80.0

    # Rescue gap analysis must include availability disclaimer
    gaps = analyze_rescue_gaps(
        zones=[{
            "id": "z1",
            "zone_name": "Remote Sector",
            "latitude": 26.185,
            "longitude": 91.745,
            "priority_score": 88.0,
            "risk_category": "CRITICAL",
            "accessibility_status": "Potentially Compromised",
            "missing_factors_json": ["population_exposure"],
        }],
        facilities=[],
        resources=[],
    )
    assert len(gaps) == 1
    assert gaps[0]["gap_category"] == "SEVERE GAP"
    assert "does not verify" in gaps[0]["availability_disclaimer"].lower()


def test_what_if_simulator_scenarios():
    zones = [
        {"zone_code": "ZONE-A", "zone_name": "Sector A", "latitude": 26.185, "longitude": 91.745, "priority_score": 92.0, "risk_category": "CRITICAL", "detected_people": 4, "accessibility_status": "Compromised"},
        {"zone_code": "ZONE-B", "zone_name": "Sector B", "latitude": 26.192, "longitude": 91.752, "priority_score": 68.0, "risk_category": "HIGH", "detected_people": 1, "accessibility_status": "Unverified"},
        {"zone_code": "ZONE-C", "zone_name": "Sector C", "latitude": 26.178, "longitude": 91.738, "priority_score": 40.0, "risk_category": "MODERATE", "detected_people": 0, "accessibility_status": "Unverified"},
    ]
    gaps = [
        {"zone_name": "Sector B", "gap_score": 82.0, "gap_category": "SEVERE GAP"},
        {"zone_name": "Sector A", "gap_score": 65.0, "gap_category": "ELEVATED GAP"},
    ]
    sim = run_what_if_simulation(zones, gaps, rescue_teams=2, ambulances=1, supply_units=2, selected_strategy="rescue_gap_first")
    assert len(sim["scenario_comparison"]) == 3
    assert sim["recommended_plan"] is not None
    assert sim["alternative_plan"] is not None
    assert sim["selected_plan"]["uncovered_count"] >= 1


def test_security_upload_validation_and_path_traversal(client: TestClient):
    with patch("app.api.incidents.geocode_location", new=AsyncMock(return_value={"latitude": 13.08, "longitude": 80.27, "formatted_address": "Chennai", "source": "Mocked", "resolved": True})), \
         patch("app.api.incidents.fetch_weather_context", new=AsyncMock(return_value={"available": False})), \
         patch("app.api.incidents.discover_nearby_facilities", new=AsyncMock(return_value=[])):
        r = client.post("/api/incidents", json={"location_name": "Chennai", "disaster_type": "flood"})
        assert r.status_code == 200
        inc_id = r.json()["id"]

    # Reject unsupported extension
    bad_ext = client.post(
        "/api/evidence/upload",
        data={"incident_id": inc_id, "category": "drone_photo", "source": "test"},
        files={"files": ("payload.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Reject MIME/magic-byte spoofing (.png extension with text payload)
    spoof = client.post(
        "/api/evidence/upload",
        data={"incident_id": inc_id, "category": "drone_photo", "source": "test"},
        files={"files": ("fake.png", b"NOT_A_REAL_PNG_FILE", "image/png")},
    )
    assert spoof.status_code == 400

    # Reject path traversal on media endpoint (both unsupported ext -> 403 and allowed ext traversal -> 404)
    trav = client.get("/api/media", params={"path": "../../etc/passwd"})
    assert trav.status_code in (403, 404)
    trav_png = client.get("/api/media", params={"path": "../../secret.png"})
    assert trav_png.status_code == 404

    client.delete(f"/api/incidents/{inc_id}")


def test_end_to_end_real_workflow_without_google_keys(client: TestClient, tmp_path: Path):
    mock_facs = [
        {
            "name": "Test General Hospital",
            "facility_type": "hospital",
            "latitude": 26.195,
            "longitude": 91.755,
            "address": "Test Road",
            "distance_km": 1.4,
            "travel_time_min": 3.5,
            "source": "Mocked OSM",
            "availability_note": "Presence only; capacity NOT verified",
        }
    ]
    with patch("app.api.incidents.geocode_location", new=AsyncMock(return_value={"latitude": 26.1852, "longitude": 91.7458, "formatted_address": "Guwahati Test", "source": "Mocked OSM", "resolved": True})), \
         patch("app.api.incidents.fetch_weather_context", new=AsyncMock(return_value={"available": True, "source": "Mocked Open-Meteo", "temperature_c": 26.5})), \
         patch("app.api.incidents.discover_nearby_facilities", new=AsyncMock(return_value=mock_facs)):
        # TEST 1: Create incident using only location & disaster type
        res_inc = client.post("/api/incidents", json={"location_name": "Guwahati Test", "disaster_type": "flood"})
        assert res_inc.status_code == 200
        inc_id = res_inc.json()["id"]
        assert res_inc.json()["latitude"] == 26.1852

    # TEST 2 & 6: Upload image WITH EXIF GPS and image WITHOUT EXIF GPS
    jpeg_exif = _make_jpeg_with_exif_bytes()
    png_no_exif = _make_png_bytes()
    res_up = client.post(
        "/api/evidence/upload",
        data={"incident_id": inc_id, "category": "drone_photo", "source": "Test UAV"},
        files=[
            ("files", ("uav_with_gps.jpg", jpeg_exif, "image/jpeg")),
            ("files", ("uav_no_gps.png", png_no_exif, "image/png")),
        ],
    )
    assert res_up.status_code == 200
    items = res_up.json()
    assert len(items) == 2
    exif_item = next(i for i in items if i["original_filename"] == "uav_with_gps.jpg")
    no_exif_item = next(i for i in items if i["original_filename"] == "uav_no_gps.png")
    assert exif_item["metadata_status"] == "verified_exif"
    assert exif_item["gps_lat"] is not None
    assert no_exif_item["metadata_status"] == "dimensions_only"
    assert no_exif_item["gps_lat"] is None  # Never fabricates GPS!

    # TEST 3 & 4: Run YOLO detection pipeline (mocked weights or real) + annotated image
    with patch("app.agents.object_detector.detect_objects_in_image") as mock_det:
        ann_out = tmp_path / "ann_test.jpg"
        cv2.imwrite(str(ann_out), np.zeros((240, 320, 3), dtype=np.uint8))
        mock_det.return_value = {
            "success": True,
            "model_used": "yolov8n-test",
            "detections": [
                {"object_class": "person", "confidence": 0.91, "bbox_x1": 100, "bbox_y1": 100, "bbox_x2": 140, "bbox_y2": 160, "frame_number": 0, "timestamp_sec": 0.0}
            ],
            "annotated_path": str(ann_out),
            "error": None,
        }
        # TEST 8: Multi-agent orchestration
        res_ag = client.post("/api/analysis/start", json={"incident_id": inc_id})
        assert res_ag.status_code == 200
        assert len(res_ag.json()["agents"]) == 7

    # TEST 5: Upload video and verify frame extraction & annotated output
    mp4_bytes = _make_mp4_bytes(tmp_path)
    res_vid = client.post(
        "/api/evidence/upload",
        data={"incident_id": inc_id, "category": "drone_video", "source": "Test Video", "auto_process_video": "true"},
        files={"files": ("clip.mp4", mp4_bytes, "video/mp4")},
    )
    assert res_vid.status_code == 200
    vid_id = res_vid.json()[0]["id"]
    vid_item = client.get(f"/api/evidence/item/{vid_id}").json()
    assert vid_item["processing_status"] == "completed"
    assert vid_item["annotated_path"] is not None

    # Satellite comparison upload
    res_sat = client.post(
        "/api/satellite/compare-upload",
        data={"incident_id": inc_id, "dataset": "Test Optical"},
        files=[
            ("before_file", ("pre.png", _make_png_bytes(), "image/png")),
            ("after_file", ("post.png", _make_png_bytes(), "image/png")),
        ],
    )
    assert res_sat.status_code == 200
    assert res_sat.json()["status"] == "completed"

    # TEST 9 & 10: Priority zones & Rescue gaps
    zones = client.get("/api/priority-zones", params={"incident_id": inc_id}).json()
    assert len(zones) >= 1
    exp = client.post(f"/api/priority-zones/{zones[0]['id']}/explain").json()
    assert "Priority Score" in exp["explanation"]

    gaps = client.get("/api/rescue-gaps", params={"incident_id": inc_id}).json()
    assert len(gaps) >= 1

    # TEST 12: Facilities & Commander Q&A offline deterministic fallback
    facs = client.get("/api/geospatial/facilities", params={"incident_id": inc_id}).json()
    assert len(facs) == 1
    cmd = client.post("/api/commander/query", json={"incident_id": inc_id, "question": "Where were people detected?"}).json()
    assert cmd["mode"] == "deterministic_offline_fallback"

    # Resource creation & assignment
    res_create = client.post("/api/resources", json={
        "incident_id": inc_id,
        "name": "Rescue Boat 1",
        "category": "boat",
        "quantity": 2,
        "unit": "boats",
        "base_location": "Depot A",
    })
    assert res_create.status_code == 200
    rid = res_create.json()["id"]
    res_asn = client.post("/api/resources/assign", json={
        "incident_id": inc_id,
        "resource_id": rid,
        "zone_id": zones[0]["id"],
        "zone_name": zones[0]["zone_name"],
        "quantity_assigned": 1,
    })
    assert res_asn.status_code == 200

    # TEST 13 & 14: PDF, CSV, GeoJSON report generation & download
    rpt = client.post("/api/reports/generate", json={"incident_id": inc_id}).json()
    rid_rpt = rpt["id"]

    pdf_dl = client.get(f"/api/reports/{rid_rpt}/download", params={"format": "pdf"})
    assert pdf_dl.status_code == 200
    assert pdf_dl.content.startswith(b"%PDF")

    csv_dl = client.get(f"/api/reports/{rid_rpt}/download", params={"format": "csv"})
    assert csv_dl.status_code == 200
    csv_rows = list(csv.reader(io.StringIO(csv_dl.text)))
    assert csv_rows[0] == [
        "incident_id", "object_class", "confidence", "latitude", "longitude",
        "bounding_box", "source_file", "timestamp", "georeferencing_status", "priority_level",
    ]

    geo_dl = client.get(f"/api/reports/{rid_rpt}/download", params={"format": "geojson"})
    assert geo_dl.status_code == 200
    gj = json.loads(geo_dl.text)
    assert gj["type"] == "FeatureCollection"
    # Verify [longitude, latitude] order
    inc_feat = next(f for f in gj["features"] if f["properties"].get("feature_type") == "incident_origin")
    assert inc_feat["geometry"]["coordinates"] == [91.7458, 26.1852]

    # TEST 16: Database persistence check via fresh SQLAlchemy session
    with SessionLocal() as verify_db:
        persisted = verify_db.query(Incident).filter(Incident.id == inc_id).first()
        assert persisted is not None
        assert persisted.location_name == "Guwahati Test"

    # Cleanup test incident
    client.delete(f"/api/incidents/{inc_id}")


def test_demo_mode_launch_and_isolation(client: TestClient):
    r = client.post("/api/demo/launch")
    assert r.status_code == 200
    data = r.json()
    assert data["is_demo"] is True
    assert data["agents_executed"] == 7

    # Demo incident must be isolated when include_demo=false
    real_only = client.get("/api/incidents", params={"include_demo": False}).json()
    assert all(not i["is_demo"] for i in real_only)

    # Reset demo cleans up demo incidents
    res_reset = client.post("/api/demo/reset")
    assert res_reset.status_code == 200
    assert res_reset.json()["reset"] is True


def test_additional_endpoints_analytics_csv_geojson_damage_and_simulator(client: TestClient):
    with patch("app.api.incidents.geocode_location", new=AsyncMock(return_value={"latitude": 19.81, "longitude": 85.83, "formatted_address": "Puri", "source": "Mocked", "resolved": True})), \
         patch("app.api.incidents.fetch_weather_context", new=AsyncMock(return_value={"available": False})), \
         patch("app.api.incidents.discover_nearby_facilities", new=AsyncMock(return_value=[])):
        inc = client.post("/api/incidents", json={"location_name": "Puri", "disaster_type": "cyclone"}).json()
        inc_id = inc["id"]

    # CSV flight log & GeoJSON upload
    csv_data = b"lat,lon,alt\n19.81,85.83,120\n"
    geojson_data = json.dumps({
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [85.83, 19.81]}, "properties": {"name": "Marker"}}],
    }).encode("utf-8")

    up = client.post(
        "/api/evidence/upload",
        data={"incident_id": inc_id, "category": "flight_log", "source": "Telemetry"},
        files=[
            ("files", ("flight.csv", csv_data, "text/csv")),
            ("files", ("zone.geojson", geojson_data, "application/geo+json")),
        ],
    )
    assert up.status_code == 200
    assert up.json()[0]["metadata_status"] == "verified_exif"

    # Run agents, analytics, simulator, integrations test, satellite AOI
    assert client.post("/api/analysis/start", json={"incident_id": inc_id}).status_code == 200
    assert client.post("/api/satellite/analyze", json={"incident_id": inc_id}).status_code == 200
    assert client.get(f"/api/analytics/incident/{inc_id}").status_code == 200
    assert client.get("/api/analytics/overview").status_code == 200
    assert client.get("/api/agents/status", params={"incident_id": inc_id}).status_code == 200
    assert client.get(f"/api/ledger/{inc_id}").status_code == 200
    assert client.get(f"/api/recommendations/{inc_id}").status_code == 200
    assert client.get(f"/api/incidents/{inc_id}/summary").status_code == 200

    sim_res = client.post("/api/simulator/run", json={
        "incident_id": inc_id,
        "rescue_teams": 3,
        "ambulances": 2,
        "supply_units": 4,
        "strategy": "priority_first",
    })
    assert sim_res.status_code == 200
    assert sim_res.json()["recommended_plan"] is not None

    proj_res = client.post("/api/geospatial/project", json={
        "uav_lat": 19.81,
        "uav_lon": 85.83,
        "altitude_m": 100.0,
        "ground_truth_lat": 19.81002,
        "ground_truth_lon": 85.83002,
    })
    assert proj_res.status_code == 200
    assert proj_res.json()["accuracy_evaluation"]["meets_10m_target"] is True

    int_test = client.post("/api/integrations/test")
    assert int_test.status_code == 200
    assert len(int_test.json()) == 4

    client.delete(f"/api/incidents/{inc_id}")


def test_real_yolov8n_onnx_inference_on_sample_image(tmp_path: Path):
    from app.vision.detector import detect_objects_in_image

    sample = Path(".venv/Lib/site-packages/ultralytics/assets/bus.jpg")
    if not sample.exists():
        pytest.skip("ultralytics sample bus.jpg not present")
    ann_out = tmp_path / "bus_annotated.jpg"
    res = detect_objects_in_image(sample, output_annotated_path=ann_out)
    assert res["success"] is True
    assert res["model_used"] == "yolov8n.onnx"
    classes = {d["object_class"] for d in res["detections"]}
    assert "person" in classes
    assert "bus" in classes
    assert ann_out.exists() and ann_out.stat().st_size > 0


def test_security_hardening_headers_auth_and_sanitization(client: TestClient):
    from app.config.settings import settings
    from app.services.security import hash_password, sanitize_filename, sanitize_text, verify_password

    # 1. Verify OWASP security headers on API responses
    r_health = client.get("/api/health")
    assert r_health.headers.get("X-Content-Type-Options") == "nosniff"
    assert r_health.headers.get("X-Frame-Options") == "DENY"
    assert r_health.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert r_health.headers.get("Cache-Control") == "no-store"

    # 2. Verify XSS / control character sanitization & safe filenames
    assert sanitize_text("<script>alert(1)</script>Chennai\x00") == "alert(1)Chennai"
    assert sanitize_filename("../../evil<name>.png") == "evil_name_.png"

    # 3. Verify scrypt password hashing + HMAC-SHA256 bearer auth enforcement when REQUIRE_AUTH=true
    pw_hash = hash_password("ares-secret-2026")
    assert verify_password("ares-secret-2026", pw_hash) is True
    assert verify_password("wrong-password", pw_hash) is False

    tok_res = client.post("/api/auth/token", json={"username": settings.OPERATOR_USERNAME, "password": "ares-secret-2026"})
    assert tok_res.status_code == 200
    token = tok_res.json()["access_token"]

    orig_require_auth = settings.REQUIRE_AUTH
    try:
        settings.REQUIRE_AUTH = True
        unauth = client.post("/api/incidents", json={"location_name": "Chennai", "disaster_type": "flood"})
        assert unauth.status_code == 401
        bad_tok = client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.token.sig"})
        assert bad_tok.status_code == 401
        ok_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert ok_me.status_code == 200
        assert ok_me.json()["operator"] == settings.OPERATOR_USERNAME
    finally:
        settings.REQUIRE_AUTH = orig_require_auth

    # 4. Verify invalid incident_id format & satellite upload MIME spoofing rejection
    bad_sat = client.post(
        "/api/satellite/compare-upload",
        data={"incident_id": "../bad_id"},
        files=[
            ("before_file", ("a.png", b"NOT_PNG", "image/png")),
            ("after_file", ("b.png", b"NOT_PNG", "image/png")),
        ],
    )
    assert bad_sat.status_code == 400

    # 5. Verify strict disaster_type schema validation & null-byte media path rejection
    bad_type = client.post("/api/incidents", json={"location_name": "Chennai", "disaster_type": "invalid_type"})
    assert bad_type.status_code == 422
    null_media = client.get("/api/media", params={"path": "uploads/test\x00.png"})
    assert null_media.status_code == 400

