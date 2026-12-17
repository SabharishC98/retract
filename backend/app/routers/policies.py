from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.deps import get_db, get_memory, require_app_key
from app.memory.base import MemoryStore
from app.models import Policy
from app.schemas import ChangeCreate, ChangeOut, PolicyCreate, PolicyOut
from app.services import policy as policy_service

router = APIRouter(prefix="/policies", tags=["policies"], dependencies=[Depends(require_app_key)])


@router.get("", response_model=list[PolicyOut])
def list_policies(db: Session = Depends(get_db)) -> list[PolicyOut]:
    rows = list(
        db.scalars(
            select(Policy).order_by(Policy.key.asc(), Policy.version.desc())
        ).all()
    )
    active_ids = policy_service.compute_active_policy_ids(rows)
    return [
        PolicyOut(
            id=r.id,
            key=r.key,
            version=r.version,
            text=r.text,
            effective_at=r.effective_at,
            active=(r.id in active_ids),
        )
        for r in rows
    ]


@router.post("", response_model=PolicyOut, status_code=status.HTTP_201_CREATED)
async def create_policy(
    payload: PolicyCreate,
    db: Session = Depends(get_db),
    memory: MemoryStore = Depends(get_memory),
) -> PolicyOut:
    created = await policy_service.create_policy(
        db=db,
        memory=memory,
        key=payload.key,
        text=payload.text,
        effective_at=payload.effective_at,
    )
    return PolicyOut.model_validate(created)


@router.post("/{key}/changes", response_model=ChangeOut, status_code=status.HTTP_201_CREATED)
async def create_policy_change(
    key: str,
    payload: ChangeCreate,
    db: Session = Depends(get_db),
    memory: MemoryStore = Depends(get_memory),
) -> ChangeOut:
    change = await policy_service.publish_change(
        db=db,
        memory=memory,
        key=key,
        new_text=payload.new_text,
        effective_at=payload.effective_at,
    )
    old_p = db.scalar(select(Policy).where(Policy.key == key, Policy.version == change.old_version))
    new_p = db.scalar(select(Policy).where(Policy.key == key, Policy.version == change.new_version))
    return ChangeOut(
        id=change.id,
        policy_key=change.policy_key,
        old_version=change.old_version,
        new_version=change.new_version,
        status=change.status,
        error=change.error,
        created_at=change.created_at,
        old_text=old_p.text if old_p else None,
        new_text=new_p.text if new_p else None,
    )
