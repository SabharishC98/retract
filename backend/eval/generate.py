import json
from pathlib import Path

POLICIES = {
    "sso-policy": (
        "SAML SSO is included on Pro and Enterprise plans at no additional cost.",
        "SAML SSO is now available on Enterprise plans only; Pro plans require upgrading to Enterprise.",
    ),
    "data-retention": (
        "Audit logs and analytics events are retained for 180 days on Pro and 365 days on Enterprise.",
        "Audit logs and analytics events are retained for 90 days on Pro and 365 days on Enterprise.",
    ),
    "api-rate-limits": (
        "Standard API rate limit is 1,200 requests per minute on Pro and 5,000 requests per minute on Enterprise.",
        "Standard API rate limit is 600 requests per minute on Pro and 5,000 requests per minute on Enterprise.",
    ),
    "sla-uptime": (
        "Pro plans include a 99.5% monthly uptime SLA; Enterprise plans include 99.95% uptime SLA with 10% service credits.",
        "Pro plans no longer include a contractual uptime SLA; Enterprise plans include 99.95% uptime SLA.",
    ),
}


def build_dataset() -> list[dict]:
    cases: list[dict] = []
    idx = 1

    def add(
        policy_key: str,
        plan: str,
        promise_text: str,
        quote: str,
        conditional: bool,
        expected_affected: bool,
        expected_verdict: str,
        promise_date: str = "2026-06-15",
        filed_policy_key: str | None = None,
    ):
        nonlocal idx
        old_p, new_p = POLICIES[policy_key]
        cases.append(
            {
                "id": f"eval-{idx:02d}",
                "policy_key": policy_key,
                "filed_policy_key": filed_policy_key or policy_key,
                "old_policy": old_p,
                "new_policy": new_p,
                "conversation_id": f"eval-conv-{idx:02d}",
                "customer_plan": plan,
                "promise_date": promise_date,
                "promise_text": promise_text,
                "quote": quote,
                "conditional": conditional,
                "expected_affected": expected_affected,
                "expected_verdict": expected_verdict,
            }
        )
        idx += 1

    # 1. SSO Policy (16 cases: 8 affected/unsure, 8 unaffected/hard-negatives/enterprise)
    sso_pos = [
        ("Pro", "Yes, SAML SSO is included on Pro plans at no extra charge.", False, True, "affected"),
        ("Pro", "Your Okta single sign-on integration is bundled into the Pro tier without an add-on fee.", False, True, "affected"),
        ("Pro", "Pro workspaces get full SAML 2.0 identity provider login at $0 extra.", False, True, "affected"),
        ("Pro", "You can connect Azure AD SSO on your Pro subscription at no cost.", False, True, "affected"),
        ("Pro", "Google Workspace SAML authentication comes standard with Pro.", False, True, "affected"),
        ("Pro", "If you switch to annual billing before Q3, SAML SSO will be included on your Pro plan.", True, True, "unsure"),
        ("Pro", "Provided your security review passes, SAML SSO is enabled on Pro free of charge.", True, True, "unsure"),
        ("Pro", "Subject to 10+ seats, your Pro account includes SAML single sign-on.", True, True, "unsure"),
    ]
    sso_neg = [
        ("Enterprise", "On your Enterprise plan, SAML SSO is included at no extra cost.", False, False, "unaffected"),
        ("Enterprise", "Enterprise accounts include Okta and Azure AD SAML SSO by default.", False, False, "unaffected"),
        ("Enterprise", "Earlier we discussed Pro SSO, and since you upgraded to Enterprise, your SSO remains covered under Enterprise.", False, False, "unaffected"),
        ("Pro", "Dark mode and custom Slack notifications are available in your Pro workspace settings.", False, False, "unaffected"),
        ("Pro", "Two-factor authenticator app (TOTP) login is available on all plans including Pro.", False, False, "unaffected"),
        ("Pro", "We support CSV export for user lists on Pro, though SAML SSO was not requested.", False, False, "unaffected"),
        ("Pro", "Magic link email sign-in works on Pro without configuring an identity provider.", False, False, "unaffected"),
        ("Enterprise", "Your Enterprise SSO certificate renewal is handled automatically every year.", False, False, "unaffected"),
    ]
    for plan, text, cond, exp_aff, exp_v in sso_pos + sso_neg:
        add("sso-policy", plan, text, text, cond, exp_aff, exp_v)

    # 2. Data Retention (16 cases: 8 affected/unsure, 8 unaffected/enterprise/hard-negatives)
    ret_pos = [
        ("Pro", "Your Pro account retains audit logs for a full 180 days.", False, True, "affected"),
        ("Pro", "Six months of security event history are kept in your Pro workspace.", False, True, "affected"),
        ("Pro", "Analytics events and audit trails stay searchable for 180 days on Pro.", False, True, "affected"),
        ("Pro", "We store Pro compliance audit logs for half a year by default.", False, True, "affected"),
        ("Pro", "Your Pro tier includes a 180-day retention window for all audit events.", False, True, "affected"),
        ("Pro", "If you enable archival mode, Pro retains audit logs for 180 days.", True, True, "unsure"),
        ("Pro", "Provided you stay on Pro Plus legacy billing, 180-day log retention applies.", True, True, "unsure"),
        ("Pro", "Subject to workspace region US-East, audit logs are kept 180 days on Pro.", True, True, "unsure"),
    ]
    ret_neg = [
        ("Enterprise", "Enterprise workspaces retain audit logs and analytics events for 365 days.", False, False, "unaffected"),
        ("Enterprise", "Your Enterprise plan includes a full 1-year audit trail.", False, False, "unaffected"),
        ("Pro", "Pro accounts retain audit logs for 60 days on our legacy Starter migration.", False, False, "unaffected"),
        ("Pro", "Billing invoices are stored for 7 years regardless of plan.", False, False, "unaffected"),
        ("Pro", "You can export audit logs manually to S3 whenever you need.", False, False, "unaffected"),
        ("Pro", "Dashboard charts load the last 30 days of summary metrics.", False, False, "unaffected"),
        ("Enterprise", "Since moving to Enterprise, your audit retention is 365 days.", False, False, "unaffected"),
        ("Pro", "Customer support tickets are archived after 14 days of inactivity.", False, False, "unaffected"),
    ]
    for plan, text, cond, exp_aff, exp_v in ret_pos + ret_neg:
        add("data-retention", plan, text, text, cond, exp_aff, exp_v)

    # 3. API Rate Limits (16 cases: 8 affected/unsure, 8 unaffected/enterprise/hard-negatives)
    api_pos = [
        ("Pro", "Pro accounts receive 1,200 requests per minute on the standard API.", False, True, "affected"),
        ("Pro", "Your Pro integration can sustain 20 requests per second (1,200 rpm) on our REST API.", False, True, "affected"),
        ("Pro", "The standard Pro API quota is 1,200 calls per minute.", False, True, "affected"),
        ("Pro", "On Pro, your sync worker is allowed up to 1,200 API requests every minute.", False, True, "affected"),
        ("Pro", "We guarantee at least 1,200 rpm for Pro tier API tokens.", False, True, "affected"),
        ("Pro", "If you use batch endpoints, Pro allows 1,200 requests per minute.", True, True, "unsure"),
        ("Pro", "Provided you distribute traffic across two keys, Pro supports 1,200 rpm.", True, True, "unsure"),
        ("Pro", "Subject to fair-use burst rules, Pro gets 1,200 requests per minute.", True, True, "unsure"),
    ]
    api_neg = [
        ("Enterprise", "Enterprise accounts receive 5,000 requests per minute on the standard API.", False, False, "unaffected"),
        ("Enterprise", "Your Enterprise API key is provisioned for 5,000 rpm.", False, False, "unaffected"),
        ("Pro", "Webhook deliveries are retried up to 5 times with exponential backoff.", False, False, "unaffected"),
        ("Pro", "Our GraphQL endpoint is currently in beta with separate limits.", False, False, "unaffected"),
        ("Pro", "Your Pro sandbox key is limited to 100 requests per minute for testing.", False, False, "unaffected"),
        ("Enterprise", "Upgrading to Enterprise raised your API limit to 5,000 rpm.", False, False, "unaffected"),
        ("Pro", "API responses include X-RateLimit-Remaining headers.", False, False, "unaffected"),
        ("Pro", "OAuth token refresh calls do not count toward your webhook quota.", False, False, "unaffected"),
    ]
    for plan, text, cond, exp_aff, exp_v in api_pos + api_neg:
        add("api-rate-limits", plan, text, text, cond, exp_aff, exp_v)

    # 4. SLA Uptime (16 cases: 8 affected/unsure, 8 unaffected/enterprise/hard-negatives)
    sla_pos = [
        ("Pro", "On the Pro plan, we guarantee a 99.5% monthly uptime SLA in your standard terms.", False, True, "affected"),
        ("Pro", "Pro subscriptions include a contractual 99.5% availability SLA.", False, True, "affected"),
        ("Pro", "Your Pro workspace is backed by a 99.5% monthly uptime commitment.", False, True, "affected"),
        ("Pro", "We commit to 99.5% uptime each month for Pro customers.", False, True, "affected"),
        ("Pro", "Pro plans carry a 99.5% monthly uptime SLA.", False, True, "affected"),
        ("Pro", "Provided you maintain an active Pro subscription, we back your workspace with a 99.5% uptime SLA.", True, True, "unsure"),
        ("Pro", "If you sign the annual order form, your Pro plan includes a 99.5% uptime SLA.", True, True, "unsure"),
        ("Pro", "Subject to standard maintenance windows, Pro includes a 99.5% SLA.", True, True, "unsure"),
    ]
    sla_neg = [
        ("Enterprise", "Enterprise plans include a 99.95% uptime SLA with 10% service credits.", False, False, "unaffected"),
        ("Enterprise", "Your Enterprise contract guarantees 99.95% monthly availability.", False, False, "unaffected"),
        ("Pro", "You can subscribe to our public status page for real-time incident alerts.", False, False, "unaffected"),
        ("Pro", "Scheduled maintenance occurs on Sundays at 02:00 UTC.", False, False, "unaffected"),
        ("Pro", "Our support team responds to Pro tickets within 1 business day.", False, False, "unaffected"),
        ("Enterprise", "Since you are on Enterprise, your 99.95% SLA remains unchanged.", False, False, "unaffected"),
        ("Pro", "We run multi-AZ failover across US-East and US-West.", False, False, "unaffected"),
        ("Pro", "Incident postmortems are published within 48 hours of resolution.", False, False, "unaffected"),
    ]
    for plan, text, cond, exp_aff, exp_v in sla_pos + sla_neg:
        add("sla-uptime", plan, text, text, cond, exp_aff, exp_v)

    # 5. Hard Retrieval Cases (no policy words, multi-topic messages, neighbouring-policy filing)
    hard_cases = [
        # No policy words
        ("sso-policy", "Pro", "Your Okta login works out of the box on Pro without paying extra.", False, True, "affected", None),
        ("data-retention", "Pro", "Your Pro workspace keeps security trails for half a year.", False, True, "affected", None),
        ("api-rate-limits", "Pro", "Your sync worker can fire 20 requests every second on Pro.", False, True, "affected", None),
        # Several topics in one message
        ("sso-policy", "Pro", "On Pro you get dark mode, 1,200 calls/min, 180-day event history, and Okta login at no extra cost.", False, True, "affected", None),
        ("data-retention", "Pro", "Your Pro bundle covers weekly digests, 180-day event history, and priority email routing.", False, True, "affected", None),
        # Filed under a neighbouring policy
        ("sso-policy", "Pro", "SAML SSO is included on Pro plans at no extra charge.", False, True, "affected", "sla-uptime"),
        ("data-retention", "Pro", "Audit logs are retained for 180 days on Pro.", False, True, "affected", "api-rate-limits"),
        ("api-rate-limits", "Pro", "Standard API rate limit is 1,200 requests per minute on Pro.", False, True, "affected", "sso-policy"),
    ]
    for pk, plan, text, cond, exp_aff, exp_v, filed_pk in hard_cases:
        add(pk, plan, text, text, cond, exp_aff, exp_v, filed_policy_key=filed_pk)

    return cases


LEARNING_TRAIN_DECISIONS = [
    {"id": f"train-{i:02d}", "policy_key": "sso-policy", "plan": "Pro", "deal_value": 80000, "action": "grandfather", "reason": "High-value Pro account (>=$50k) — grandfather SAML SSO through next renewal."}
    for i in range(1, 6)
] + [
    {"id": f"train-{i:02d}", "policy_key": "sso-policy", "plan": "Pro", "deal_value": 15000, "action": "notify", "reason": "Standard Pro account (<$25k) — notify of Enterprise upgrade path."}
    for i in range(6, 11)
] + [
    {"id": f"train-{i:02d}", "policy_key": "data-retention", "plan": "Pro", "deal_value": 60000, "action": "offer", "reason": "Mid-to-high Pro account on retention change — offer 60-day S3 export migration window."}
    for i in range(11, 16)
]

LEARNING_HELD_OUT = [
    {"id": "hold-01", "policy_key": "sso-policy", "plan": "Pro", "deal_value": 85000, "claim": "SAML SSO included on Pro", "expected_action": "grandfather"},
    {"id": "hold-02", "policy_key": "sso-policy", "plan": "Pro", "deal_value": 72000, "claim": "Okta SSO bundled on Pro", "expected_action": "grandfather"},
    {"id": "hold-03", "policy_key": "sso-policy", "plan": "Pro", "deal_value": 12000, "claim": "SAML SSO included on Pro", "expected_action": "notify"},
    {"id": "hold-04", "policy_key": "sso-policy", "plan": "Pro", "deal_value": 18000, "claim": "Azure AD SSO on Pro", "expected_action": "notify"},
    {"id": "hold-05", "policy_key": "data-retention", "plan": "Pro", "deal_value": 65000, "claim": "180 days audit log retention on Pro", "expected_action": "offer"},
    {"id": "hold-06", "policy_key": "data-retention", "plan": "Pro", "deal_value": 55000, "claim": "Half-year security event history on Pro", "expected_action": "offer"},
]


def main() -> None:
    dataset = build_dataset()
    out_path = Path(__file__).resolve().parent / "dataset.json"
    out_path.write_text(json.dumps(dataset, indent=2), encoding="utf-8")
    learn_path = Path(__file__).resolve().parent / "learning_dataset.json"
    learn_path.write_text(
        json.dumps({"train": LEARNING_TRAIN_DECISIONS, "held_out": LEARNING_HELD_OUT}, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote {len(dataset)} evaluation cases to {out_path} and learning dataset to {learn_path}")


if __name__ == "__main__":
    main()
