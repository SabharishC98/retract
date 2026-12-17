from datetime import date, timedelta
from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker
from app.deps import get_db, get_llm, get_memory, rate_limit, require_app_key
from app.errors import ConflictError, NotFoundError
from app.llm.client import LLMClient
from app.memory.base import MemoryStore
from app.models import Case, Change, Customer, Policy, Promise
from app.schemas import AnalyzeRequest, AnalyzeResponse, CaseListItem, ChangeCounts, ChangeOut
from app.services import impact as impact_service

router = APIRouter(prefix="/changes", tags=["changes"], dependencies=[Depends(require_app_key)])


def _build_change_out(db: Session, change: Change) -> ChangeOut:
    rows = db.execute(
        select(Case, Promise, Customer)
        .join(Promise, Case.promise_id == Promise.id)
        .join(Customer, Promise.customer_id == Customer.id)
        .where(Case.change_id == change.id)
    ).all()
    cases = [r[0] for r in rows]
    today = date.today()
    cutoff = today + timedelta(days=60)
    affected_customers: dict[int, Customer] = {}
    for c, _, cust in rows:
        if c.verdict == "affected":
            affected_customers[cust.id] = cust

    deal_value_at_risk = sum(cust.deal_value for cust in affected_customers.values())
    renewals_within_60d = sum(
        1
        for cust in affected_customers.values()
        if cust.renewal_date is not None and today <= cust.renewal_date <= cutoff
    )

    counts = ChangeCounts(
        total=len(cases),
        affected=sum(1 for c in cases if c.verdict == "affected"),
        unaffected=sum(1 for c in cases if c.verdict == "unaffected"),
        unsure=sum(1 for c in cases if c.verdict == "unsure"),
        open=sum(1 for c in cases if c.status == "open"),
        approved=sum(1 for c in cases if c.status == "approved"),
        rejected=sum(1 for c in cases if c.status == "rejected"),
        sent=sum(1 for c in cases if c.status == "sent"),
        deal_value_at_risk=round(deal_value_at_risk, 2),
        renewals_within_60d=renewals_within_60d,
    )
    old_p = db.scalar(select(Policy).where(Policy.key == change.policy_key, Policy.version == change.old_version))
    new_p = db.scalar(select(Policy).where(Policy.key == change.policy_key, Policy.version == change.new_version))
    return ChangeOut(
        id=change.id,
        policy_key=change.policy_key,
        old_version=change.old_version,
        new_version=change.new_version,
        status=change.status,
        error=change.error,
        created_at=change.created_at,
        counts=counts,
        old_text=old_p.text if old_p else None,
        new_text=new_p.text if new_p else None,
    )


@router.get("", response_model=list[ChangeOut])
def list_changes(db: Session = Depends(get_db)) -> list[ChangeOut]:
    changes = db.scalars(select(Change).order_by(Change.created_at.desc(), Change.id.desc())).all()
    return [_build_change_out(db, ch) for ch in changes]


@router.get("/{change_id}", response_model=ChangeOut)
def get_change(change_id: int, db: Session = Depends(get_db)) -> ChangeOut:
    change = db.get(Change, change_id)
    if not change:
        raise NotFoundError(f"Change {change_id} not found")
    return _build_change_out(db, change)


async def _run_analyze_task(
    bind,
    memory: MemoryStore,
    llm: LLMClient,
    change_id: int,
) -> None:
    SessionMaker = sessionmaker(bind=bind, autoflush=False, autocommit=False, expire_on_commit=False)
    with SessionMaker() as bg_db:
        try:
            await impact_service.analyze(bg_db, memory, llm, change_id, use_memory=True)
        except Exception:
            # Error status is recorded on the Change row inside impact_service.analyze
            pass


@router.post(
    "/{change_id}/analyze",
    response_model=AnalyzeResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("analyze", max_requests=10, window_seconds=60))],
)
async def analyze_change(
    change_id: int,
    payload: AnalyzeRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    memory: MemoryStore = Depends(get_memory),
    llm: LLMClient = Depends(get_llm),
) -> AnalyzeResponse:
    change = db.get(Change, change_id)
    if not change:
        raise NotFoundError(f"Change {change_id} not found")

    if not payload.use_memory:
        res = await impact_service.analyze(db, memory, llm, change_id, use_memory=False)
        return AnalyzeResponse(**res)

    if change.status == "running":
        raise ConflictError(f"Impact analysis is already running for change {change_id}")

    change.status = "running"
    change.error = None
    db.commit()

    background_tasks.add_task(_run_analyze_task, db.get_bind(), memory, llm, change_id)
    return AnalyzeResponse(
        change_id=change.id,
        status="running",
        message="Impact analysis started in background.",
    )


@router.get("/{change_id}/cases", response_model=list[CaseListItem])
def list_change_cases(
    change_id: int,
    verdict: str | None = Query(default=None),
    case_status: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> list[CaseListItem]:
    change = db.get(Change, change_id)
    if not change:
        raise NotFoundError(f"Change {change_id} not found")

    stmt = (
        select(Case, Promise, Customer)
        .join(Promise, Case.promise_id == Promise.id)
        .join(Customer, Promise.customer_id == Customer.id)
        .where(Case.change_id == change_id)
    )
    if verdict:
        stmt = stmt.where(Case.verdict == verdict)
    if case_status:
        stmt = stmt.where(Case.status == case_status)
    stmt = stmt.order_by(Case.risk_score.desc(), Case.id.asc())

    rows = db.execute(stmt).all()
    items: list[CaseListItem] = []
    for case, promise, customer in rows:
        items.append(
            CaseListItem(
                id=case.id,
                change_id=case.change_id,
                promise_id=case.promise_id,
                verdict=case.verdict,
                reason=case.reason,
                risk_score=case.risk_score,
                draft=case.draft,
                status=case.status,
                decided_by=case.decided_by,
                decision_reason=case.decision_reason,
                updated_at=case.updated_at,
                customer_id=customer.id,
                customer_name=customer.name,
                customer_plan=customer.plan,
                deal_value=customer.deal_value,
                renewal_date=customer.renewal_date,
                policy_key=promise.policy_key,
                policy_version=promise.policy_version,
                claim=promise.claim,
                quote=promise.quote,
                conditional=promise.conditional,
                document_id=promise.document_id,
                conversation_id=promise.conversation_id,
            )
        )
    return items
