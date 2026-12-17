from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.models import Case, Customer, Promise
from app.services import impact, policy as policy_service


class SubjectAwareLLM:
    def __init__(self, *, relevant: bool = False):
        self.relevant = relevant
        self.calls: list[tuple[str, str, str]] = []

    async def complete_json(self, system, user, model_cls):
        self.calls.append((system, user, model_cls.__name__))
        if model_cls.__name__ == "PolicySubjectMatch":
            return model_cls.model_validate(
                {"relevant": self.relevant, "reason": "Test subject comparison"}
            )
        if model_cls.__name__ == "VerdictResult":
            return model_cls.model_validate({"verdict": "affected", "reason": "Test verdict"})
        raise AssertionError(f"Unexpected structured model: {model_cls.__name__}")

    async def complete_text(self, system, user):
        return "Test draft"


async def _create_sso_change(db_session, fake_memory):
    await policy_service.create_policy(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO is included on Pro and Enterprise plans.",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    return await policy_service.publish_change(
        db_session,
        fake_memory,
        "sso-policy",
        "SAML SSO is now Enterprise only; Pro plans no longer include SAML SSO.",
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )


@pytest.mark.asyncio
async def test_sso_change_does_not_create_case_for_recalled_refund_promise(db_session, fake_memory):
    customer = Customer(name="RefundCo", plan="Pro", deal_value=25000.0)
    db_session.add(customer)
    db_session.commit()
    change = await _create_sso_change(db_session, fake_memory)

    refund = Promise(
        customer_id=customer.id,
        conversation_id="refund-conversation",
        policy_key="refund-policy",
        policy_version=1,
        claim="Pro plans receive refunds within 30 days.",
        quote="Your Pro plan is eligible for a refund within 30 days.",
        conditional=False,
        status="live",
        document_id="promise:refund-conversation:1:1",
    )
    db_session.add(refund)
    db_session.commit()
    await fake_memory.retain(
        content=(
            "RefundCo Pro promise: Pro plans receive refunds within 30 days. "
            "SAML is not part of this refund promise."
        ),
        document_id=refund.document_id,
        tags=["kind:promise", f"customer:{customer.id}", "policy:refund-policy"],
    )
    llm = SubjectAwareLLM(relevant=False)

    result = await impact.analyze(db_session, fake_memory, llm, change.id)

    assert result["status"] == "done"
    assert result["candidates"] == 0
    assert db_session.scalars(select(Case).where(Case.change_id == change.id)).all() == []
    assert [call[2] for call in llm.calls].count("PolicySubjectMatch") == 1
    assert [call[2] for call in llm.calls].count("VerdictResult") == 0


@pytest.mark.asyncio
async def test_misfiled_relevant_promise_uses_changed_policy_old_version(
    db_session, fake_memory
):
    customer = Customer(name="MisfiledSsoCo", plan="Pro", deal_value=50000.0)
    db_session.add(customer)
    db_session.commit()
    change = await _create_sso_change(db_session, fake_memory)

    # A misfiled promise's own version belongs to its original policy namespace;
    # it must not select a same-numbered version of the changed SSO policy.
    misfiled = Promise(
        customer_id=customer.id,
        conversation_id="misfiled-sso-conversation",
        policy_key="refund-policy",
        policy_version=2,
        claim="SAML SSO is included on Pro plans.",
        quote="Your Pro plan includes SAML SSO.",
        conditional=False,
        status="live",
        document_id="promise:misfiled-sso-conversation:1:1",
    )
    db_session.add(misfiled)
    db_session.commit()
    await fake_memory.retain(
        content="MisfiledSsoCo Pro plan SAML SSO is included.",
        document_id=misfiled.document_id,
        tags=["kind:promise", f"customer:{customer.id}", "policy:refund-policy"],
    )
    llm = SubjectAwareLLM(relevant=True)

    await impact.analyze(db_session, fake_memory, llm, change.id)

    verdict_prompts = [user for _, user, model in llm.calls if model == "VerdictResult"]
    assert len(verdict_prompts) == 1
    assert "Policy Version at Promise Time (v1): SAML SSO is included on Pro and Enterprise plans." in verdict_prompts[0]
