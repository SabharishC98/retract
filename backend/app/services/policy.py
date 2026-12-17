from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.errors import ConflictError, NotFoundError
from app.memory.base import MemoryStore
from app.models import Change, Policy, utcnow


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def get_effective_policies(db: Session, at: datetime | None = None) -> list[Policy]:
    """Return the latest policy version per key whose effective_at <= at (default now)."""
    ref = _as_utc(at) if at is not None else utcnow()
    all_policies = list(
        db.scalars(select(Policy).order_by(Policy.key.asc(), Policy.version.desc())).all()
    )
    latest_by_key: dict[str, Policy] = {}
    for p in all_policies:
        if _as_utc(p.effective_at) <= ref and p.key not in latest_by_key:
            latest_by_key[p.key] = p
    return list(latest_by_key.values())


def compute_active_policy_ids(policies: list[Policy], at: datetime | None = None) -> set[int]:
    """Derive active policy IDs from effective_at (latest version <= at per key)."""
    ref = _as_utc(at) if at is not None else utcnow()
    best_by_key: dict[str, Policy] = {}
    for p in sorted(policies, key=lambda x: (x.key, -x.version)):
        if _as_utc(p.effective_at) <= ref and p.key not in best_by_key:
            best_by_key[p.key] = p
    return {p.id for p in best_by_key.values()}


async def create_policy(
    db: Session,
    memory: MemoryStore,
    key: str,
    text: str,
    effective_at: datetime,
) -> Policy:
    """Create policy version 1 and retain it in Hindsight."""
    existing = db.scalar(select(Policy).where(Policy.key == key).limit(1))
    if existing:
        raise ConflictError(f"Policy '{key}' already exists; publish a change instead")

    policy = Policy(
        key=key,
        version=1,
        text=text,
        effective_at=effective_at,
        active=True,
    )
    db.add(policy)
    db.flush()

    doc_id = f"policy:{key}:v1"
    try:
        await memory.retain(
            content=f"Policy {key} v1 (effective {effective_at.date().isoformat()}): {text}",
            document_id=doc_id,
            tags=["kind:policy", f"policy:{key}"],
            context=f"Policy {key} version 1",
            timestamp=effective_at,
        )
    except Exception:
        db.rollback()
        raise

    db.commit()
    db.refresh(policy)
    return policy


async def publish_change(
    db: Session,
    memory: MemoryStore,
    key: str,
    new_text: str,
    effective_at: datetime,
) -> Change:
    """Create a new policy version, deactivate old, retain new version, and create Change(status='pending')."""
    latest = db.scalar(
        select(Policy)
        .where(Policy.key == key)
        .order_by(Policy.version.desc())
        .limit(1)
    )
    if not latest:
        raise NotFoundError(f"Policy '{key}' not found")

    old_version = latest.version
    new_version = old_version + 1
    eff_utc = effective_at if effective_at.tzinfo else effective_at.replace(tzinfo=timezone.utc)
    is_effective_now = eff_utc <= utcnow()

    if is_effective_now:
        for p in db.scalars(select(Policy).where(Policy.key == key, Policy.active.is_(True))).all():
            p.active = False

    new_policy = Policy(
        key=key,
        version=new_version,
        text=new_text,
        effective_at=eff_utc,
        active=is_effective_now,
    )
    db.add(new_policy)

    change = Change(
        policy_key=key,
        old_version=old_version,
        new_version=new_version,
        status="pending",
    )
    db.add(change)
    db.flush()

    doc_id = f"policy:{key}:v{new_version}"
    try:
        await memory.retain(
            content=f"Policy {key} v{new_version} (effective {effective_at.date().isoformat()}): {new_text}",
            document_id=doc_id,
            tags=["kind:policy", f"policy:{key}"],
            context=f"Policy {key} version {new_version}",
            timestamp=effective_at,
        )
    except Exception:
        db.rollback()
        raise

    db.commit()
    db.refresh(change)
    return change
