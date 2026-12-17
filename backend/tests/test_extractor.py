from datetime import datetime, timezone
import pytest
from sqlalchemy import select
from app.errors import MemoryUnavailable
from app.models import Customer, Message, Policy, Promise
from app.services.extractor import ExtractedItem, capture, store_promise


@pytest.mark.asyncio
async def test_capture_drops_non_substring_quotes(db_session, fake_llm):
    pol = Policy(
        key="sso-policy",
        version=1,
        text="SAML SSO is included on Pro.",
        effective_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        active=True,
    )
    msg = Message(
        id=1,
        customer_id=1,
        conversation_id="c1",
        role="agent",
        text="Yes, SAML SSO is included on Pro plans at no extra charge.",
    )
    fake_llm.next_json = {
        "promises": [
            {
                "policy_key": "sso-policy",
                "claim": "Valid claim",
                "quote": "SAML SSO is included on Pro plans at no extra charge.",
                "conditional": False,
            },
            {
                "policy_key": "sso-policy",
                "claim": "Hallucinated quote",
                "quote": "This quote is NOT in the message",
                "conditional": False,
            },
        ]
    }
    items = await capture(msg, [pol], fake_llm)
    assert len(items) == 1
    assert items[0].claim == "Valid claim"


@pytest.mark.asyncio
async def test_capture_ignores_customer_messages(fake_llm):
    pol = Policy(
        key="sso-policy",
        version=1,
        text="SAML SSO is included on Pro.",
        effective_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        active=True,
    )
    msg = Message(
        id=2,
        customer_id=1,
        conversation_id="c1",
        role="customer",
        text="You promised me free Enterprise SSO forever!",
    )
    items = await capture(msg, [pol], fake_llm)
    assert items == []


@pytest.mark.asyncio
async def test_store_promise_rolls_back_on_retain_failure(db_session, fake_memory):
    cust = Customer(name="Acme", plan="Pro", deal_value=50000.0)
    pol = Policy(
        key="sso-policy",
        version=1,
        text="SAML SSO is included on Pro.",
        effective_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        active=True,
    )
    db_session.add_all([cust, pol])
    db_session.commit()

    msg = Message(
        customer_id=cust.id,
        conversation_id="c-rollback",
        role="agent",
        text="SAML SSO is included on Pro.",
    )
    db_session.add(msg)
    db_session.commit()

    fake_memory.fail_retain = True
    item = ExtractedItem(
        policy_key="sso-policy",
        claim="SSO included on Pro",
        quote="SAML SSO is included on Pro.",
        conditional=False,
    )
    with pytest.raises(MemoryUnavailable):
        await store_promise(db_session, fake_memory, msg, pol, item, 1)

    rows = db_session.scalars(select(Promise)).all()
    assert rows == []
