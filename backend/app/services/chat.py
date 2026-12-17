from sqlalchemy import select
from sqlalchemy.orm import Session
from app.errors import NotFoundError
from app.llm.client import LLMClient
from app.llm.prompts import REPLY
from app.memory.base import Hit, MemoryStore
from app.models import Customer, Message, Policy, Promise
from app.services.extractor import capture, store_promise


async def reply(
    db: Session,
    memory: MemoryStore,
    llm: LLMClient,
    customer_id: int,
    conversation_id: str,
    text: str,
    use_memory: bool = True,
) -> tuple[Message, list[Hit], list[Promise]]:
    """Save customer message, optionally recall history, answer from active policies, save reply, capture promises."""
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

    policies = list(
        db.scalars(select(Policy).where(Policy.active.is_(True)).order_by(Policy.key.asc())).all()
    )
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
    )
    db.add(agent_msg)
    db.commit()
    db.refresh(agent_msg)

    extracted = await capture(agent_msg, policies, llm)
    promises: list[Promise] = []
    for idx, item in enumerate(extracted, start=1):
        policy = policy_by_key.get(item.policy_key)
        if policy is None:
            continue
        promise = await store_promise(db, memory, agent_msg, policy, item, idx)
        promises.append(promise)

    return agent_msg, hits, promises
