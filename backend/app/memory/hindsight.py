import asyncio
from datetime import datetime
from typing import Any
from hindsight_client import Hindsight
import httpx
from app.config import get_settings
from app.errors import MemoryUnavailable
from app.memory.base import Hit, MemoryStore, Reflection


class HindsightMemoryStore:
    """Production MemoryStore backed by Hindsight async SDK with 3 retries + backoff."""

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
                raise MemoryUnavailable(f"Hindsight {op_name} failed after retries: {exc}") from exc
        raise MemoryUnavailable(f"Hindsight {op_name} failed: {last_exc}")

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
    ) -> list[Hit]:
        results = await self._with_retry(
            "recall",
            lambda: self._client.arecall(
                bank_id=self._bank_id,
                query=query,
                tags=tags,
                tags_match="all_strict" if tags else "any",
                max_tokens=max_tokens,
            ),
        )
        hits: list[Hit] = []
        for item in results or []:
            hits.append(
                Hit(
                    text=getattr(item, "text", "") or "",
                    document_id=getattr(item, "document_id", None) or getattr(item, "id", ""),
                    tags=list(getattr(item, "tags", None) or []),
                )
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
            ),
        )
        text = getattr(resp, "text", "") or ""
        based_on: Any = getattr(resp, "based_on", None)
        sources: list[Hit] = []

        if isinstance(based_on, dict):
            for entries in based_on.values():
                if isinstance(entries, list):
                    for entry in entries:
                        sources.append(self._fact_to_hit(entry))
        elif isinstance(based_on, list):
            for entry in based_on:
                sources.append(self._fact_to_hit(entry))

        return Reflection(text=text, sources=sources)

    @staticmethod
    def _fact_to_hit(entry: Any) -> Hit:
        if isinstance(entry, dict):
            return Hit(
                text=str(entry.get("text") or ""),
                document_id=str(entry.get("document_id") or entry.get("id") or ""),
                tags=list(entry.get("tags") or []),
            )
        return Hit(
            text=str(getattr(entry, "text", "") or ""),
            document_id=str(getattr(entry, "document_id", None) or getattr(entry, "id", "") or ""),
            tags=list(getattr(entry, "tags", None) or []),
        )

    async def delete_document(self, document_id: str) -> None:
        headers = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        async def _do_delete():
            async with httpx.AsyncClient(timeout=15.0) as http:
                url = f"{self._base_url}/v1/default/banks/{self._bank_id}/documents/{document_id}"
                resp = await http.delete(url, headers=headers)
                if resp.status_code not in (200, 204, 404):
                    resp.raise_for_status()

        await self._with_retry("delete_document", _do_delete)

    async def health(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as http:
                resp = await http.get(f"{self._base_url}/health")
                return 200 <= resp.status_code < 300
        except Exception:
            return False


_memory_singleton: MemoryStore | None = None


def get_memory_store() -> MemoryStore:
    global _memory_singleton
    if _memory_singleton is None:
        _memory_singleton = HindsightMemoryStore()
    return _memory_singleton
