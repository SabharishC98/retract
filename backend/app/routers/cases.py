from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.deps import get_db, get_llm, get_memory, require_app_key
from app.errors import NotFoundError
from app.llm.client import LLMClient
from app.memory.base import MemoryStore
from app.models import Case, Change, Customer, Policy, Promise
from app.schemas import (
    CaseDetailOut,
    CaseListItem,
    CaseOut,
    DecisionRequest,
    DraftUpdate,
    SendResponse,
)
from app.services import drafts, learning

router = APIRouter(prefix="/cases", tags=["cases"], dependencies=[Depends(require_app_key)])


@router.get("/{case_id}", response_model=CaseDetailOut)
async def get_case(
    case_id: int,
    db: Session = Depends(get_db),
    memory: MemoryStore = Depends(get_memory),
    llm: LLMClient = Depends(get_llm),
) -> CaseDetailOut:
    case = db.get(Case, case_id)
    if not case:
        raise NotFoundError(f"Case {case_id} not found")
    promise = db.get(Promise, case.promise_id)
    customer = db.get(Customer, promise.customer_id) if promise else None
    change = db.get(Change, case.change_id)
    if not promise or not customer:
        raise NotFoundError(f"Case {case_id} context not found")

    old_policy = (
        db.scalar(select(Policy).where(Policy.key == change.policy_key, Policy.version == change.old_version))
        if change
        else None
    )
    new_policy = (
        db.scalar(select(Policy).where(Policy.key == change.policy_key, Policy.version == change.new_version))
        if change
        else None
    )

    suggestion = await learning.suggest(
        memory=memory,
        llm=llm,
        case=case,
        customer=customer,
        promise=promise,
        old_policy=old_policy,
        new_policy=new_policy,
    )

    item = CaseListItem(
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
    return CaseDetailOut(case=item, suggestion=suggestion)


@router.patch("/{case_id}/draft", response_model=CaseOut)
def patch_case_draft(
    case_id: int,
    payload: DraftUpdate,
    db: Session = Depends(get_db),
) -> CaseOut:
    updated = drafts.update_draft(db, case_id, payload.text)
    return CaseOut.model_validate(updated)


@router.post("/{case_id}/apply-suggestion", response_model=CaseOut)
async def apply_case_suggestion(
    case_id: int,
    db: Session = Depends(get_db),
    memory: MemoryStore = Depends(get_memory),
    llm: LLMClient = Depends(get_llm),
) -> CaseOut:
    updated = await drafts.apply_suggestion(db=db, memory=memory, llm=llm, case_id=case_id)
    return CaseOut.model_validate(updated)


@router.post("/{case_id}/decision", response_model=CaseOut)
async def decide_case(
    case_id: int,
    payload: DecisionRequest,
    db: Session = Depends(get_db),
    memory: MemoryStore = Depends(get_memory),
) -> CaseOut:
    updated = await learning.decide(
        db=db,
        memory=memory,
        case_id=case_id,
        action=payload.action,
        reason=payload.reason,
        actor=payload.actor,
    )
    return CaseOut.model_validate(updated)


@router.post("/{case_id}/send", response_model=SendResponse)
async def send_case(
    case_id: int,
    db: Session = Depends(get_db),
    memory: MemoryStore = Depends(get_memory),
) -> SendResponse:
    sent = await drafts.send(db, memory, case_id)
    return SendResponse(
        case=CaseOut.model_validate(sent),
        simulated=True,
        message="Simulated send recorded (promise marked corrected; no external email was transmitted).",
    )
