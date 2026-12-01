import uuid
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session
from app.agents.orchestrator import update_incident_stage
from app.config.settings import settings
from app.database.session import get_db
from app.models.orm import Incident, SatelliteAnalysis
from app.models.schemas import SatelliteAnalysisOut, SatelliteRunRequest
from app.satellite.analyzer import run_satellite_comparison
from app.services.evidence_service import validate_file_extension
from app.services.ledger_service import add_ledger_entry
from app.services.security import (
    require_operator_auth,
    safe_resolve_path,
    sanitize_filename,
    validate_file_magic_bytes,
    validate_safe_id,
)

router = APIRouter(prefix="/api/satellite", tags=["Satellite & Temporal Change"])


@router.post("/analyze", response_model=SatelliteAnalysisOut)
def run_satellite_aoi(payload: SatelliteRunRequest, db: Session = Depends(get_db)):
    inc = db.query(Incident).filter(Incident.id == payload.incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    res = run_satellite_comparison(
        incident_id=inc.id,
        disaster_type=inc.disaster_type,
        lat=inc.latitude,
        lon=inc.longitude,
        pre_date=payload.pre_acquisition_date,
        post_date=payload.post_acquisition_date,
        dataset=payload.dataset,
        aoi_radius_km=payload.aoi_radius_km,
    )

    row = SatelliteAnalysis(
        incident_id=inc.id,
        dataset=res["dataset"],
        pre_acquisition_date=res["pre_acquisition_date"],
        post_acquisition_date=res["post_acquisition_date"],
        is_historical=res["is_historical"],
        index_method=res["index_method"],
        affected_area_sqkm=res["affected_area_sqkm"],
        change_percentage=res["change_percentage"],
        mean_index_delta=res["mean_index_delta"],
        alignment_status=res["alignment_status"],
        pre_image_path=res.get("pre_image_path"),
        post_image_path=res.get("post_image_path"),
        diff_heatmap_path=res.get("diff_heatmap_path"),
        flood_overlay_path=res.get("flood_overlay_path"),
        geojson_overlay=res.get("geojson_overlay") or {},
        uncertainty_note=res["uncertainty_note"],
        status=res["status"],
        is_demo=inc.is_demo,
    )
    db.add(row)
    update_incident_stage(db, inc, "SATELLITE DATA SEARCH", f"Dataset: {res['dataset']} ({res['status']})")
    db.commit()
    db.refresh(row)
    return row


@router.post("/compare-upload", response_model=SatelliteAnalysisOut)
async def compare_uploaded_imagery(
    incident_id: str = Form(...),
    pre_acquisition_date: Optional[str] = Form(None),
    post_acquisition_date: Optional[str] = Form(None),
    dataset: str = Form("Uploaded Optical / Satellite Pair"),
    before_file: UploadFile = File(...),
    after_file: UploadFile = File(...),
    _auth: dict = Depends(require_operator_auth),
    db: Session = Depends(get_db),
):
    validate_safe_id(incident_id, "incident_id")
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    sat_dir = safe_resolve_path(settings.upload_path, settings.upload_path / incident_id / "satellite")
    sat_dir.mkdir(parents=True, exist_ok=True)
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    def _validated_save(prefix: str, up: UploadFile, data: bytes) -> Path:
        clean_name = sanitize_filename(up.filename or f"{prefix}.png")
        try:
            ext, ftype = validate_file_extension(clean_name)
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))
        if ftype != "image":
            raise HTTPException(status_code=400, detail="Satellite comparison only accepts image files.")
        if len(data) > max_bytes:
            raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.")
        if not validate_file_magic_bytes(data, ext):
            raise HTTPException(status_code=400, detail=f"File {clean_name} failed MIME magic-byte verification.")
        dest = safe_resolve_path(sat_dir, sat_dir / f"{prefix}_{uuid.uuid4().hex[:8]}_{clean_name}")
        dest.write_bytes(data)
        return dest

    pre_bytes = await before_file.read()
    post_bytes = await after_file.read()
    pre_path = _validated_save("pre", before_file, pre_bytes)
    post_path = _validated_save("post", after_file, post_bytes)

    res = run_satellite_comparison(
        incident_id=inc.id,
        disaster_type=inc.disaster_type,
        lat=inc.latitude,
        lon=inc.longitude,
        pre_image_path=pre_path,
        post_image_path=post_path,
        pre_date=pre_acquisition_date,
        post_date=post_acquisition_date,
        dataset=dataset,
    )

    row = SatelliteAnalysis(
        incident_id=inc.id,
        dataset=res["dataset"],
        pre_acquisition_date=res["pre_acquisition_date"],
        post_acquisition_date=res["post_acquisition_date"],
        is_historical=True,
        index_method=res["index_method"],
        affected_area_sqkm=res["affected_area_sqkm"],
        change_percentage=res["change_percentage"],
        mean_index_delta=res["mean_index_delta"],
        alignment_status=res["alignment_status"],
        pre_image_path=res.get("pre_image_path"),
        post_image_path=res.get("post_image_path"),
        diff_heatmap_path=res.get("diff_heatmap_path"),
        flood_overlay_path=res.get("flood_overlay_path"),
        geojson_overlay=res.get("geojson_overlay") or {},
        uncertainty_note=res["uncertainty_note"],
        status=res["status"],
        is_demo=inc.is_demo,
    )
    db.add(row)
    add_ledger_entry(
        db=db,
        incident_id=inc.id,
        observation=f"Temporal/satellite change analysis: {res['change_percentage']}% changed area (~{res['affected_area_sqkm']} sq km)",
        source=res["dataset"],
        method=res["index_method"],
        classification="ESTIMATED",
        location_quality="User-Provided Reference",
        acquisition_or_timestamp=f"{res['pre_acquisition_date']} -> {res['post_acquisition_date']}",
        verification_status=res["uncertainty_note"],
        is_demo=inc.is_demo,
    )
    update_incident_stage(db, inc, "SATELLITE DATA SEARCH", f"Comparison completed ({res['change_percentage']}% change)")
    db.commit()
    db.refresh(row)
    return row


@router.get("/{incident_id}", response_model=List[SatelliteAnalysisOut])
def list_satellite_analyses(incident_id: str, db: Session = Depends(get_db)):
    return (
        db.query(SatelliteAnalysis)
        .filter(SatelliteAnalysis.incident_id == incident_id)
        .order_by(SatelliteAnalysis.created_at.desc())
        .all()
    )
