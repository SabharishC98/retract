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


@pytest.mark.asyncio
async def test_store_promise_never_supersedes_within_same_message(db_session, fake_memory, fake_llm):
    cust = Customer(name="SameMsg", plan="Pro", deal_value=30000.0)
    pol = Policy(
        key="sso-policy",
        version=1,
        text="SSO on Pro.",
        effective_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        active=True,
    )
    db_session.add_all([cust, pol])
    db_session.commit()

    msg = Message(
        customer_id=cust.id,
        conversation_id="c-same",
        role="agent",
        text="SAML SSO is included on Pro, and Okta SCIM is also enabled on Pro.",
    )
    db_session.add(msg)
    db_session.commit()

    item1 = ExtractedItem(policy_key="sso-policy", claim="SAML SSO included", quote="SAML SSO is included on Pro", conditional=False)
    item2 = ExtractedItem(policy_key="sso-policy", claim="Okta SCIM enabled", quote="Okta SCIM is also enabled on Pro.", conditional=False)

    p1 = await store_promise(db_session, fake_memory, msg, pol, item1, 1, llm=fake_llm)
    p2 = await store_promise(db_session, fake_memory, msg, pol, item2, 2, llm=fake_llm)

    db_session.refresh(p1)
    db_session.refresh(p2)
    assert p1.status == "live"
    assert p2.status == "live"
    assert p1.superseded_by is None


@pytest.mark.asyncio
async def test_store_promise_supersedes_only_when_llm_confirms_and_records_superseded_by(db_session, fake_memory, fake_llm):
    cust = Customer(name="TwoMsgs", plan="Pro", deal_value=40000.0)
    pol = Policy(
        key="sso-policy",
        version=1,
        text="SSO on Pro.",
        effective_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        active=True,
    )
    db_session.add_all([cust, pol])
    db_session.commit()

    m1 = Message(customer_id=cust.id, conversation_id="c-1", role="agent", text="SSO is included on Pro.")
    m2 = Message(customer_id=cust.id, conversation_id="c-2", role="agent", text="SSO requires annual Pro.")
    m3 = Message(customer_id=cust.id, conversation_id="c-3", role="agent", text="SSO supports SAML 2.0.")
    db_session.add_all([m1, m2, m3])
    db_session.commit()

    p1 = await store_promise(
        db_session, fake_memory, m1, pol,
        ExtractedItem(policy_key="sso-policy", claim="SSO included on Pro", quote="SSO is included on Pro.", conditional=False),
        1, llm=fake_llm,
    )

    # When LLM says "unsure", keep both live
    fake_llm.next_json = {"replaces": "unsure", "reason": "Ambiguous"}
    p2 = await store_promise(
        db_session, fake_memory, m2, pol,
        ExtractedItem(policy_key="sso-policy", claim="SSO requires annual Pro", quote="SSO requires annual Pro.", conditional=True),
        1, llm=fake_llm,
    )
    db_session.refresh(p1)
    assert p1.status == "live"
    assert p1.superseded_by is None

    # When LLM says "yes", supersede that specific earlier claim and record superseded_by
    fake_llm.next_json = {"replaces": "yes", "reason": "New claim replaces old claim"}
    p3 = await store_promise(
        db_session, fake_memory, m3, pol,
        ExtractedItem(policy_key="sso-policy", claim="SSO supports SAML 2.0", quote="SSO supports SAML 2.0.", conditional=False),
        1, llm=fake_llm,
    )
    db_session.refresh(p1)
    assert p1.status == "superseded"
    assert p1.superseded_by == p3.id
