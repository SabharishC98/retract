from datetime import date, timedelta
from app.models import Customer, Promise
from app.services.ranking import score


def test_ranking_score_bounds_and_components():
    today = date(2026, 12, 17)
    high = Customer(name="High", plan="Pro", deal_value=100000.0, renewal_date=today)
    p_uncond = Promise(
        customer_id=1,
        conversation_id="c1",
        policy_key="sso-policy",
        policy_version=1,
        claim="claim",
        quote="quote",
        conditional=False,
        document_id="promise:c1:1:1",
    )
    assert score(high, p_uncond, today=today, max_value=100000.0) == 100.0

    p_cond = Promise(
        customer_id=1,
        conversation_id="c2",
        policy_key="sso-policy",
        policy_version=1,
        claim="claim",
        quote="quote",
        conditional=True,
        document_id="promise:c2:1:1",
    )
    # 50 + 35 + 0 = 85
    assert score(high, p_cond, today=today, max_value=100000.0) == 85.0

    far = Customer(
        name="Low",
        plan="Pro",
        deal_value=0.0,
        renewal_date=today + timedelta(days=365),
    )
    assert score(far, p_cond, today=today, max_value=100000.0) == 0.0


def test_ranking_handles_missing_values():
    c = Customer(name="Missing", plan="Pro", deal_value=25000.0, renewal_date=None)
    s = score(c, None, today=date(2026, 12, 17), max_value=100000.0)
    assert s == 12.5
