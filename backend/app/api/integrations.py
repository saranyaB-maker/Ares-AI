from datetime import datetime, timezone
import httpx
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.ai.gemini_service import gemini_service
from app.config.settings import settings
from app.database.session import get_db
from app.models.orm import SystemIntegration
from app.satellite.earth_engine import earth_engine_adapter
from app.services.security import require_operator_auth
from app.vision.detector import get_yolo_model

router = APIRouter(prefix="/api/integrations", tags=["System Integrations"])


async def _check_google_maps() -> dict:
    if not settings.GOOGLE_MAPS_API_KEY:
        return {
            "configured": False,
            "connected": False,
            "status_message": "Not configured (GOOGLE_MAPS_API_KEY missing); OpenStreetMap/OSRM fallback active",
        }
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            r = await client.get(
                "https://maps.googleapis.com/maps/api/geocode/json",
                params={"address": "New Delhi", "key": settings.GOOGLE_MAPS_API_KEY},
            )
            data = r.json()
            if data.get("status") == "OK":
                return {"configured": True, "connected": True, "status_message": "Connected (Geocoding/Places/Routes)"}
            return {
                "configured": True,
                "connected": False,
                "status_message": f"Google Maps API status: {data.get('status')} — {data.get('error_message', '')}",
            }
    except Exception as exc:
        return {"configured": True, "connected": False, "status_message": f"Google Maps error: {exc}"}


def _check_yolo() -> dict:
    model, err = get_yolo_model()
    if model is not None:
        return {"configured": True, "connected": True, "status_message": f"Loaded {model.model_path.name} (Real YOLOv8 Inference Ready)"}
    return {"configured": False, "connected": False, "status_message": err or "YOLO weights unavailable"}


@router.get("/status")
def get_integrations_status(db: Session = Depends(get_db)):
    rows = db.query(SystemIntegration).all()
    if not rows:
        # Return live un-tested configuration visibility without falsely claiming connected
        return [
            {
                "integration_key": "gemini",
                "display_name": "Google Gemini API",
                "configured": gemini_service.is_configured(),
                "connected": False,
                "status_message": "Configured (click Test Connections to verify)" if gemini_service.is_configured() else "Not configured — deterministic fallback active",
            },
            {
                "integration_key": "google_maps",
                "display_name": "Google Maps Platform",
                "configured": bool(settings.GOOGLE_MAPS_API_KEY),
                "connected": False,
                "status_message": "Configured (click Test Connections to verify)" if settings.GOOGLE_MAPS_API_KEY else "Not configured — OpenStreetMap & OSRM fallback active",
            },
            {
                "integration_key": "earth_engine",
                "display_name": "Google Earth Engine",
                "configured": settings.EARTH_ENGINE_ENABLED,
                "connected": False,
                "status_message": "Enabled (click Test Connections)" if settings.EARTH_ENGINE_ENABLED else "Disabled — Optical scene comparison fallback active",
            },
            {
                "integration_key": "yolo",
                "display_name": "Ultralytics YOLO Vision",
                **_check_yolo(),
            },
        ]
    return [
        {
            "integration_key": r.integration_key,
            "display_name": r.display_name,
            "configured": r.configured,
            "connected": r.connected,
            "status_message": r.status_message,
            "last_checked_at": r.last_checked_at,
        }
        for r in rows
    ]


@router.post("/test")
async def test_all_integrations(
    _auth: dict = Depends(require_operator_auth),
    db: Session = Depends(get_db),
):
    """Actively test each external integration without ever faking a connected status."""
    gem_res = await gemini_service.test_connection()
    gmap_res = await _check_google_maps()
    ee_res = earth_engine_adapter.test_connection()
    yolo_res = _check_yolo()

    checks = [
        ("gemini", "Google Gemini API", gem_res),
        ("google_maps", "Google Maps Platform", gmap_res),
        ("earth_engine", "Google Earth Engine", ee_res),
        ("yolo", "Ultralytics YOLO Vision", yolo_res),
    ]

    now = datetime.now(timezone.utc)
    out = []
    for key, label, res in checks:
        row = db.query(SystemIntegration).filter(SystemIntegration.integration_key == key).first()
        if not row:
            row = SystemIntegration(integration_key=key, display_name=label)
            db.add(row)
        row.configured = res["configured"]
        row.connected = res["connected"]
        row.status_message = res["status_message"]
        row.last_checked_at = now
        out.append({
            "integration_key": key,
            "display_name": label,
            "configured": row.configured,
            "connected": row.connected,
            "status_message": row.status_message,
            "last_checked_at": now.isoformat(),
        })
    db.commit()
    return out
