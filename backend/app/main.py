import logging
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from app.api import (
    agents,
    analysis,
    analytics,
    auth,
    commander,
    demo,
    evidence,
    geospatial,
    incidents,
    integrations,
    priority,
    reports,
    resources,
    satellite,
    simulator,
)
from app.config.settings import BASE_DIR, settings
from app.database.session import Base, engine
from app.services.security import RateLimitMiddleware, SecurityHeadersMiddleware, safe_resolve_path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ares_ai")

# Create SQLite/Postgres tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="ARES AI — Agentic Rescue & Emergency Intelligence System",
    description="Disaster assessment, satellite-to-UAV intelligence, multi-agent rescue planning API.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"^https://ares-ai[a-z0-9-]*\.vercel\.app$",
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Requested-With", "X-API-Key"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, max_requests=400, window_seconds=60)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please check server logs."},
    )


app.include_router(auth.router)
app.include_router(incidents.router)
app.include_router(evidence.router)
app.include_router(satellite.router)
app.include_router(analysis.router)
app.include_router(geospatial.router)
app.include_router(agents.router)
app.include_router(priority.router)
app.include_router(simulator.router)
app.include_router(resources.router)
app.include_router(reports.router)
app.include_router(integrations.router)
app.include_router(demo.router)
app.include_router(commander.router)
app.include_router(analytics.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "ARES AI Backend",
        "disclaimer": "ARES AI is a decision-support prototype and not a replacement for trained emergency responders.",
    }


ALLOWED_MEDIA_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov", ".avi", ".pdf", ".csv", ".geojson"}


@app.get("/api/media")
def serve_media_file(path: str):
    """
    Safely serve processed or uploaded media files (annotated images, videos, satellite heatmaps)
    strictly constrained within uploads/ or processed/ directories.
    """
    if not path or "\x00" in path:
        return JSONResponse(status_code=400, content={"detail": "Invalid media path"})

    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = BASE_DIR / candidate

    if candidate.suffix.lower() not in ALLOWED_MEDIA_EXTS:
        return JSONResponse(status_code=403, content={"detail": "Unsupported media file type"})

    for allowed_root in (settings.upload_path, settings.processed_path):
        try:
            resolved = safe_resolve_path(allowed_root, candidate)
            if resolved.exists() and resolved.is_file():
                return FileResponse(str(resolved))
        except ValueError:
            continue

    return JSONResponse(status_code=404, content={"detail": "Media file not found or access denied"})
