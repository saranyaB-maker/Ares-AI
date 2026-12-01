from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.ai.commander_chat import query_mission_commander
from app.database.session import get_db
from app.models.schemas import CommanderQueryRequest

router = APIRouter(prefix="/api/commander", tags=["AI Mission Commander"])


@router.post("/query")
async def ask_commander(payload: CommanderQueryRequest, db: Session = Depends(get_db)):
    return await query_mission_commander(db, payload.incident_id, payload.question)
