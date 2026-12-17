from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.deps import get_db, require_app_key
from app.errors import NotFoundError
from app.models import Case, Customer, Message, Promise
from app.schemas import CaseOut, CustomerCreate, CustomerOut, MessageOut, PromiseOut, TimelineOut

router = APIRouter(prefix="/customers", tags=["customers"], dependencies=[Depends(require_app_key)])


@router.get("", response_model=list[CustomerOut])
def list_customers(db: Session = Depends(get_db)) -> list[CustomerOut]:
    rows = db.scalars(select(Customer).order_by(Customer.deal_value.desc(), Customer.id.asc())).all()
    return [CustomerOut.model_validate(r) for r in rows]


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db)) -> CustomerOut:
    customer = Customer(
        name=payload.name,
        plan=payload.plan,
        deal_value=payload.deal_value,
        renewal_date=payload.renewal_date,
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.get("/{customer_id}/timeline", response_model=TimelineOut)
def get_customer_timeline(customer_id: int, db: Session = Depends(get_db)) -> TimelineOut:
    customer = db.get(Customer, customer_id)
    if not customer:
        raise NotFoundError(f"Customer {customer_id} not found")

    messages = list(
        db.scalars(
            select(Message)
            .where(Message.customer_id == customer_id)
            .order_by(Message.created_at.asc(), Message.id.asc())
        ).all()
    )
    promises = list(
        db.scalars(
            select(Promise)
            .where(Promise.customer_id == customer_id)
            .order_by(Promise.created_at.asc(), Promise.id.asc())
        ).all()
    )
    promise_ids = [p.id for p in promises]
    cases: list[Case] = []
    if promise_ids:
        cases = list(
            db.scalars(
                select(Case)
                .where(Case.promise_id.in_(promise_ids))
                .order_by(Case.updated_at.desc(), Case.id.desc())
            ).all()
        )

    return TimelineOut(
        customer=CustomerOut.model_validate(customer),
        messages=[MessageOut.model_validate(m) for m in messages],
        promises=[PromiseOut.model_validate(p) for p in promises],
        cases=[CaseOut.model_validate(c) for c in cases],
    )
