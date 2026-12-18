from sqlalchemy import select
from sqlalchemy.orm import Session
from app.errors import ConflictError, NotFoundError
from app.llm.client import LLMClient
from app.llm.prompts import DRAFT
from app.memory.base import MemoryStore
from app.models import Case, Change, Customer, Policy, Promise, utcnow
from app.services import learning


async def draft(
    llm: LLMClient,
    customer: Customer,
    promise: Promise,
    old_policy: Policy,
    new_policy: Policy,
    hint: str | None = None,
) -> str:
    """Generate a customer outreach draft stating what was said, what changed, the date, and the offer."""
    offer_hint = hint or (
        "Acknowledge the prior commitment, explain the new policy effective date clearly, "
        "and invite the customer to reply to review transition options with their account team. "
        "Do NOT invent discounts or credits."
    )
    user_prompt = (
        f"Customer: {customer.name} (Plan: {customer.plan})\n"
        f"What was previously told (quote): \"{promise.quote}\"\n"
        f"Normalized claim: {promise.claim}\n"
        f"Old Policy ({old_policy.key} v{old_policy.version}): {old_policy.text}\n"
        f"New Policy ({new_policy.key} v{new_policy.version}, effective {new_policy.effective_at.date().isoformat()}): "
        f"{new_policy.text}\n"
        f"Guidance / Offer Hint: {offer_hint}\n"
    )
    return await llm.complete_text(DRAFT, user_prompt)


def update_draft(db: Session, case_id: int, text: str) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise NotFoundError(f"Case {case_id} not found")
    if case.status in ("sent", "rejected"):
        raise ConflictError(f"Cannot edit draft when case status is '{case.status}'")
    if case.status == "approved":
        case.status = "open"
        case.decided_by = None
        case.decision_reason = None
    case.draft = text
    case.updated_at = utcnow()
    db.commit()
    db.refresh(case)
    return case


async def apply_suggestion(
    db: Session,
    memory: MemoryStore,
    llm: LLMClient,
    case_id: int,
) -> Case:
    """Apply the Hindsight learned suggestion to the case draft only when explicitly requested by a human."""
    case = db.get(Case, case_id)
    if not case:
        raise NotFoundError(f"Case {case_id} not found")
    if case.status in ("sent", "rejected"):
        raise ConflictError(f"Cannot apply suggestion when case status is '{case.status}'")

    promise = db.get(Promise, case.promise_id)
    customer = db.get(Customer, promise.customer_id) if promise else None
    change = db.get(Change, case.change_id)
    if not promise or not customer or not change:
        raise NotFoundError(f"Case {case_id} context not found")

    old_policy = (
        db.scalar(
            select(Policy).where(
                Policy.key == change.policy_key, Policy.version == promise.policy_version
            )
        )
        if promise.policy_key == change.policy_key
        else None
    ) or db.scalar(
        select(Policy).where(Policy.key == change.policy_key, Policy.version == change.old_version)
    )
    new_policy = db.scalar(
        select(Policy).where(Policy.key == change.policy_key, Policy.version == change.new_version)
    )
    if not old_policy or not new_policy:
        raise NotFoundError("Associated policy versions not found")

    sugg = await learning.suggest(
        memory=memory,
        llm=llm,
        case=case,
        customer=customer,
        promise=promise,
        old_policy=old_policy,
        new_policy=new_policy,
    )
    if sugg is None:
        raise ConflictError("No learned suggestion available to apply")

    hint = (
        f"Proposed remediation (pending human approval): {sugg.action}. {sugg.rationale} "
        "Note: this is a proposed option and must not be framed as already approved unless confirmed."
    )
    case.draft = await draft(llm, customer, promise, old_policy, new_policy, hint=hint)
    if case.status == "approved":
        case.status = "open"
        case.decided_by = None
        case.decision_reason = None
    case.updated_at = utcnow()
    db.commit()
    db.refresh(case)
    return case


async def send(db: Session, memory: MemoryStore, case_id: int) -> Case:
    """Simulated send: only from approved; marks promise corrected and retains correction in Hindsight."""
    case = db.get(Case, case_id)
    if not case:
        raise NotFoundError(f"Case {case_id} not found")
    if case.status != "approved":
        raise ConflictError(f"Case {case_id} must be 'approved' before sending (current status: '{case.status}')")
    if not (case.draft or "").strip():
        raise ConflictError(f"Cannot send case {case_id} with an empty draft")
    if case.verdict == "unaffected":
        raise ConflictError(f"Cannot send remediation for unaffected case {case_id}")

    promise = db.get(Promise, case.promise_id)
    if promise and promise.status != "live":
        raise ConflictError(f"Cannot send stale case {case_id}: promise status is '{promise.status}'")

    now = utcnow()
    case.status = "sent"
    case.updated_at = now

    if promise:
        promise.status = "corrected"
        doc_id = f"correction:{case.id}"
        tags = [
            "kind:correction",
            f"customer:{promise.customer_id}",
            f"policy:{promise.policy_key}",
        ]
        content = (
            f"Correction sent for case {case.id} (promise {promise.document_id}, "
            f"customer {promise.customer_id}, policy {promise.policy_key}): "
            f"Previous claim '{promise.claim}' was corrected/remediated."
        )
        try:
            await memory.retain(
                content=content,
                document_id=doc_id,
                tags=tags,
                context=f"Simulated send for case {case.id}",
                timestamp=now,
            )
        except Exception:
            db.rollback()
            raise

    db.commit()
    db.refresh(case)
    return case
