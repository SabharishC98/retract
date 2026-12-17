from datetime import timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.errors import ConflictError, NotFoundError
from app.llm.client import LLMClient
from app.llm.prompts import REPLY
from app.memory.base import Hit, MemoryStore
from app.models import Customer, Message, Policy, Promise, utcnow
from app.services.extractor import capture, store_promise


def get_effective_policies(db: Session) -> list[Policy]:
    """Return the latest policy version per key whose effective_at <= now."""
    now = utcnow()
    all_policies = list(
        db.scalars(select(Policy).order_by(Policy.key.asc(), Policy.version.desc())).all()
    )
    latest_by_key: dict[str, Policy] = {}
    for p in all_policies:
        eff = p.effective_at if p.effective_at.tzinfo else p.effective_at.replace(tzinfo=timezone.utc)
        if eff <= now and p.key not in latest_by_key:
            latest_by_key[p.key] = p
    return list(latest_by_key.values())


async def reply(
    db: Session,
    memory: MemoryStore,
    llm: LLMClient,
    customer_id: int,
    conversation_id: str,
    text: str,
    use_memory: bool = True,
) -> tuple[Message, list[Hit], list[Promise]]:
    """Save customer message, optionally recall history, answer from effective policies, save reply, capture promises."""
    customer = db.get(Customer, customer_id)
    if not customer:
        raise NotFoundError(f"Customer {customer_id} not found")

    customer_msg = Message(
        customer_id=customer_id,
        conversation_id=conversation_id,
        role="customer",
        text=text,
    )
    db.add(customer_msg)
    db.commit()
    db.refresh(customer_msg)

    hits: list[Hit] = []
    if use_memory:
        hits = await memory.recall(
            query=text,
            tags=[f"customer:{customer_id}"],
            max_tokens=1500,
        )

    policies = get_effective_policies(db)
    policy_by_key = {p.key: p for p in policies}

    policy_text = "\n".join(f"- [{p.key} v{p.version}] {p.text}" for p in policies) or "(No active policies)"
    memory_text = "\n".join(f"- ({h.document_id}) {h.text}" for h in hits) if hits else "(None)"

    user_prompt = (
        f"Customer: {customer.name} (Plan: {customer.plan}, Deal Value: ${customer.deal_value:,.0f})\n\n"
        f"Active Policies:\n{policy_text}\n\n"
        f"Recalled Customer History:\n{memory_text}\n\n"
        f"<customer_message>\n{text}\n</customer_message>"
    )

    reply_text = await llm.complete_text(REPLY, user_prompt)

    agent_msg = Message(
        customer_id=customer_id,
        conversation_id=conversation_id,
        role="agent",
        text=reply_text,
        capture_pending=False,
    )
    db.add(agent_msg)
    db.commit()
    db.refresh(agent_msg)

    promises: list[Promise] = []
    try:
        extracted = await capture(agent_msg, policies, llm)
        for idx, item in enumerate(extracted, start=1):
            policy = policy_by_key.get(item.policy_key)
            if policy is None:
                continue
            promise = await store_promise(db, memory, agent_msg, policy, item, idx, llm=llm)
            promises.append(promise)
    except Exception:
        # Chat resilience: never lose the reply shown to a customer; mark capture_pending for retry.
        db.rollback()
        persisted = db.get(Message, agent_msg.id)
        if persisted:
            persisted.capture_pending = True
            db.commit()
            db.refresh(persisted)
            agent_msg = persisted

    return agent_msg, hits, promises


async def retry_capture(
    db: Session,
    memory: MemoryStore,
    llm: LLMClient,
    message_id: int,
) -> tuple[Message, list[Promise]]:
    """Retry promise extraction & retention for a capture_pending agent message."""
    msg = db.get(Message, message_id)
    if not msg:
        raise NotFoundError(f"Message {message_id} not found")
    if msg.role != "agent":
        raise ConflictError("Only agent messages can be captured for promises")

    policies = get_effective_policies(db)
    policy_by_key = {p.key: p for p in policies}

    extracted = await capture(msg, policies, llm)
    promises: list[Promise] = []
    for idx, item in enumerate(extracted, start=1):
        policy = policy_by_key.get(item.policy_key)
        if policy is None:
            continue
        doc_id = f"promise:{msg.conversation_id}:{msg.id}:{idx}"
        existing = db.scalar(select(Promise).where(Promise.document_id == doc_id))
        if existing:
            promises.append(existing)
            continue
        promise = await store_promise(db, memory, msg, policy, item, idx, llm=llm)
        promises.append(promise)

    msg.capture_pending = False
    db.commit()
    db.refresh(msg)
    return msg, promises
