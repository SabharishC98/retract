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
        datetime(2026, 12, 31, tzinfo=timezone.utc),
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
