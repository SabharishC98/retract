from fastapi import APIRouter, Depends, Query
from app.deps import get_memory, rate_limit, require_app_key
from app.memory.base import MemoryStore
from app.schemas import HitSchema, MemorySearchOut

router = APIRouter(prefix="/memory", tags=["memory"], dependencies=[Depends(require_app_key)])


@router.get(
    "/search",
    response_model=MemorySearchOut,
    dependencies=[Depends(rate_limit("memory_search", max_requests=30, window_seconds=60))],
)
async def search_memory(
    q: str = Query(..., min_length=1, max_length=500),
    kind: str | None = Query(default=None, max_length=40),
    memory: MemoryStore = Depends(get_memory),
) -> MemorySearchOut:
    tags = [f"kind:{kind}"] if kind else None
    hits = await memory.recall(query=q, tags=tags, max_tokens=2048)
    return MemorySearchOut(
        hits=[HitSchema(text=h.text, document_id=h.document_id, tags=h.tags) for h in hits]
    )
