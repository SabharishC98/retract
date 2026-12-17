import asyncio
from datetime import datetime
import inspect
import logging
from typing import Any
from hindsight_client import Hindsight
import httpx
from app.config import get_settings
from app.errors import MemoryUnavailable
from app.memory.base import Hit, MemoryStore, Reflection

logger = logging.getLogger(__name__)


class HindsightMemoryStore:
    """Production MemoryStore backed by Hindsight 1.3.2 async SDK with 3 retries + backoff."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        bank_id: str | None = None,
    ) -> None:
        settings = get_settings()
        self._base_url = (base_url or settings.hindsight_url).rstrip("/")
        self._api_key = api_key if api_key is not None else settings.hindsight_api_key
        self._bank_id = bank_id or settings.hindsight_bank_id
        self._client = Hindsight(
            base_url=self._base_url,
            api_key=self._api_key or None,
            timeout=30.0,
        )
        self._http = httpx.AsyncClient(timeout=10.0)

    async def _with_retry(self, op_name: str, coro_factory):
        delays = [0.3, 0.8, 1.8]
        last_exc: Exception | None = None
        for attempt in range(len(delays) + 1):
            try:
                return await coro_factory()
            except Exception as exc:
                last_exc = exc
                if attempt < len(delays):
                    await asyncio.sleep(delays[attempt])
                    continue
                logger.warning("Hindsight %s failed after retries: %s", op_name, exc)
                raise MemoryUnavailable(f"Hindsight {op_name} is temporarily unavailable.") from exc
        logger.warning("Hindsight %s failed: %s", op_name, last_exc)
        raise MemoryUnavailable(f"Hindsight {op_name} is temporarily unavailable.")

    async def retain(
        self,
        content: str,
        document_id: str,
        tags: list[str],
        context: str | None = None,
        timestamp: datetime | None = None,
    ) -> None:
        await self._with_retry(
            "retain",
            lambda: self._client.aretain(
                bank_id=self._bank_id,
                content=content,
                document_id=document_id,
                tags=tags,
                context=context,
                timestamp=timestamp,
            ),
        )

    async def recall(
        self,
        query: str,
        tags: list[str] | None = None,
        max_tokens: int = 2048,
        budget: str = "mid",
    ) -> list[Hit]:
        resp = await self._with_retry(
            "recall",
            lambda: self._client.arecall(
                bank_id=self._bank_id,
                query=query,
                tags=tags,
                tags_match="all_strict" if tags else "any",
                max_tokens=max_tokens,
                budget=budget,
            ),
        )
        results = getattr(resp, "results", None)
        if results is None and isinstance(resp, list):
            results = resp

        hits: list[Hit] = []
        approx_tokens = 0
        for item in results or []:
            text = getattr(item, "text", "") or ""
            doc_id = getattr(item, "document_id", None) or ""
            approx_tokens += max(1, len(text.split()))
            hits.append(
                Hit(
                    text=text,
                    document_id=doc_id,
                    tags=list(getattr(item, "tags", None) or []),
                )
            )

        if max_tokens > 0 and approx_tokens >= int(max_tokens * 0.85):
            logger.warning(
                "Hindsight recall approached max_tokens cap (%d/%d approx words) for query=%r tags=%s",
                approx_tokens,
                max_tokens,
                query[:80],
                tags,
            )
        return hits

    async def reflect(
        self,
        query: str,
        tags: list[str] | None = None,
    ) -> Reflection:
        resp = await self._with_retry(
            "reflect",
            lambda: self._client.areflect(
                bank_id=self._bank_id,
                query=query,
                tags=tags,
                tags_match="all_strict" if tags else "any",
                include_facts=True,
            ),
        )
        text = getattr(resp, "text", "") or ""
        based_on: Any = getattr(resp, "based_on", None)
        raw_memories: list[Any] = []
        if based_on is not None:
            memories_attr = getattr(based_on, "memories", None)
            if memories_attr is not None:
                raw_memories = list(memories_attr)
            elif isinstance(based_on, dict) and "memories" in based_on:
                raw_memories = list(based_on["memories"] or [])

        sources: list[Hit] = []
        seen_doc_ids: set[str] = set()
        for entry in raw_memories:
            hit = self._fact_to_hit(entry)
            if not hit.document_id and hit.text:
                resolved = await self._resolve_document_id(hit.text, tags=tags)
                if resolved:
                    hit.document_id = resolved
            if not hit.document_id:
                continue
            if hit.document_id not in seen_doc_ids:
                seen_doc_ids.add(hit.document_id)
                sources.append(hit)

        return Reflection(text=text, sources=sources)

    async def _resolve_document_id(self, fact_text: str, tags: list[str] | None) -> str:
        fact_norm = fact_text.strip()
        if not fact_norm:
            return ""
        try:
            hits = await self.recall(query=fact_norm, tags=tags, max_tokens=512, budget="low")
            for h in hits:
                h_text = (h.text or "").strip()
                if h.document_id and h_text and (fact_norm in h_text or h_text in fact_norm):
                    return h.document_id
        except Exception:
            pass
        return ""

    @staticmethod
    def _fact_to_hit(entry: Any) -> Hit:
        if isinstance(entry, dict):
            return Hit(
                text=str(entry.get("text") or ""),
                document_id=str(entry.get("document_id") or ""),
                tags=list(entry.get("tags") or []),
            )
        return Hit(
            text=str(getattr(entry, "text", "") or ""),
            document_id=str(getattr(entry, "document_id", None) or ""),
            tags=list(getattr(entry, "tags", None) or []),
        )

    async def delete_document(self, document_id: str) -> None:
        async def _do_delete():
            res = self._client.documents.delete_document(
                bank_id=self._bank_id,
                document_id=document_id,
            )
            if inspect.isawaitable(res):
                return await res
            return res

        await self._with_retry("delete_document", _do_delete)

    async def health(self) -> bool:
        try:
            resp = await self._http.get(f"{self._base_url}/health")
            return 200 <= resp.status_code < 300
        except Exception:
            return False


_memory_singleton: MemoryStore | None = None


def get_memory_store() -> MemoryStore:
    global _memory_singleton
    if _memory_singleton is None:
        _memory_singleton = HindsightMemoryStore()
    return _memory_singleton
