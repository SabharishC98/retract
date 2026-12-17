from fastapi import Depends, Header
from sqlalchemy.orm import Session
from app.config import Settings, get_settings
from app.db import get_db
from app.errors import UnauthorizedError
from app.llm.client import LLMClient, get_llm_client
from app.memory.base import MemoryStore
from app.memory.hindsight import get_memory_store


def require_app_key(
    x_app_key: str | None = Header(default=None, alias="X-App-Key"),
    settings: Settings = Depends(get_settings),
) -> None:
    if not x_app_key or x_app_key != settings.app_key:
        raise UnauthorizedError("Invalid or missing X-App-Key")


def require_admin_key(
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
    settings: Settings = Depends(get_settings),
) -> None:
    if not x_admin_key or x_admin_key != settings.admin_key:
        raise UnauthorizedError("Invalid or missing X-Admin-Key")


def get_memory() -> MemoryStore:
    return get_memory_store()


def get_llm() -> LLMClient:
    return get_llm_client()


DbDep = Session
