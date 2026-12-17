from typing import Literal
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.errors import ConflictError, NotFoundError
from app.llm.client import LLMClient
from app.memory.base import MemoryStore
from app.models import Case, Customer, Policy, Promise, utcnow
from app.schemas import HitSchema, SuggestionOut


class _SuggestionClassification(BaseModel):
    action: Literal["grandfather", "notify", "offer"]
    rationale: str


_decision_epoch: int = 0
_suggestion_cache: dict[tuple, SuggestionOut | None] = {}


def invalidate_cache() -> None:
    """Invalidate cached learning suggestions when decisions or memory change."""
    global _decision_epoch
    _decision_epoch += 1
    _suggestion_cache.clear()


async def decide(
    db: Session,
    memory: MemoryStore,
    case_id: int,
    action: Literal["approve", "reject"],
    reason: str,
    actor: str,
) -> Case:
    """Validate transition (open -> approved|rejected) and retain the decision in Hindsight."""
    case = db.get(Case, case_id)
    if not case:
        raise NotFoundError(f"Case {case_id} not found")
    if case.status != "open":
        raise ConflictError(f"Cannot decide case {case_id} from status '{case.status}'")
    if action == "approve":
        if not (case.draft or "").strip():
            raise ConflictError(f"Cannot approve case {case_id} with an empty draft")
        if case.verdict == "unaffected":
            raise ConflictError(f"Cannot approve remediation for unaffected case {case_id}")

    promise = db.get(Promise, case.promise_id)
    customer = db.get(Customer, promise.customer_id) if promise else None

    new_status = "approved" if action == "approve" else "rejected"
    now = utcnow()

    case.status = new_status
    case.decided_by = actor
    case.decision_reason = reason
    case.updated_at = now
    db.flush()

    doc_id = f"decision:{case.id}"
    tags = ["kind:decision"]
    if promise:
        tags.append(f"customer:{promise.customer_id}")
        tags.append(f"policy:{promise.policy_key}")

    customer_desc = f"{customer.name} ({customer.plan}, ${customer.deal_value:,.0f})" if customer else "Unknown customer"
    policy_desc = f"{promise.policy_key} v{promise.policy_version}" if promise else "unknown policy"
    claim_desc = promise.claim if promise else ""

    content = (
        f"Decision for case {case.id} on {policy_desc} for {customer_desc}: "
        f"verdict={case.verdict}, action={new_status} by {actor}. "
        f"Promise: {claim_desc}. Reason: {reason}"
    )

    try:
        await memory.retain(
            content=content,
            document_id=doc_id,
            tags=tags,
            context=f"Human decision on case {case.id}",
            timestamp=now,
        )
    except Exception:
        db.rollback()
        raise

    invalidate_cache()
    db.commit()
    db.refresh(case)
    return case


async def suggest(
    memory: MemoryStore,
    llm: LLMClient,
    case: Case,
    customer: Customer | None,
    promise: Promise | None,
    old_policy: Policy | None = None,
    new_policy: Policy | None = None,
) -> SuggestionOut | None:
    """Reflect over kind:decision to suggest grandfather|notify|offer with sources; None if no sources."""
    policy_key = promise.policy_key if promise else ""
    plan = customer.plan if customer else "unknown"
    deal_value = customer.deal_value if customer else 0.0
    claim = promise.claim if promise else ""
    old_v = old_policy.version if old_policy else 0
    new_v = new_policy.version if new_policy else 0
    bank_id = getattr(memory, "_bank_id", "")
    model_name = getattr(llm, "_model", type(llm).__name__)

    cache_key = (
        id(memory),
        bank_id,
        policy_key,
        plan,
        round(float(deal_value), 2),
        claim,
        old_v,
        new_v,
        case.verdict,
        model_name,
        _decision_epoch,
    )
    if cache_key in _suggestion_cache:
        return _suggestion_cache[cache_key]

    query = (
        f"Based on past human decisions for policy {policy_key}, "
        f"what should we do for a {plan} customer (deal value ${deal_value:,.0f}) "
        f"with promise '{claim}' and verdict '{case.verdict}'? "
        f"Should we grandfather, notify, or offer an alternative?"
    )

    reflection = await memory.reflect(query=query, tags=["kind:decision"])
    if not reflection.sources:
        _suggestion_cache[cache_key] = None
        return None

    sources = [
        HitSchema(text=s.text, document_id=s.document_id, tags=s.tags)
        for s in reflection.sources
    ]

    sys_prompt = (
        "You classify a remediation recommendation into one of: 'grandfather', 'notify', or 'offer'. "
        "Base your choice strictly on the provided reflection and past decision sources."
    )
    sources_text = "\n".join(f"- [{s.document_id}] {s.text}" for s in sources)
    user_prompt = (
        f"Case verdict: {case.verdict}\n"
        f"Customer: {plan}, ${deal_value:,.0f}\n"
        f"Reflection: {reflection.text}\n"
        f"Past decision sources:\n{sources_text}\n"
        f"Return JSON: {{\"action\": \"grandfather\"|\"notify\"|\"offer\", \"rationale\": str}}"
    )
    parsed = await llm.complete_json(sys_prompt, user_prompt, _SuggestionClassification)
    result = SuggestionOut(
        action=parsed.action,
        rationale=parsed.rationale,
        sources=sources,
    )
    _suggestion_cache[cache_key] = result
    return result
