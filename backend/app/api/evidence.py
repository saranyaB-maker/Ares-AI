import uuid
from pathlib import Path
from typing import List
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session
from app.config.settings import settings
from app.database.session import SessionLocal, get_db
from app.geospatial.georeferencer import georeference_detection
from app.models.orm import EvidenceFile, Incident, UAVDetection
from app.models.schemas import CoverageAreaUpdate, EvidenceOut
from app.services.evidence_service import (
    extract_image_metadata,
    parse_flight_csv,
    parse_geojson_file,
    validate_file_extension,
)
from app.services.ledger_service import add_ledger_entry
from app.services.security import (
    require_operator_auth,
    safe_resolve_path,
    sanitize_filename,
    sanitize_text,
    validate_file_magic_bytes,
    validate_safe_id,
)
from app.video.processor import process_uav_video

router = APIRouter(prefix="/api/evidence", tags=["Evidence"])


def _run_video_background_task(evidence_id: str):
    db = SessionLocal()
    try:
        ev = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
        if not ev:
            return
        ev.processing_status = "processing"
        ev.processing_progress = 5
        db.commit()

        out_dir = settings.processed_path / "videos" / ev.incident_id
        out_dir.mkdir(parents=True, exist_ok=True)
        out_video = out_dir / f"ann_{Path(ev.filename).stem}.mp4"

        def _prog(pct: int):
            ev.processing_progress = pct
            db.commit()

        res = process_uav_video(Path(ev.file_path), out_video, progress_cb=_prog, sample_stride=5)
        if not res.get("success"):
            ev.processing_status = "failed"
            ev.error_message = res.get("error")
            db.commit()
            return

        ev.width = res["width"]
        ev.height = res["height"]
        ev.fps = res["fps"]
        ev.duration_sec = res["duration_sec"]
        ev.annotated_path = res["annotated_path"]
        ev.detection_timeline_json = res["timeline"]
        ev.processing_status = "completed"
        ev.processing_progress = 100
        ev.error_message = res.get("model_warning")

        exif_meta = dict(ev.exif_json or {})
        exif_meta["gps_lat"] = ev.gps_lat
        exif_meta["gps_lon"] = ev.gps_lon
        exif_meta["altitude_m"] = ev.altitude_m

        for d in res["detections"]:
            geo = georeference_detection(
                exif_meta=exif_meta,
                image_width=ev.width,
                image_height=ev.height,
                bbox_x1=d["bbox_x1"],
                bbox_y1=d["bbox_y1"],
                bbox_x2=d["bbox_x2"],
                bbox_y2=d["bbox_y2"],
                coverage_polygon=ev.coverage_polygon_json,
            )
            db.add(UAVDetection(
                incident_id=ev.incident_id,
                evidence_id=ev.id,
                object_class=d["object_class"],
                confidence=d["confidence"],
                bbox_x1=d["bbox_x1"],
                bbox_y1=d["bbox_y1"],
                bbox_x2=d["bbox_x2"],
                bbox_y2=d["bbox_y2"],
                frame_number=d["frame_number"],
                timestamp_sec=d["timestamp_sec"],
                latitude=geo.get("latitude"),
                longitude=geo.get("longitude"),
                georef_method=geo.get("georef_method", "Location Unavailable"),
                location_quality=geo.get("location_quality", "Location Unavailable"),
                source_file=ev.original_filename,
                priority_level="HIGH" if d["object_class"].lower() == "person" else "MODERATE",
                model_name=res.get("model_used", "yolov8n"),
                is_demo=ev.is_demo,
            ))

        if res["detections"]:
            add_ledger_entry(
                db=db,
                incident_id=ev.incident_id,
                observation=f"UAV Video processed: {len(res['detections'])} frame detection(s) across {res['frames_processed']} frames",
                source=f"Drone video: {ev.original_filename}",
                method=f"YOLO ({res.get('model_used')}) frame extraction",
                classification="MODEL DETECTED",
                location_quality="Estimated Projection" if ev.gps_lat else "Location Unavailable",
                model_confidence=round(sum(x["confidence"] for x in res["detections"]) / len(res["detections"]), 2),
                verification_status="Requires field verification",
                reference_id=ev.id,
                is_demo=ev.is_demo,
            )
        db.commit()
    except Exception as exc:
        ev = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
        if ev:
            ev.processing_status = "failed"
            ev.error_message = str(exc)
            db.commit()
    finally:
        db.close()


@router.post("/upload", response_model=List[EvidenceOut])
async def upload_evidence(
    background_tasks: BackgroundTasks,
    incident_id: str = Form(...),
    category: str = Form("drone_photo"),
    source: str = Form("UAV Upload"),
    auto_process_video: bool = Form(True),
    files: List[UploadFile] = File(...),
    _auth: dict = Depends(require_operator_auth),
    db: Session = Depends(get_db),
):
    validate_safe_id(incident_id, "incident_id")
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    dest_dir = safe_resolve_path(settings.upload_path, settings.upload_path / incident_id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    saved_records: List[EvidenceFile] = []

    for upload in files:
        orig_name = sanitize_filename(upload.filename or "upload.bin")
        try:
            ext, ftype = validate_file_extension(orig_name)
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))

        raw_bytes = await upload.read()
        if len(raw_bytes) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File {orig_name} exceeds {settings.MAX_UPLOAD_SIZE_MB} MB upload limit.",
            )
        if not validate_file_magic_bytes(raw_bytes, ext):
            raise HTTPException(
                status_code=400,
                detail=f"File {orig_name} failed content/MIME signature verification for {ext}.",
            )

        safe_name = f"{uuid.uuid4().hex[:10]}_{orig_name}"
        save_path = safe_resolve_path(dest_dir, dest_dir / safe_name)
        with open(save_path, "wb") as f:
            f.write(raw_bytes)

        meta_status = "unavailable"
        exif_json = {}
        width = height = None
        gps_lat = gps_lon = alt_m = None
        cam_make = cam_model = cap_ts = None

        if ftype == "image":
            meta = extract_image_metadata(save_path)
            meta_status = meta["metadata_status"]
            exif_json = meta["exif_raw"]
            if meta.get("focal_length_mm"):
                exif_json["focal_length_mm"] = meta["focal_length_mm"]
            width = meta["width"]
            height = meta["height"]
            gps_lat = meta["gps_lat"]
            gps_lon = meta["gps_lon"]
            alt_m = meta["altitude_m"]
            cam_make = meta["camera_make"]
            cam_model = meta["camera_model"]
            cap_ts = meta["capture_timestamp"]
        elif ftype == "csv":
            parsed = parse_flight_csv(save_path)
            meta_status = parsed["metadata_status"]
            exif_json = parsed
            gps_lat = parsed.get("gps_lat")
            gps_lon = parsed.get("gps_lon")
            alt_m = parsed.get("altitude_m")
        elif ftype == "geojson":
            parsed = parse_geojson_file(save_path)
            meta_status = parsed["metadata_status"]
            exif_json = {"type": parsed.get("type"), "feature_count": parsed.get("feature_count", 0)}

        ev = EvidenceFile(
            incident_id=incident_id,
            filename=safe_name,
            original_filename=orig_name,
            file_path=str(save_path),
            file_type=ftype,
            category=category,
            source=source,
            file_size_bytes=len(raw_bytes),
            processing_status="uploaded",
            metadata_status=meta_status,
            exif_json=exif_json,
            width=width,
            height=height,
            gps_lat=gps_lat,
            gps_lon=gps_lon,
            altitude_m=alt_m,
            camera_make=cam_make,
            camera_model=cam_model,
            capture_timestamp=cap_ts,
            is_demo=inc.is_demo,
        )
        db.add(ev)
        db.flush()
        saved_records.append(ev)

        add_ledger_entry(
            db=db,
            incident_id=incident_id,
            observation=f"Evidence uploaded: {orig_name} ({ftype}, {category})",
            source=source,
            method="EXIF & File Validation Pipeline",
            classification="VERIFIED" if meta_status == "verified_exif" else "USER PROVIDED",
            location_quality="Verified Metadata" if gps_lat is not None else "Location Unavailable",
            acquisition_or_timestamp=cap_ts,
            verification_status=f"Metadata status: {meta_status}",
            reference_id=ev.id,
            is_demo=inc.is_demo,
        )

    db.commit()
    for ev in saved_records:
        db.refresh(ev)
        if ev.file_type == "video" and auto_process_video:
            background_tasks.add_task(_run_video_background_task, ev.id)

    return saved_records


@router.get("/{incident_id}", response_model=List[EvidenceOut])
def list_incident_evidence(incident_id: str, db: Session = Depends(get_db)):
    return (
        db.query(EvidenceFile)
        .filter(EvidenceFile.incident_id == incident_id)
        .order_by(EvidenceFile.uploaded_at.desc())
        .all()
    )


@router.get("/item/{evidence_id}", response_model=EvidenceOut)
def get_evidence_item(evidence_id: str, db: Session = Depends(get_db)):
    ev = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence item not found")
    return ev


@router.post("/item/{evidence_id}/coverage", response_model=EvidenceOut)
def set_coverage_area(evidence_id: str, payload: CoverageAreaUpdate, db: Session = Depends(get_db)):
    ev = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence item not found")
    poly = dict(payload.coverage_polygon_json)
    if payload.center_lat is not None and payload.center_lon is not None:
        poly["center"] = [payload.center_lat, payload.center_lon]
    ev.coverage_polygon_json = poly

    # Update detections lacking coordinates to User-Provided Reference
    if poly.get("center"):
        clat, clon = poly["center"][0], poly["center"][1]
        dets = db.query(UAVDetection).filter(UAVDetection.evidence_id == evidence_id).all()
        for d in dets:
            if d.latitude is None or d.longitude is None:
                d.latitude = clat
                d.longitude = clon
                d.georef_method = "User-Selected Map Coverage Area Reference"
                d.location_quality = "User-Provided Reference"

    db.commit()
    db.refresh(ev)
    return ev


@router.post("/item/{evidence_id}/process-video")
def trigger_video_processing(evidence_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    ev = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence item not found")
    if ev.file_type != "video":
        raise HTTPException(status_code=400, detail="Selected evidence is not a video file")
    ev.processing_status = "queued"
    ev.processing_progress = 0
    db.commit()
    background_tasks.add_task(_run_video_background_task, ev.id)
    return {"queued": True, "evidence_id": evidence_id}
