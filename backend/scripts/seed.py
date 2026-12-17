import asyncio
from datetime import date, datetime, timedelta, timezone
import random
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db import SessionLocal, init_db
from app.memory.base import MemoryStore
from app.memory.hindsight import get_memory_store
from app.models import Customer, Message, Policy, Promise

FIXED_SEED = 42

POLICY_DEFS = [
    (
        "sso-policy",
        "SAML SSO is included on Pro and Enterprise plans at no additional cost.",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    ),
    (
        "sla-uptime",
        "Pro plans include a 99.5% monthly uptime SLA; Enterprise plans include 99.95% uptime SLA with 10% service credits.",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    ),
    (
        "data-retention",
        "Audit logs and analytics events are retained for 180 days on Pro and 365 days on Enterprise.",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    ),
    (
        "api-rate-limits",
        "Standard API rate limit is 1,200 requests per minute on Pro and 5,000 requests per minute on Enterprise.",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    ),
]

CUSTOMER_NAMES = [
    "Acme Corp", "Beacon Health", "Cedar Logistics", "Delta FinTech", "Echo Robotics",
    "Forge Security", "Granite Cloud", "Harbor Retail", "Iris Biotech", "Jade Media",
    "Kestrel AI", "Lumen Energy", "Mosaic Data", "Northstar Legal", "Onyx Payments",
    "Pulse Analytics", "Quartz Telecom", "Redwood Supply", "Summit Bio", "Vertex Labs",
]

CONVERSATION_TEMPLATES = [
    (
        "sso-policy",
        "Hi, we're evaluating your Pro plan. Does it include SAML SSO for our Okta team?",
        "Yes! SAML SSO is included on Pro plans at no extra charge, so your Okta team can connect right away.",
        "SAML SSO is included on Pro plans at no extra charge",
        "SAML SSO is included on the Pro plan at no extra cost.",
        False,
    ),
    (
        "sso-policy",
        "We are upgrading to Pro next week — will we have to pay extra for single sign-on?",
        "If you stay on an annual Pro subscription, SAML SSO is included with your plan without any add-on fee.",
        "SAML SSO is included with your plan without any add-on fee.",
        "SAML SSO is included on Pro conditional on annual subscription.",
        True,
    ),
    (
        "sla-uptime",
        "What uptime guarantee do we get on Pro?",
        "On the Pro plan, we guarantee a 99.5% monthly uptime SLA in your standard terms.",
        "we guarantee a 99.5% monthly uptime SLA",
        "Pro plan includes a 99.5% monthly uptime SLA.",
        False,
    ),
    (
        "data-retention",
        "How long do you keep our audit logs on Pro?",
        "Your Pro workspace retains audit logs and analytics events for 180 days by default.",
        "retains audit logs and analytics events for 180 days by default.",
        "Pro plan retains audit logs for 180 days.",
        False,
    ),
    (
        "api-rate-limits",
        "Our sync job needs high throughput. What is the API rate limit on Pro?",
        "Pro accounts receive 1,200 requests per minute on the standard API.",
        "Pro accounts receive 1,200 requests per minute",
        "Pro plan includes 1,200 API requests per minute.",
        False,
    ),
    (
        "sso-policy",
        "Just checking if you support dark mode in the dashboard?",
        "Dark mode is available in your user profile settings on all plans!",
        "",
        "",
        False,
    ),
]


async def seed_all(db: Session, memory: MemoryStore) -> dict:
    """Idempotently seed 20 customers, 4 policies, and 50 conversations using a fixed random seed."""
    rng = random.Random(FIXED_SEED)
    base_day = date(2026, 12, 17)

    # 1. Policies (4)
    policies_by_key: dict[str, Policy] = {}
    created_policies = 0
    retain_jobs: list[tuple[str, str, list[str], str, datetime]] = []
    for key, text, eff in POLICY_DEFS:
        existing = db.scalar(select(Policy).where(Policy.key == key, Policy.version == 1))
        if not existing:
            existing = Policy(key=key, version=1, text=text, effective_at=eff, active=True)
            db.add(existing)
            db.flush()
            created_policies += 1
        policies_by_key[key] = existing
        retain_jobs.append(
            (
                f"Policy {key} v1 (effective {eff.date().isoformat()}): {text}",
                f"policy:{key}:v1",
                ["kind:policy", f"policy:{key}"],
                f"Policy {key} version 1",
                eff,
            )
        )

    # 2. Customers (20)
    customers: list[Customer] = []
    created_customers = 0
    for idx, name in enumerate(CUSTOMER_NAMES):
        existing = db.scalar(select(Customer).where(Customer.name == name))
        if not existing:
            plan = "Enterprise" if idx % 4 == 0 else "Pro"
            deal_value = float(rng.choice([12000, 18000, 24000, 36000, 48000, 64000, 85000, 96000]))
            renewal_date = base_day + timedelta(days=rng.randint(14, 220))
            existing = Customer(
                name=name,
                plan=plan,
                deal_value=deal_value,
                renewal_date=renewal_date,
            )
            db.add(existing)
            db.flush()
            created_customers += 1
        customers.append(existing)

    # 3. Conversations (50)
    created_conversations = 0
    created_promises = 0
    for conv_idx in range(1, 51):
        conv_id = f"seed-conv-{conv_idx:03d}"
        already = db.scalar(select(Message).where(Message.conversation_id == conv_id).limit(1))
        if already:
            continue

        customer = customers[(conv_idx - 1) % len(customers)]
        tpl = CONVERSATION_TEMPLATES[(conv_idx - 1) % len(CONVERSATION_TEMPLATES)]
        policy_key, user_q, agent_a, quote, claim, conditional = tpl

        ts = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc) + timedelta(days=conv_idx)
        m_user = Message(
            customer_id=customer.id,
            conversation_id=conv_id,
            role="customer",
            text=user_q,
            created_at=ts,
        )
        m_agent = Message(
            customer_id=customer.id,
            conversation_id=conv_id,
            role="agent",
            text=agent_a,
            created_at=ts + timedelta(minutes=2),
        )
        db.add(m_user)
        db.add(m_agent)
        db.flush()
        created_conversations += 1

        if quote:
            pol = policies_by_key[policy_key]
            doc_id = f"promise:{conv_id}:{m_agent.id}:1"
            promise = Promise(
                customer_id=customer.id,
                conversation_id=conv_id,
                policy_key=policy_key,
                policy_version=pol.version,
                claim=claim,
                quote=quote,
                conditional=conditional,
                document_id=doc_id,
                created_at=m_agent.created_at,
            )
            db.add(promise)
            db.flush()
            created_promises += 1

            retain_jobs.append(
                (
                    (
                        f"Customer {customer.id} ({customer.name}, {customer.plan}) was promised "
                        f"(policy {policy_key} v{pol.version}): {claim}. "
                        f"Exact quote: \"{quote}\". Conditional: {conditional}."
                    ),
                    doc_id,
                    ["kind:promise", f"customer:{customer.id}", f"policy:{policy_key}"],
                    f"Seed conversation {conv_id}",
                    m_agent.created_at,
                )
            )

    sem = asyncio.Semaphore(8)

    async def _retain_one(job: tuple[str, str, list[str], str, datetime]) -> None:
        content, doc_id, tags, context, ts = job
        async with sem:
            await memory.retain(
                content=content,
                document_id=doc_id,
                tags=tags,
                context=context,
                timestamp=ts,
            )

    await asyncio.gather(*(_retain_one(j) for j in retain_jobs))
    db.commit()
    return {
        "customers_created": created_customers,
        "policies_created": created_policies,
        "conversations_created": created_conversations,
        "promises_created": created_promises,
    }


async def _main() -> None:
    init_db()
    memory = get_memory_store()
    with SessionLocal() as db:
        summary = await seed_all(db, memory)
        print("Seed complete:", summary)


if __name__ == "__main__":
    asyncio.run(_main())
