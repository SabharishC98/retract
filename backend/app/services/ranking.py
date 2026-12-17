from datetime import date
from app.models import Customer, Promise


def _clamp(val: float, low: float, high: float) -> float:
    return max(low, min(high, val))


def score(
    customer: Customer | None,
    promise: Promise | None,
    today: date | None = None,
    max_value: float = 100000.0,
) -> float:
    """
    Compute 0-100 risk score:
      50 * clamp(value / max_value, 0, 1)
    + 35 * clamp(1 - days_to_renewal / 180, 0, 1)
    + 15 * (not conditional)
    Handles missing values gracefully.
    """
    ref_day = today or date.today()

    deal_val = float(customer.deal_value) if (customer and customer.deal_value is not None) else 0.0
    denom = max_value if max_value > 0 else 1.0
    value_term = 50.0 * _clamp(deal_val / denom, 0.0, 1.0)

    if customer and customer.renewal_date is not None:
        days_to_renewal = (customer.renewal_date - ref_day).days
        renewal_ratio = _clamp(1.0 - (days_to_renewal / 180.0), 0.0, 1.0)
        renewal_term = 35.0 * renewal_ratio
    else:
        renewal_term = 0.0

    is_unconditional = (not promise.conditional) if promise is not None else False
    cond_term = 15.0 if is_unconditional else 0.0

    return round(_clamp(value_term + renewal_term + cond_term, 0.0, 100.0), 2)
