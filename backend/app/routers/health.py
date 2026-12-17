from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.deps import get_db, get_llm, get_memory
from app.llm.client import LLMClient
from app.memory.base import MemoryStore
from app.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
async def health_check(
    db: Session = Depends(get_db),
    memory: MemoryStore = Depends(get_memory),
    llm: LLMClient = Depends(get_llm),
) -> HealthOut:
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    hindsight_ok = False
    try:
        hindsight_ok = await memory.health()
    except Exception:
        hindsight_ok = False

    llm_ok = False
    try:
        llm_ok = await llm.health()
    except Exception:
        llm_ok = False

    return HealthOut(
        db=db_status,
        hindsight="ok" if hindsight_ok else "unavailable",
        llm="ok" if llm_ok else "unconfigured",
    )
