from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.services.demo_service import launch_live_demo, reset_demo_data
from app.services.security import require_operator_auth

router = APIRouter(prefix="/api/demo", tags=["Demonstration Mode"])


@router.post("/launch")
async def launch_demo_endpoint(
    _auth: dict = Depends(require_operator_auth),
    db: Session = Depends(get_db),
):
    return await launch_live_demo(db)


@router.post("/reset")
def reset_demo_endpoint(
    _auth: dict = Depends(require_operator_auth),
    db: Session = Depends(get_db),
):
    removed = reset_demo_data(db)
    return {"reset": True, "demo_incidents_removed": removed}
