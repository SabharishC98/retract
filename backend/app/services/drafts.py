from sqlalchemy.orm import Session
from app.errors import ConflictError, NotFoundError
from app.llm.client import LLMClient
from app.llm.prompts import DRAFT
from app.models import Case, Customer, Policy, Promise, utcnow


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
    case.draft = text
    case.updated_at = utcnow()
    db.commit()
    db.refresh(case)
    return case


def send(db: Session, case_id: int) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise NotFoundError(f"Case {case_id} not found")
    if case.status != "approved":
        raise ConflictError(f"Case {case_id} must be 'approved' before sending (current status: '{case.status}')")
    case.status = "sent"
    case.updated_at = utcnow()
    db.commit()
    db.refresh(case)
    return case
