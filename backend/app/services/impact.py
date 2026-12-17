import asyncio
from datetime import date
from typing import Literal
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.errors import NotFoundError
from app.llm.client import LLMClient
from app.llm.prompts import JUDGE
from app.memory.base import Hit, MemoryStore
from app.models import Case, Change, Customer, Policy, Promise, utcnow
from app.services import drafts, learning, ranking


class VerdictResult(BaseModel):
    verdict: Literal["affected", "unaffected", "unsure"]
    reason: str


async def find_candidates(
    memory: MemoryStore,
    change: Change,
    old_policy: Policy,
    new_policy: Policy,
) -> list[Hit]:
    """
    Discover candidate promises via Hindsight recall (never SQL scan of Promise).
    Runs multiple queries (old claim, new claim, paraphrases) and dedupes by document_id.
    """
    queries = [
        old_policy.text,
        new_policy.text,
        f"promises about {change.policy_key} plan tier eligibility limits",
        f"customer commitments regarding {change.policy_key} {old_policy.text[:120]}",
    ]
    tags = ["kind:promise", f"policy:{change.policy_key}"]
    results = await asyncio.gather(
        *(memory.recall(query=q, tags=tags, max_tokens=2048) for q in queries)
    )
    seen: dict[str, Hit] = {}
    for hits in results:
        for hit in hits:
            if hit.document_id not in seen:
                seen[hit.document_id] = hit

    return list(seen.values())


async def judge(
    llm: LLMClient,
    promise: Promise,
    old_policy: Policy,
    new_policy: Policy,
) -> VerdictResult:
    """Determine if a promise is affected, unaffected, or unsure under the policy change."""
    user_prompt = (
        f"Policy Key: {promise.policy_key}\n"
        f"Old Policy (v{old_policy.version}): {old_policy.text}\n"
        f"New Policy (v{new_policy.version}): {new_policy.text}\n\n"
        f"Promise Claim: {promise.claim}\n"
        f"Promise Exact Quote: \"{promise.quote}\"\n"
        f"Conditional: {promise.conditional}\n"
    )
    return await llm.complete_json(JUDGE, user_prompt, VerdictResult)


async def analyze(
    db: Session,
    memory: MemoryStore,
    llm: LLMClient,
    change_id: int,
    use_memory: bool = True,
) -> dict:
    """
    Analyze impact of a policy change.
    - When use_memory is False: returns 0 candidates with an explanation and does NOT overwrite memory-ON cases.
    - When use_memory is True: idempotently discovers candidates via recall, judges, ranks, drafts for affected.
    """
    change = db.get(Change, change_id)
    if not change:
        raise NotFoundError(f"Change {change_id} not found")

    if not use_memory:
        return {
            "change_id": change.id,
            "status": change.status,
            "candidates": 0,
            "message": "Memory is OFF: Hindsight recall is disabled, so 0 historical promise candidates were discovered. Existing Memory ON cases were not overwritten.",
        }

    old_policy = db.scalar(
        select(Policy).where(Policy.key == change.policy_key, Policy.version == change.old_version)
    )
    new_policy = db.scalar(
        select(Policy).where(Policy.key == change.policy_key, Policy.version == change.new_version)
    )
    if not old_policy or not new_policy:
        raise NotFoundError("Associated policy versions not found")

    change.status = "running"
    change.error = None
    db.commit()

    try:
        hits = await find_candidates(memory, change, old_policy, new_policy)
        doc_ids = [h.document_id for h in hits]

        # Hydrate only the recalled document_ids from SQL
        promises: list[Promise] = []
        if doc_ids:
            promises = list(
                db.scalars(select(Promise).where(Promise.document_id.in_(doc_ids))).all()
            )

        max_value = float(db.scalar(select(func.max(Customer.deal_value))) or 100000.0)
        if max_value <= 0:
            max_value = 100000.0
        today = date.today()

        # Fetch precedent hint once per policy change (avoids N redundant reflect calls)
        shared_hint: str | None = None
        if promises:
            first_cust = db.get(Customer, promises[0].customer_id)
            probe_case = Case(
                change_id=change.id,
                promise_id=promises[0].id,
                verdict="affected",
                reason="",
                risk_score=0.0,
                draft="",
                status="open",
            )
            try:
                sugg = await learning.suggest(
                    memory, llm, probe_case, first_cust, promises[0], old_policy, new_policy
                )
                if sugg:
                    shared_hint = f"Suggested action: {sugg.action}. {sugg.rationale}"
            except Exception:
                shared_hint = None

        sem = asyncio.Semaphore(5)

        async def _eval_promise(promise: Promise):
            customer = db.get(Customer, promise.customer_id)
            if not customer:
                return None
            async with sem:
                verdict_res = await judge(llm, promise, old_policy, new_policy)
                risk = ranking.score(customer, promise, today=today, max_value=max_value)
                draft_text = ""
                if verdict_res.verdict == "affected":
                    draft_text = await drafts.draft(
                        llm, customer, promise, old_policy, new_policy, hint=shared_hint
                    )
                return promise, verdict_res, risk, draft_text

        evaluated = await asyncio.gather(*(_eval_promise(p) for p in promises))

        for item in evaluated:
            if item is None:
                continue
            promise, verdict_res, risk, draft_text = item
            existing_case = db.scalar(
                select(Case).where(Case.change_id == change.id, Case.promise_id == promise.id)
            )
            if existing_case:
                existing_case.verdict = verdict_res.verdict
                existing_case.reason = verdict_res.reason
                existing_case.risk_score = risk
                if existing_case.status == "open" and draft_text:
                    existing_case.draft = draft_text
                existing_case.updated_at = utcnow()
            else:
                db.add(
                    Case(
                        change_id=change.id,
                        promise_id=promise.id,
                        verdict=verdict_res.verdict,
                        reason=verdict_res.reason,
                        risk_score=risk,
                        draft=draft_text,
                        status="open",
                    )
                )

        change.status = "done"
        change.error = None
        db.commit()
        return {
            "change_id": change.id,
            "status": "done",
            "candidates": len(promises),
            "message": f"Analyzed {len(promises)} recalled promise candidates.",
        }
    except Exception as exc:
        db.rollback()
        change = db.get(Change, change_id)
        if change:
            change.status = "failed"
            change.error = str(exc)
            db.commit()
        raise
