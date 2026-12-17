from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.deps import get_db, get_llm, get_memory, rate_limit, require_app_key
from app.llm.client import LLMClient
from app.memory.base import MemoryStore
from app.schemas import ChatRequest, ChatResponse, HitSchema, MessageOut, PromiseOut
from app.services import chat as chat_service

router = APIRouter(prefix="/chat", tags=["chat"], dependencies=[Depends(require_app_key)])


@router.post("", response_model=ChatResponse, dependencies=[Depends(rate_limit("chat", max_requests=30, window_seconds=60))])
async def post_chat(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    memory: MemoryStore = Depends(get_memory),
    llm: LLMClient = Depends(get_llm),
) -> ChatResponse:
    agent_msg, hits, promises = await chat_service.reply(
        db=db,
        memory=memory,
        llm=llm,
        customer_id=payload.customer_id,
        conversation_id=payload.conversation_id,
        text=payload.text,
        use_memory=payload.use_memory,
    )
    return ChatResponse(
        reply=MessageOut.model_validate(agent_msg),
        hits=[HitSchema(text=h.text, document_id=h.document_id, tags=h.tags) for h in hits],
        promises=[PromiseOut.model_validate(p) for p in promises],
    )


@router.post("/{message_id}/retry-capture")
async def retry_capture(
    message_id: int,
    db: Session = Depends(get_db),
    memory: MemoryStore = Depends(get_memory),
    llm: LLMClient = Depends(get_llm),
) -> dict:
    msg, promises = await chat_service.retry_capture(db=db, memory=memory, llm=llm, message_id=message_id)
    return {
        "message": MessageOut.model_validate(msg),
        "promises": [PromiseOut.model_validate(p) for p in promises],
    }
