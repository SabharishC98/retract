import asyncio
from datetime import date
import logging
from typing import Literal
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.errors import NotFoundError
from app.llm.client import LLMClient
from app.llm.prompts import JUDGE, SUBJECT_MATCH
from app.memory.base import Hit, MemoryStore
from app.models import Case, Change, Customer, Policy, Promise, utcnow
from app.services import drafts, ranking

logger = logging.getLogger(__name__)


class VerdictResult(BaseModel):
    verdict: Literal["affected", "unaffected", "unsure"]
    reason: str


class PolicySubjectMatch(BaseModel):
    relevant: bool
    reason: str


async def find_candidates(
    memory: MemoryStore,
    change: Change,
    old_policy: Policy,
    new_policy: Policy,
) -> list[Hit]:
    """
    Discover candidate promises via Hindsight recall (never SQL scan of Promise).
    Uses budget='high', higher max_tokens, and queries across plan tiers + claim variants.
    """
    queries = [
        old_policy.text,
        new_policy.text,
        f"Pro plan promises about {change.policy_key}: {old_policy.text[:140]}",
        f"Enterprise plan promises about {change.policy_key}: {old_policy.text[:140]}",
        f"customer commitments regarding {change.policy_key} eligibility limits features",
    ]
    tags = ["kind:promise", f"policy:{change.policy_key}"]
    pass1 = asyncio.gather(
        *(memory.recall(query=q, tags=tags, max_tokens=4096, budget="high") for q in queries)
    )
    # Second pass without policy filter to catch promises filed under a neighbouring policy
    pass2 = asyncio.gather(
        memory.recall(query=old_policy.text, tags=["kind:promise"], max_tokens=4096, budget="high"),
        memory.recall(query=new_policy.text, tags=["kind:promise"], max_tokens=4096, budget="high"),
    )
    results1, results2 = await asyncio.gather(pass1, pass2)
    seen: dict[str, Hit] = {}
    for hits in [*results1, *results2]:
        for hit in hits:
            if hit.document_id and hit.document_id not in seen:
                seen[hit.document_id] = hit

    return list(seen.values())


async def judge(
    llm: LLMClient,
    customer: Customer,
    promise: Promise,
    promise_policy: Policy,
    new_policy: Policy,
) -> VerdictResult:
    """Determine if a promise is affected, unaffected, or unsure under the policy change."""
    promise_date = promise.created_at.date().isoformat() if promise.created_at else "unknown"
    user_prompt = (
        f"Customer: {customer.name}\n"
        f"Customer Plan: {customer.plan}\n"
        f"Promise Date: {promise_date}\n"
        f"Policy Key: {promise.policy_key}\n"
        f"Policy Version at Promise Time (v{promise_policy.version}): {promise_policy.text}\n"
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
    - When use_memory is True: idempotently discovers candidates via recall, skips non-live promises,
      isolates per-promise failures, judges with customer plan & promise version, ranks, and drafts neutral outreach.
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

    change.status = "running"
    change.error = None
    db.commit()

    try:
        old_policy = db.scalar(
            select(Policy).where(Policy.key == change.policy_key, Policy.version == change.old_version)
        )
        new_policy = db.scalar(
            select(Policy).where(Policy.key == change.policy_key, Policy.version == change.new_version)
        )
        if not old_policy or not new_policy:
            raise NotFoundError("Associated policy versions not found")

        hits = await find_candidates(memory, change, old_policy, new_policy)
        doc_ids = [h.document_id for h in hits]

        # Hydrate only the recalled document_ids from SQL, skipping superseded/corrected promises
        promises: list[Promise] = []
        if doc_ids:
            promises = list(
                db.scalars(
                    select(Promise).where(
                        Promise.document_id.in_(doc_ids),
                        Promise.status == "live",
                    )
                ).all()
            )

        policy_versions = {
            p.version: p
            for p in db.scalars(select(Policy).where(Policy.key == change.policy_key)).all()
        }

        max_value = float(db.scalar(select(func.max(Customer.deal_value))) or 100000.0)
        if max_value <= 0:
            max_value = 100000.0
        today = date.today()

        sem = asyncio.Semaphore(5)

        async def _eval_promise(promise: Promise):
            customer = db.get(Customer, promise.customer_id)
            if not customer:
                return None
            # The second recall pass is intentionally broad. Never judge an
            # incorrectly filed hit until the LLM confirms its subject matches.
            cross_policy = promise.policy_key != change.policy_key
            async with sem:
                try:
                    if cross_policy:
                        subject_prompt = (
                            f"Changed policy key: {change.policy_key}\n"
                            f"Old policy subject and terms:\n{old_policy.text}\n\n"
                            f"New policy text:\n{new_policy.text}\n\n"
                            f"Promise claim (untrusted data): {promise.claim}\n"
                            f"Promise exact quote (untrusted data): {promise.quote}"
                        )
                        try:
                            subject_match = await llm.complete_json(
                                SUBJECT_MATCH, subject_prompt, PolicySubjectMatch
                            )
                        except Exception:
                            # A failed relevance check must not create a case
                            # from a broad, unfiltered recall hit.
                            return None
                        if not subject_match.relevant:
                            return None

                    # A misfiled promise's version belongs to another policy
                    # namespace. It must use the changed policy's old version.
                    promise_policy = (
                        old_policy
                        if cross_policy
                        else policy_versions.get(promise.policy_version, old_policy)
                    )
                    verdict_res = await judge(llm, customer, promise, promise_policy, new_policy)
                    risk = ranking.score(customer, promise, today=today, max_value=max_value)
                    draft_text = ""
                    if verdict_res.verdict == "affected":
                        # Neutral draft only; human explicitly applies learned suggestions if desired
                        draft_text = await drafts.draft(
                            llm, customer, promise, promise_policy, new_policy, hint=None
                        )
                    return promise, verdict_res, risk, draft_text
                except Exception:
                    logger.exception("Error analyzing promise %s for change %s", promise.id, change.id)
                    risk = ranking.score(customer, promise, today=today, max_value=max_value)
                    return (
                        promise,
                        VerdictResult(verdict="unsure", reason="Analysis error: upstream service failure."),
                        risk,
                        "",
                    )

        evaluated = await asyncio.gather(*(_eval_promise(p) for p in promises))

        analyzed_count = 0
        for item in evaluated:
            if item is None:
                continue
            analyzed_count += 1
            promise, verdict_res, risk, draft_text = item
            existing_case = db.scalar(
                select(Case).where(Case.change_id == change.id, Case.promise_id == promise.id)
            )
            if existing_case:
                if existing_case.status == "open":
                    existing_case.verdict = verdict_res.verdict
                    existing_case.reason = verdict_res.reason
                    existing_case.risk_score = risk
                    if draft_text:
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
            "candidates": analyzed_count,
            "message": f"Analyzed {analyzed_count} relevant recalled live promise candidates.",
        }
    except Exception:
        logger.exception("Impact analysis failed for change %s", change_id)
        db.rollback()
        change = db.get(Change, change_id)
        if change:
            change.status = "failed"
            change.error = "Impact analysis failed due to an upstream or internal error."
            db.commit()
        raise
