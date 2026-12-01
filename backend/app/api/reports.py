from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.config.settings import settings
from app.database.session import get_db
from app.models.orm import Incident, MissionReport
from app.reports.generator import generate_mission_reports
from app.services.security import require_operator_auth, safe_resolve_path

router = APIRouter(prefix="/api/reports", tags=["Reports & Exports"])


class GenerateReportRequest(BaseModel):
    incident_id: str


@router.post("/generate")
def generate_report(
    payload: GenerateReportRequest,
    _auth: dict = Depends(require_operator_auth),
    db: Session = Depends(get_db),
):
    inc = db.query(Incident).filter(Incident.id == payload.incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    files = generate_mission_reports(db, inc.id)
    rpt = MissionReport(
        incident_id=inc.id,
        title=f"Mission Intelligence Report — {inc.title}",
        report_type="full_mission_briefing",
        pdf_path=files["pdf_path"],
        csv_path=files["csv_path"],
        geojson_path=files["geojson_path"],
        summary_json=files["summary_json"],
        is_demo=inc.is_demo,
    )
    db.add(rpt)
    db.commit()
    db.refresh(rpt)
    return {
        "id": rpt.id,
        "incident_id": rpt.incident_id,
        "title": rpt.title,
        "summary_json": rpt.summary_json,
        "is_demo": rpt.is_demo,
        "created_at": rpt.created_at,
    }


@router.get("/{incident_id}")
def list_reports(incident_id: str, db: Session = Depends(get_db)):
    rows = (
        db.query(MissionReport)
        .filter(MissionReport.incident_id == incident_id)
        .order_by(MissionReport.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "incident_id": r.incident_id,
            "title": r.title,
            "summary_json": r.summary_json,
            "is_demo": r.is_demo,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/{report_id}/download")
def download_report(
    report_id: str,
    format: str = Query("pdf", pattern="^(pdf|csv|geojson)$"),
    db: Session = Depends(get_db),
):
    rpt = db.query(MissionReport).filter(MissionReport.id == report_id).first()
    if not rpt:
        raise HTTPException(status_code=404, detail="Report not found")

    path_map = {
        "pdf": (rpt.pdf_path, "application/pdf", f"ares_report_{rpt.incident_id}.pdf"),
        "csv": (rpt.csv_path, "text/csv", f"ares_detections_{rpt.incident_id}.csv"),
        "geojson": (rpt.geojson_path, "application/geo+json", f"ares_geospatial_{rpt.incident_id}.geojson"),
    }
    raw_path, media_type, dl_name = path_map[format]
    if not raw_path:
        raise HTTPException(status_code=404, detail=f"No {format} artifact generated")

    try:
        safe_path = safe_resolve_path(settings.processed_path, Path(raw_path))
    except ValueError:
        raise HTTPException(status_code=403, detail="Invalid report path")

    if not safe_path.exists():
        raise HTTPException(status_code=404, detail="Report file missing on disk")

    return FileResponse(path=str(safe_path), media_type=media_type, filename=dl_name)
