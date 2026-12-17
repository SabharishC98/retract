from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class HitSchema(BaseModel):
    text: str
    document_id: str
    tags: list[str] = Field(default_factory=list)


class HealthOut(BaseModel):
    db: str
    hindsight: str
    llm: str


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    plan: str = Field(default="Pro", min_length=1, max_length=50)
    deal_value: float = Field(default=0.0, ge=0.0)
    renewal_date: date | None = None


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    plan: str
    deal_value: float
    renewal_date: date | None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    customer_id: int
    conversation_id: str
    role: str
    text: str
    capture_pending: bool = False
    created_at: datetime


class PromiseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    customer_id: int
    conversation_id: str
    policy_key: str
    policy_version: int
    claim: str
    quote: str
    conditional: bool
    status: Literal["live", "superseded", "corrected"] = "live"
    superseded_by: int | None = None
    document_id: str
    created_at: datetime


class CaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    change_id: int
    promise_id: int
    verdict: Literal["affected", "unaffected", "unsure"]
    reason: str
    risk_score: float
    draft: str
    status: Literal["open", "approved", "rejected", "sent"]
    decided_by: str | None
    decision_reason: str | None
    updated_at: datetime


class TimelineOut(BaseModel):
    customer: CustomerOut
    messages: list[MessageOut]
    promises: list[PromiseOut]
    cases: list[CaseOut]


class ChatRequest(BaseModel):
    customer_id: int
    conversation_id: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=4000)
    use_memory: bool = True


class ChatResponse(BaseModel):
    reply: MessageOut
    hits: list[HitSchema]
    promises: list[PromiseOut]


class PolicyCreate(BaseModel):
    key: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=8000)
    effective_at: datetime


class PolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    key: str
    version: int
    text: str
    effective_at: datetime
    active: bool


class ChangeCreate(BaseModel):
    new_text: str = Field(min_length=1, max_length=8000)
    effective_at: datetime


class ChangeCounts(BaseModel):
    total: int = 0
    affected: int = 0
    unaffected: int = 0
    unsure: int = 0
    open: int = 0
    approved: int = 0
    rejected: int = 0
    sent: int = 0
    deal_value_at_risk: float = 0.0
    renewals_within_60d: int = 0


class ChangeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    policy_key: str
    old_version: int
    new_version: int
    status: str
    error: str | None = None
    created_at: datetime
    counts: ChangeCounts = Field(default_factory=ChangeCounts)
    old_text: str | None = None
    new_text: str | None = None


class AnalyzeRequest(BaseModel):
    use_memory: bool = True


class AnalyzeResponse(BaseModel):
    change_id: int
    status: str
    candidates: int | None = None
    message: str | None = None


class SuggestionOut(BaseModel):
    action: Literal["grandfather", "notify", "offer"]
    rationale: str
    sources: list[HitSchema]


class CaseListItem(CaseOut):
    customer_id: int
    customer_name: str
    customer_plan: str
    deal_value: float
    renewal_date: date | None
    policy_key: str
    policy_version: int
    claim: str
    quote: str
    conditional: bool
    document_id: str
    conversation_id: str


class CaseDetailOut(BaseModel):
    case: CaseListItem
    suggestion: SuggestionOut | None = None


class DraftUpdate(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


class DecisionRequest(BaseModel):
    action: Literal["approve", "reject"]
    reason: str = Field(min_length=1, max_length=2000)
    actor: str = Field(min_length=1, max_length=120)


class SendResponse(BaseModel):
    case: CaseOut
    simulated: bool = True
    message: str


class MemorySearchOut(BaseModel):
    hits: list[HitSchema]
