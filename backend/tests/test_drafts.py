from datetime import datetime, timezone
import pytest
from app.errors import ConflictError
from app.models import Case, Change, Customer, Policy, Promise
from app.services import drafts


def _make_case(db_session, status: str = "open") -> Case:
    cust = Customer(name="DraftCust", plan="Pro", deal_value=40000.0)
    db_session.add(cust)
    db_session.flush()
    p = Promise(
        customer_id=cust.id,
        conversation_id="c-draft",
        policy_key="sso-policy",
        policy_version=1,
        claim="SSO included",
        quote="SSO included",
        conditional=False,
        document_id=f"promise:c-draft:{cust.id}:1",
    )
    ch = Change(policy_key="sso-policy", old_version=1, new_version=2, status="done")
    db_session.add_all([p, ch])
    db_session.flush()
    c = Case(
        change_id=ch.id,
        promise_id=p.id,
        verdict="affected",
        reason="Conflicts",
        risk_score=70.0,
        draft="Initial draft",
        status=status,
    )
    db_session.add(c)
    db_session.commit()
    return c


@pytest.mark.asyncio
async def test_send_requires_approved_status_and_marks_corrected(db_session, fake_memory):
    c = _make_case(db_session, status="open")
    with pytest.raises(ConflictError):
        await drafts.send(db_session, fake_memory, c.id)

    c.status = "approved"
    db_session.commit()
    sent = await drafts.send(db_session, fake_memory, c.id)
    assert sent.status == "sent"
    promise = db_session.get(Promise, c.promise_id)
    assert promise.status == "corrected"
    corr_doc = fake_memory._docs.get(f"correction:{c.id}")
    assert corr_doc is not None
    assert "kind:correction" in corr_doc.tags
    assert "kind:decision" not in corr_doc.tags


def test_update_draft_blocked_when_sent_or_rejected(db_session):
    c = _make_case(db_session, status="sent")
    with pytest.raises(ConflictError):
        drafts.update_draft(db_session, c.id, "New text")

    c.status = "rejected"
    db_session.commit()
    with pytest.raises(ConflictError):
        drafts.update_draft(db_session, c.id, "New text")


@pytest.mark.asyncio
async def test_draft_generation(db_session, fake_llm):
    cust = Customer(name="Cedar", plan="Pro", deal_value=50000.0)
    p = Promise(
        customer_id=1,
        conversation_id="c1",
        policy_key="sso-policy",
        policy_version=1,
        claim="SSO included on Pro",
        quote="SSO included on Pro",
        conditional=False,
        document_id="promise:c1:1:1",
    )
    old_p = Policy(
        key="sso-policy",
        version=1,
        text="SSO on Pro",
        effective_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        active=False,
    )
    new_p = Policy(
        key="sso-policy",
        version=2,
        text="SSO on Enterprise only",
        effective_at=datetime(2026, 12, 31, tzinfo=timezone.utc),
        active=True,
    )
    text = await drafts.draft(fake_llm, cust, p, old_p, new_p)
    assert "SSO" in text


@pytest.mark.asyncio
async def test_editing_or_applying_suggestion_invalidates_approval(db_session, fake_memory, fake_llm):
    from app.services import learning

    cust = Customer(name="ApproveCorp", plan="Pro", deal_value=60000.0)
    db_session.add(cust)
    db_session.commit()

    old_p = Policy(
        key="sso-policy",
        version=1,
        text="SSO on Pro",
        effective_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        active=False,
    )
    new_p = Policy(
        key="sso-policy",
        version=2,
        text="SSO on Enterprise only",
        effective_at=datetime(2026, 12, 31, tzinfo=timezone.utc),
        active=True,
    )
    p = Promise(
        customer_id=cust.id,
        conversation_id="c-app",
        policy_key="sso-policy",
        policy_version=1,
        claim="SSO included on Pro",
        quote="SSO included on Pro",
        conditional=False,
        status="live",
        document_id="promise:c-app:1:1",
    )
    ch = Change(policy_key="sso-policy", old_version=1, new_version=2, status="done")
    db_session.add_all([old_p, new_p, p, ch])
    db_session.commit()

    c = Case(
        change_id=ch.id,
        promise_id=p.id,
        verdict="affected",
        reason="Conflict",
        risk_score=70.0,
        draft="Initial draft",
        status="open",
    )
    db_session.add(c)
    db_session.commit()

    await fake_memory.retain(
        content="Past decision: grandfather Pro SSO.",
        document_id="decision:0",
        tags=["kind:decision", "policy:sso-policy"],
    )

    await learning.decide(db_session, fake_memory, c.id, "approve", "Looks good", "Lead")
    assert c.status == "approved"

    # Editing an approved draft invalidates approval
    updated = drafts.update_draft(db_session, c.id, "Edited draft text")
    assert updated.status == "open"
    assert updated.decided_by is None
    assert updated.decision_reason is None

    # Re-approve then apply suggestion -> also invalidates approval
    await learning.decide(db_session, fake_memory, c.id, "approve", "Approved again", "Lead")
    assert c.status == "approved"
    applied = await drafts.apply_suggestion(db_session, fake_memory, fake_llm, c.id)
    assert applied.status == "open"
    assert applied.decided_by is None
    assert applied.decision_reason is None


@pytest.mark.asyncio
async def test_rejects_approving_or_sending_empty_unaffected_or_stale(db_session, fake_memory):
    from app.services import learning

    cust = Customer(name="GuardCorp", plan="Enterprise", deal_value=40000.0)
    db_session.add(cust)
    db_session.commit()

    p = Promise(
        customer_id=cust.id,
        conversation_id="c-g",
        policy_key="sso-policy",
        policy_version=1,
        claim="SSO included",
        quote="SSO included",
        conditional=False,
        status="live",
        document_id="promise:c-g:1:1",
    )
    ch = Change(policy_key="sso-policy", old_version=1, new_version=2, status="done")
    db_session.add_all([p, ch])
    db_session.commit()

    empty_case = Case(
        change_id=ch.id,
        promise_id=p.id,
        verdict="affected",
        reason="Conflict",
        risk_score=50.0,
        draft="   ",
        status="open",
    )
    db_session.add(empty_case)
    db_session.commit()

    with pytest.raises(ConflictError):
        await learning.decide(db_session, fake_memory, empty_case.id, "approve", "Approve empty", "Lead")

    empty_case.verdict = "unaffected"
    empty_case.draft = "Non-empty"
    db_session.commit()
    with pytest.raises(ConflictError):
        await learning.decide(db_session, fake_memory, empty_case.id, "approve", "Approve unaffected", "Lead")

    # Even if somehow marked approved with a superseded promise, send must reject
    empty_case.verdict = "affected"
    empty_case.status = "approved"
    p.status = "superseded"
    db_session.commit()
    with pytest.raises(ConflictError):
        await drafts.send(db_session, fake_memory, empty_case.id)


@pytest.mark.asyncio
async def test_apply_suggestion_cross_policy_uses_change_old_version(db_session, fake_memory, fake_llm):
    cust = Customer(name="CrossCust", plan="Pro", deal_value=50000.0)
    db_session.add(cust)
    db_session.commit()

    old_p = Policy(
        key="sso-policy",
        version=1,
        text="ORIGINAL_V1_SSO_TEXT",
        effective_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        active=False,
    )
    new_p = Policy(
        key="sso-policy",
        version=2,
        text="UPDATED_V2_SSO_TEXT",
        effective_at=datetime(2026, 12, 31, tzinfo=timezone.utc),
        active=True,
    )
    # Misfiled promise: policy_key is refund-policy, policy_version=2 collides with sso-policy new_version
    misfiled = Promise(
        customer_id=cust.id,
        conversation_id="c-cross",
        policy_key="refund-policy",
        policy_version=2,
        claim="SAML SSO included on Pro",
        quote="SAML SSO included on Pro",
        conditional=False,
        status="live",
        document_id="promise:c-cross:1:1",
    )
    ch = Change(policy_key="sso-policy", old_version=1, new_version=2, status="done")
    db_session.add_all([old_p, new_p, misfiled, ch])
    db_session.commit()

    c = Case(
        change_id=ch.id,
        promise_id=misfiled.id,
        verdict="affected",
        reason="Conflict",
        risk_score=70.0,
        draft="Initial draft",
        status="open",
    )
    db_session.add(c)
    db_session.commit()

    await fake_memory.retain(
        content="Past decision: grandfather Pro SSO.",
        document_id="decision:0",
        tags=["kind:decision", "policy:sso-policy"],
    )

    fake_llm.last_user_prompts.clear()
    await drafts.apply_suggestion(db_session, fake_memory, fake_llm, c.id)

    draft_prompts = [p for p in fake_llm.last_user_prompts if "What was previously told" in p]
    assert len(draft_prompts) == 1
    assert "Old Policy (sso-policy v1): ORIGINAL_V1_SSO_TEXT" in draft_prompts[0]
    assert "New Policy (sso-policy v2" in draft_prompts[0]

