import json
from typing import Any, TypeVar
from fastapi.testclient import TestClient
import pytest
from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.db import Base, get_db
from app.deps import get_llm, get_memory
from app.errors import LLMError
from app.main import create_app
from app.memory.fake import FakeMemoryStore

T = TypeVar("T", bound=BaseModel)


class FakeLLMClient:
    """Deterministic offline LLMClient for pytest."""

    def __init__(self) -> None:
        self.healthy: bool = True
        self.next_text: str | None = None
        self.next_json: dict[str, Any] | None = None
        self.fail_json: bool = False
        self.last_user_prompts: list[str] = []

    async def complete_text(self, system: str, user: str) -> str:
        self.last_user_prompts.append(user)
        if self.next_text is not None:
            val = self.next_text
            self.next_text = None
            return val
        if "DRAFT" in system or "outreach message" in system:
            return "Hello, previously we promised SAML SSO on Pro. Effective 2026-12-31, SAML SSO moves to Enterprise. We can review transition options with you."
        return "Yes, SAML SSO is included on Pro plans at no extra charge."

    async def complete_json(self, system: str, user: str, model_cls: type[T]) -> T:
        self.last_user_prompts.append(user)
        if self.fail_json:
            raise LLMError("Simulated malformed LLM JSON after repair retry")
        if self.next_json is not None:
            payload = self.next_json
            self.next_json = None
            return model_cls.model_validate(payload)

        name = model_cls.__name__
        if name == "ExtractionResult":
            if "SAML SSO is included on Pro plans at no extra charge" in user:
                return model_cls.model_validate(
                    {
                        "promises": [
                            {
                                "policy_key": "sso-policy",
                                "claim": "SAML SSO is included on Pro plans at no extra charge.",
                                "quote": "SAML SSO is included on Pro plans at no extra charge.",
                                "conditional": False,
                            }
                        ]
                    }
                )
            return model_cls.model_validate({"promises": []})
        if name == "VerdictResult":
            if "Customer Plan: Enterprise" in user and ("Pro plans no longer" in user or "covered under Enterprise" in user or "Enterprise plan" in user):
                return model_cls.model_validate({"verdict": "unaffected", "reason": "Customer is on Enterprise."})
            if "Conditional: True" in user:
                return model_cls.model_validate({"verdict": "unsure", "reason": "Promise is conditional."})
            return model_cls.model_validate({"verdict": "affected", "reason": "New policy removes Pro SSO."})
        if name == "PolicySubjectMatch":
            return model_cls.model_validate(
                {"relevant": True, "reason": "Offline fixture treats recalled promise as relevant."}
            )
        if name == "_SuggestionClassification":
            return model_cls.model_validate(
                {"action": "grandfather", "rationale": "Consistent with prior approved grandfathering decisions."}
            )
        if name == "_SupersedeCheck":
            return model_cls.model_validate({"replaces": "no", "reason": "Distinct claim"})
        return model_cls.model_validate_json(json.dumps({}))

    async def health(self) -> bool:
        return self.healthy


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def fake_memory() -> FakeMemoryStore:
    return FakeMemoryStore()


@pytest.fixture()
def fake_llm() -> FakeLLMClient:
    return FakeLLMClient()


@pytest.fixture()
def client(db_session: Session, fake_memory: FakeMemoryStore, fake_llm: FakeLLMClient):
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_memory] = lambda: fake_memory
    app.dependency_overrides[get_llm] = lambda: fake_llm
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def app_headers() -> dict[str, str]:
    settings = get_settings()
    return {"X-App-Key": settings.app_key}


@pytest.fixture()
def admin_headers() -> dict[str, str]:
    settings = get_settings()
    return {"X-Admin-Key": settings.admin_key}
