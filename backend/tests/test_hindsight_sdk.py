from unittest.mock import AsyncMock, MagicMock
from hindsight_client_api.models import RecallResponse, ReflectResponse
import pytest
from app.memory.hindsight import HindsightMemoryStore


@pytest.mark.asyncio
async def test_hindsight_store_parses_sdk_recall_and_reflect_models():
    store = HindsightMemoryStore(base_url="http://localhost:8888", api_key="test", bank_id="test-bank")

    recall_model = RecallResponse.from_dict(
        {
            "results": [
                {
                    "id": "fact-1",
                    "text": "Decision for case 1: grandfather Pro SSO.",
                    "document_id": "decision:1",
                    "tags": ["kind:decision", "policy:sso-policy"],
                }
            ]
        }
    )
    reflect_model = ReflectResponse.from_dict(
        {
            "text": "Previously we grandfathered high-value Pro accounts.",
            "based_on": {
                "memories": [
                    {
                        "id": "fact-1",
                        "text": "Decision for case 1: grandfather Pro SSO.",
                        "document_id": "decision:1",
                        "tags": ["kind:decision", "policy:sso-policy"],
                    },
                    {
                        "id": "fact-2",
                        "text": "Decision for case 1: grandfather Pro SSO.",
                        "document_id": None,
                        "tags": ["kind:decision"],
                    },
                ]
            },
        }
    )

    store._client.arecall = AsyncMock(return_value=recall_model)
    store._client.areflect = AsyncMock(return_value=reflect_model)

    hits = await store.recall(query="Pro SSO", tags=["kind:decision"], max_tokens=2048, budget="high")
    assert len(hits) == 1
    assert hits[0].document_id == "decision:1"
    store._client.arecall.assert_awaited_once()
    assert store._client.arecall.call_args.kwargs["budget"] == "high"

    reflection = await store.reflect(query="What should we do?", tags=["kind:decision"])
    assert reflection.text == "Previously we grandfathered high-value Pro accounts."
    assert len(reflection.sources) == 1
    assert reflection.sources[0].document_id == "decision:1"
    store._client.areflect.assert_awaited_once()
    assert store._client.areflect.call_args.kwargs["include_facts"] is True


@pytest.mark.asyncio
async def test_hindsight_reflect_resolves_missing_document_id_via_recall():
    store = HindsightMemoryStore(base_url="http://localhost:8888", api_key="test", bank_id="test-bank")

    reflect_model = ReflectResponse.from_dict(
        {
            "text": "Suggest grandfathering.",
            "based_on": {
                "memories": [
                    {
                        "id": "fact-99",
                        "text": "Grandfather Acme Corp on Pro SSO",
                        "document_id": None,
                        "tags": ["kind:decision"],
                    }
                ]
            },
        }
    )
    recall_model = RecallResponse.from_dict(
        {
            "results": [
                {
                    "id": "fact-99",
                    "text": "Grandfather Acme Corp on Pro SSO",
                    "document_id": "decision:99",
                    "tags": ["kind:decision"],
                }
            ]
        }
    )

    store._client.areflect = AsyncMock(return_value=reflect_model)
    store._client.arecall = AsyncMock(return_value=recall_model)

    reflection = await store.reflect(query="What should we do?", tags=["kind:decision"])
    assert len(reflection.sources) == 1
    assert reflection.sources[0].document_id == "decision:99"


@pytest.mark.asyncio
async def test_hindsight_delete_uses_sdk_documents_api():
    store = HindsightMemoryStore(base_url="http://localhost:8888", api_key="test", bank_id="test-bank")
    store._client.documents.delete_document = AsyncMock(return_value=MagicMock())
    await store.delete_document("promise:c1:1:1")
    store._client.documents.delete_document.assert_awaited_once_with(
        bank_id="test-bank",
        document_id="promise:c1:1:1",
    )


@pytest.mark.asyncio
async def test_hindsight_reflect_drops_unrelated_or_empty_resolved_sources():
    store = HindsightMemoryStore(base_url="http://localhost:8888", api_key="test", bank_id="test-bank")
    reflect_model = ReflectResponse.from_dict(
        {
            "text": "Suggest grandfathering.",
            "based_on": {
                "memories": [
                    {
                        "id": "fact-unmatched",
                        "text": "Specific decision about Acme Corp SSO",
                        "document_id": None,
                        "tags": ["kind:decision"],
                    }
                ]
            },
        }
    )
    # Recall returns an empty-text hit and an unrelated document
    recall_model = RecallResponse.from_dict(
        {
            "results": [
                {"id": "x1", "text": "", "document_id": "decision:empty", "tags": ["kind:decision"]},
                {"id": "x2", "text": "Completely unrelated decision about rate limits", "document_id": "decision:unrelated", "tags": ["kind:decision"]},
            ]
        }
    )
    store._client.areflect = AsyncMock(return_value=reflect_model)
    store._client.arecall = AsyncMock(return_value=recall_model)

    reflection = await store.reflect(query="What should we do?", tags=["kind:decision"])
    assert reflection.sources == []
