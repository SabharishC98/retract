import pytest
from app.errors import ConflictError
from app.models import Case, Change, Customer, Promise
from app.services import learning


@pytest.mark.asyncio
async def test_decide_retains_and_suggest_reflects(db_session, fake_memory, fake_llm):
    cust = Customer(name="Delta", plan="Pro", deal_value=75000.0)
    db_session.add(cust)
    db_session.flush()

    p1 = Promise(
        customer_id=cust.id,
        conversation_id="c-l1",
        policy_key="sso-policy",
        policy_version=1,
        claim="SSO included on Pro",
        quote="SSO included on Pro",
        conditional=False,
        document_id="promise:c-l1:1:1",
    )
    p2 = Promise(
        customer_id=cust.id,
        conversation_id="c-l2",
        policy_key="data-retention",
        policy_version=1,
        claim="180 days audit logs on Pro",
        quote="180 days audit logs on Pro",
        conditional=False,
        document_id="promise:c-l2:2:1",
    )
    ch1 = Change(policy_key="sso-policy", old_version=1, new_version=2, status="done")
    ch2 = Change(policy_key="data-retention", old_version=1, new_version=2, status="done")
    db_session.add_all([p1, p2, ch1, ch2])
    db_session.flush()

    case1 = Case(
        change_id=ch1.id,
        promise_id=p1.id,
        verdict="affected",
        reason="Conflicts",
        risk_score=80.0,
        draft="Draft 1",
        status="open",
    )
    case2 = Case(
        change_id=ch2.id,
        promise_id=p2.id,
        verdict="affected",
        reason="Conflicts",
        risk_score=75.0,
        draft="Draft 2",
        status="open",
    )
    db_session.add_all([case1, case2])
    db_session.commit()

    # Before any decisions, suggest returns None
    assert await learning.suggest(fake_memory, fake_llm, case2, cust, p2) is None

    # Decide case1 -> retained in Hindsight
    decided = await learning.decide(
        db_session,
        fake_memory,
        case1.id,
        action="approve",
        reason="Grandfather high-value Pro account through renewal.",
        actor="VP Support",
    )
    assert decided.status == "approved"

    # Double decide raises 409 ConflictError
    with pytest.raises(ConflictError):
        await learning.decide(
            db_session,
            fake_memory,
            case1.id,
            action="reject",
            reason="Too late",
            actor="VP Support",
        )

    # Now suggest for case2 returns suggestion with precedent sources
    sugg = await learning.suggest(fake_memory, fake_llm, case2, cust, p2)
    assert sugg is not None
    assert sugg.action == "grandfather"
    assert len(sugg.sources) >= 1
    assert sugg.sources[0].document_id == f"decision:{case1.id}"


@pytest.mark.asyncio
async def test_high_and_low_value_customers_get_distinct_suggestions_and_invalidation(db_session, fake_memory):
    class ValueAwareLLM:
        _model = "fake-value-aware"

        def __init__(self) -> None:
            self.calls = 0

        async def complete_json(self, system: str, user: str, model_cls):
            self.calls += 1
            if "150,000" in user:
                return model_cls.model_validate(
                    {"action": "grandfather", "rationale": "High ARR customer warrants grandfathering."}
                )
            return model_cls.model_validate(
                {"action": "notify", "rationale": "Low ARR customer receives standard notice."}
            )

    high_cust = Customer(name="HighARR", plan="Pro", deal_value=150000.0)
    low_cust = Customer(name="LowARR", plan="Pro", deal_value=5000.0)
    db_session.add_all([high_cust, low_cust])
    db_session.commit()

    p_high = Promise(
        customer_id=high_cust.id,
        conversation_id="conv-h",
        policy_key="sso-policy",
        policy_version=1,
        claim="SAML SSO included on Pro",
        quote="SAML SSO included on Pro",
        conditional=False,
        document_id="promise:conv-h:1:1",
    )
    p_low = Promise(
        customer_id=low_cust.id,
        conversation_id="conv-l",
        policy_key="sso-policy",
        policy_version=1,
        claim="SAML SSO included on Pro",
        quote="SAML SSO included on Pro",
        conditional=False,
        document_id="promise:conv-l:2:1",
    )
    db_session.add_all([p_high, p_low])
    ch = Change(policy_key="sso-policy", old_version=1, new_version=2, status="done")
    db_session.add(ch)
    db_session.commit()

    c_high = Case(change_id=ch.id, promise_id=p_high.id, verdict="affected", reason="Conflict", risk_score=90.0, draft="Draft", status="open")
    c_low = Case(change_id=ch.id, promise_id=p_low.id, verdict="affected", reason="Conflict", risk_score=30.0, draft="Draft", status="open")
    db_session.add_all([c_high, c_low])
    db_session.commit()

    await fake_memory.retain(
        content="Decision: grandfather high-ARR Pro SSO promises; notify low-ARR accounts.",
        document_id="decision:999",
        tags=["kind:decision", "policy:sso-policy"],
    )

    llm = ValueAwareLLM()
    learning.invalidate_cache()
    s_high = await learning.suggest(fake_memory, llm, c_high, high_cust, p_high)
    s_low = await learning.suggest(fake_memory, llm, c_low, low_cust, p_low)

    assert s_high is not None and s_high.action == "grandfather"
    assert s_low is not None and s_low.action == "notify"
    assert llm.calls == 2

    # Same inputs hit cache; invalidation forces recompute
    await learning.suggest(fake_memory, llm, c_high, high_cust, p_high)
    assert llm.calls == 2
    learning.invalidate_cache()
    await learning.suggest(fake_memory, llm, c_high, high_cust, p_high)
    assert llm.calls == 3
