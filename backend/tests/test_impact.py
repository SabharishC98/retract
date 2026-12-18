from datetime import datetime, timezone
import pytest
from sqlalchemy import select
from app.models import Case, Customer, Policy, Promise
from app.services import impact, policy as policy_service


@pytest.mark.asyncio
async def test_analyze_idempotent_and_memory_off_non_destructive(db_session, fake_memory, fake_llm):
    cust = Customer(name="Beacon", plan="Pro", deal_value=60000.0)
    db_session.add(cust)
    db_session.commit()

    await policy_service.create_policy(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO is included on Pro and Enterprise plans.",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    promise = Promise(
        customer_id=cust.id,
        conversation_id="conv-1",
        policy_key="sso-policy",
        policy_version=1,
        claim="SAML SSO is included on Pro plans",
        quote="SAML SSO is included on Pro plans",
        conditional=False,
        status="live",
        document_id="promise:conv-1:10:1",
    )
    db_session.add(promise)
    db_session.commit()

    await fake_memory.retain(
        content="Customer Beacon was promised SAML SSO is included on Pro plans.",
        document_id=promise.document_id,
        tags=["kind:promise", f"customer:{cust.id}", "policy:sso-policy"],
    )

    change = await policy_service.publish_change(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO is now Enterprise only.",
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )

    res1 = await impact.analyze(db_session, fake_memory, fake_llm, change.id, use_memory=True)
    assert res1["status"] == "done"
    assert res1["candidates"] == 1

    # Repeated analyze is idempotent (still 1 case)
    res2 = await impact.analyze(db_session, fake_memory, fake_llm, change.id, use_memory=True)
    assert res2["status"] == "done"
    cases = db_session.scalars(select(Case).where(Case.change_id == change.id)).all()
    assert len(cases) == 1
    assert cases[0].verdict == "affected"

    # Memory OFF analyze returns 0 candidates and does NOT overwrite Memory ON cases
    off_res = await impact.analyze(db_session, fake_memory, fake_llm, change.id, use_memory=False)
    assert off_res["candidates"] == 0
    cases_after = db_session.scalars(select(Case).where(Case.change_id == change.id)).all()
    assert len(cases_after) == 1


@pytest.mark.asyncio
async def test_enterprise_customer_unaffected_by_pro_removal(db_session, fake_memory, fake_llm):
    ent = Customer(name="EntCorp", plan="Enterprise", deal_value=95000.0)
    db_session.add(ent)
    db_session.commit()

    await policy_service.create_policy(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO is included on Pro and Enterprise plans.",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    promise = Promise(
        customer_id=ent.id,
        conversation_id="conv-ent",
        policy_key="sso-policy",
        policy_version=1,
        claim="SAML SSO is included on your Enterprise plan",
        quote="SAML SSO is included on your Enterprise plan",
        conditional=False,
        status="live",
        document_id="promise:conv-ent:1:1",
    )
    db_session.add(promise)
    db_session.commit()
    await fake_memory.retain(
        content="Customer EntCorp (Enterprise) was promised SAML SSO.",
        document_id=promise.document_id,
        tags=["kind:promise", f"customer:{ent.id}", "policy:sso-policy"],
    )

    change = await policy_service.publish_change(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO is now Enterprise only; Pro plans no longer include SAML SSO.",
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    await impact.analyze(db_session, fake_memory, fake_llm, change.id, use_memory=True)
    case = db_session.scalar(select(Case).where(Case.change_id == change.id))
    assert case is not None
    assert case.verdict == "unaffected"
    assert any("Customer Plan: Enterprise" in p for p in fake_llm.last_user_prompts)
    assert any("Promise Date:" in p for p in fake_llm.last_user_prompts)


@pytest.mark.asyncio
async def test_impact_skips_corrected_and_superseded_and_isolates_errors(db_session, fake_memory, fake_llm):
    cust = Customer(name="IsolateCorp", plan="Pro", deal_value=50000.0)
    db_session.add(cust)
    db_session.commit()

    await policy_service.create_policy(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO on Pro and Enterprise.",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    p_live = Promise(
        customer_id=cust.id,
        conversation_id="c-live",
        policy_key="sso-policy",
        policy_version=1,
        claim="Live claim",
        quote="Live claim",
        status="live",
        document_id="promise:c-live:1:1",
    )
    p_corr = Promise(
        customer_id=cust.id,
        conversation_id="c-corr",
        policy_key="sso-policy",
        policy_version=1,
        claim="Corrected claim",
        quote="Corrected claim",
        status="corrected",
        document_id="promise:c-corr:2:1",
    )
    p_sup = Promise(
        customer_id=cust.id,
        conversation_id="c-sup",
        policy_key="sso-policy",
        policy_version=1,
        claim="Superseded claim",
        quote="Superseded claim",
        status="superseded",
        document_id="promise:c-sup:3:1",
    )
    db_session.add_all([p_live, p_corr, p_sup])
    db_session.commit()
    for p in (p_live, p_corr, p_sup):
        await fake_memory.retain(
            content=f"Pro SAML SSO {p.claim}",
            document_id=p.document_id,
            tags=["kind:promise", f"customer:{cust.id}", "policy:sso-policy"],
        )

    change = await policy_service.publish_change(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO Enterprise only.",
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )

    # Simulate LLM failure on judging -> isolated as 'unsure' instead of failing the run
    fake_llm.fail_json = True
    res = await impact.analyze(db_session, fake_memory, fake_llm, change.id, use_memory=True)
    assert res["status"] == "done"
    assert res["candidates"] == 1
    case = db_session.scalar(select(Case).where(Case.change_id == change.id))
    assert case.verdict == "unsure"
    assert "Analysis error" in case.reason


@pytest.mark.asyncio
async def test_impact_200_promises_recall(db_session, fake_memory, fake_llm):
    cust = Customer(name="ScaleCorp", plan="Pro", deal_value=50000.0)
    db_session.add(cust)
    db_session.commit()

    await policy_service.create_policy(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO is included on Pro and Enterprise.",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    for i in range(200):
        doc_id = f"promise:scale-{i}:1:1"
        db_session.add(
            Promise(
                customer_id=cust.id,
                conversation_id=f"scale-{i}",
                policy_key="sso-policy",
                policy_version=1,
                claim=f"SAML SSO included on Pro #{i}",
                quote=f"SAML SSO included on Pro #{i}",
                status="live",
                document_id=doc_id,
            )
        )
        await fake_memory.retain(
            content=f"Customer ScaleCorp Pro plan SAML SSO included #{i}",
            document_id=doc_id,
            tags=["kind:promise", f"customer:{cust.id}", "policy:sso-policy"],
        )
    db_session.commit()

    change = await policy_service.publish_change(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO Enterprise only.",
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    res = await impact.analyze(db_session, fake_memory, fake_llm, change.id, use_memory=True)
    assert res["candidates"] == 200


@pytest.mark.asyncio
async def test_find_candidates_second_pass_recalls_neighbouring_policy(db_session, fake_memory, fake_llm):
    cust = Customer(name="MisfiledCorp", plan="Pro", deal_value=50000.0)
    db_session.add(cust)
    db_session.commit()

    await policy_service.create_policy(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO is included on Pro and Enterprise.",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    # Promise filed under neighbouring policy 'sla-uptime' but actually promises SAML SSO
    misfiled = Promise(
        customer_id=cust.id,
        conversation_id="conv-misfiled",
        policy_key="sla-uptime",
        policy_version=1,
        claim="SAML SSO is included on Pro and Enterprise",
        quote="SAML SSO is included on Pro",
        status="live",
        document_id="promise:conv-misfiled:1:1",
    )
    db_session.add(misfiled)
    db_session.commit()
    await fake_memory.retain(
        content="Customer MisfiledCorp Pro SAML SSO is included on Pro and Enterprise",
        document_id=misfiled.document_id,
        tags=["kind:promise", f"customer:{cust.id}", "policy:sla-uptime"],
    )

    change = await policy_service.publish_change(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO is now Enterprise only.",
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    res = await impact.analyze(db_session, fake_memory, fake_llm, change.id, use_memory=True)
    assert res["candidates"] == 1


@pytest.mark.asyncio
async def test_reanalyze_preserves_reviewed_cases(db_session, fake_memory, fake_llm):
    from app.services import learning

    cust = Customer(name="ReviewedCorp", plan="Pro", deal_value=75000.0)
    db_session.add(cust)
    db_session.commit()

    await policy_service.create_policy(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO is included on Pro and Enterprise.",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    p = Promise(
        customer_id=cust.id,
        conversation_id="conv-rev",
        policy_key="sso-policy",
        policy_version=1,
        claim="SAML SSO is included on Pro",
        quote="SAML SSO is included on Pro",
        status="live",
        document_id="promise:conv-rev:1:1",
    )
    db_session.add(p)
    db_session.commit()
    await fake_memory.retain(
        content="Customer ReviewedCorp Pro SAML SSO is included on Pro",
        document_id=p.document_id,
        tags=["kind:promise", f"customer:{cust.id}", "policy:sso-policy"],
    )

    change = await policy_service.publish_change(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO is now Enterprise only.",
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    await impact.analyze(db_session, fake_memory, fake_llm, change.id, use_memory=True)
    case = db_session.scalar(select(Case).where(Case.change_id == change.id))
    assert case is not None
    original_draft = case.draft

    await learning.decide(db_session, fake_memory, case.id, "approve", "Confirmed", "Director")

    # Re-run analyze -> must not overwrite approved status, decision metadata, or draft
    await impact.analyze(db_session, fake_memory, fake_llm, change.id, use_memory=True)
    db_session.refresh(case)
    assert case.status == "approved"
    assert case.decided_by == "Director"
    assert case.decision_reason == "Confirmed"
    assert case.draft == original_draft


@pytest.mark.asyncio
async def test_analyze_missing_policies_marks_change_failed(db_session, fake_memory, fake_llm):
    from app.errors import NotFoundError
    from app.models import Change

    orphan = Change(policy_key="missing-policy", old_version=1, new_version=2, status="running")
    db_session.add(orphan)
    db_session.commit()

    with pytest.raises(NotFoundError):
        await impact.analyze(db_session, fake_memory, fake_llm, orphan.id, use_memory=True)

    db_session.refresh(orphan)
    assert orphan.status == "failed"
    assert orphan.error is not None


