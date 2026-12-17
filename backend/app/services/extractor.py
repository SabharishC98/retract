from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.llm.client import LLMClient
from app.llm.prompts import EXTRACT
from app.memory.base import MemoryStore
from app.models import Message, Policy, Promise


class ExtractedItem(BaseModel):
    policy_key: str
    claim: str
    quote: str
    conditional: bool = False


class ExtractionResult(BaseModel):
    promises: list[ExtractedItem] = Field(default_factory=list)


async def capture(
    message: Message,
    policies: list[Policy],
    llm: LLMClient,
) -> list[ExtractedItem]:
    """Extract commitments made by the agent only; drop any whose quote is not a substring of the message."""
    if message.role != "agent" or not policies:
        return []

    policy_block = "\n".join(f"- {p.key} (v{p.version}): {p.text}" for p in policies)
    user_prompt = (
        f"Active Policies:\n{policy_block}\n\n"
        f"Agent Reply:\n{message.text}"
    )
    result = await llm.complete_json(EXTRACT, user_prompt, ExtractionResult)
    valid_keys = {p.key for p in policies}

    verified: list[ExtractedItem] = []
    for item in result.promises:
        if item.policy_key not in valid_keys:
            continue
        if not item.quote or item.quote not in message.text:
            continue
        verified.append(item)
    return verified


async def store_promise(
    db: Session,
    memory: MemoryStore,
    message: Message,
    policy: Policy,
    item: ExtractedItem,
    index: int,
) -> Promise:
    """Write Promise to SQL, supersede prior live promises on same customer+policy, and retain in Hindsight; roll back on retain failure."""
    prior_live = list(
        db.scalars(
            select(Promise).where(
                Promise.customer_id == message.customer_id,
                Promise.policy_key == policy.key,
                Promise.status == "live",
            )
        ).all()
    )
    for old_p in prior_live:
        old_p.status = "superseded"

    document_id = f"promise:{message.conversation_id}:{message.id}:{index}"
    promise = Promise(
        customer_id=message.customer_id,
        conversation_id=message.conversation_id,
        policy_key=policy.key,
        policy_version=policy.version,
        claim=item.claim,
        quote=item.quote,
        conditional=item.conditional,
        status="live",
        document_id=document_id,
    )
    db.add(promise)
    db.flush()

    tags = [
        "kind:promise",
        f"customer:{message.customer_id}",
        f"policy:{policy.key}",
    ]
    content = (
        f"Customer {message.customer_id} was promised (policy {policy.key} v{policy.version}): "
        f"{item.claim}. Exact quote: \"{item.quote}\". Conditional: {item.conditional}."
    )
    try:
        await memory.retain(
            content=content,
            document_id=document_id,
            tags=tags,
            context=f"Support conversation {message.conversation_id}",
            timestamp=message.created_at,
        )
    except Exception:
        db.rollback()
        raise

    db.commit()
    db.refresh(promise)
    return promise
