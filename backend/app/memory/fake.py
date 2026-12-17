from dataclasses import dataclass
from datetime import datetime
import re
from app.errors import MemoryUnavailable
from app.memory.base import Hit, Reflection


@dataclass
class _StoredDoc:
    content: str
    document_id: str
    tags: list[str]
    context: str | None
    timestamp: datetime | None


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


class FakeMemoryStore:
    """In-memory MemoryStore for offline tests only. Production must never fall back to it."""

    def __init__(self) -> None:
        self._docs: dict[str, _StoredDoc] = {}
        self.fail_retain: bool = False
        self.fail_recall: bool = False
        self.fail_reflect: bool = False
        self.healthy: bool = True

    def clear(self) -> None:
        self._docs.clear()

    async def retain(
        self,
        content: str,
        document_id: str,
        tags: list[str],
        context: str | None = None,
        timestamp: datetime | None = None,
    ) -> None:
        if self.fail_retain:
            raise MemoryUnavailable("Simulated retain failure")
        self._docs[document_id] = _StoredDoc(
            content=content,
            document_id=document_id,
            tags=list(tags),
            context=context,
            timestamp=timestamp,
        )

    async def recall(
        self,
        query: str,
        tags: list[str] | None = None,
        max_tokens: int = 2048,
        budget: str = "mid",
    ) -> list[Hit]:
        if self.fail_recall:
            raise MemoryUnavailable("Simulated recall failure")
        required = set(tags or [])
        q_tokens = _tokenize(query)
        scored: list[tuple[int, _StoredDoc]] = []
        for doc in self._docs.values():
            if required and not required.issubset(set(doc.tags)):
                continue
            d_tokens = _tokenize(doc.content)
            overlap = len(q_tokens & d_tokens)
            # If query is empty or wildcard, still return tag-matched docs
            if not q_tokens or overlap > 0 or required:
                scored.append((overlap, doc))

        scored.sort(key=lambda item: item[0], reverse=True)
        hits: list[Hit] = []
        used_tokens = 0
        for _, doc in scored:
            approx_tokens = max(1, len(doc.content.split()))
            if hits and used_tokens + approx_tokens > max_tokens:
                break
            hits.append(Hit(text=doc.content, document_id=doc.document_id, tags=list(doc.tags)))
            used_tokens += approx_tokens
        return hits

    async def reflect(
        self,
        query: str,
        tags: list[str] | None = None,
    ) -> Reflection:
        if self.fail_reflect:
            raise MemoryUnavailable("Simulated reflect failure")
        hits = await self.recall(query=query, tags=tags, max_tokens=4096)
        if not hits:
            return Reflection(text="", sources=[])
        summary_lines = [f"- {h.text}" for h in hits[:5]]
        return Reflection(
            text="Based on prior decisions:\n" + "\n".join(summary_lines),
            sources=hits[:5],
        )

    async def delete_document(self, document_id: str) -> None:
        self._docs.pop(document_id, None)

    async def health(self) -> bool:
        return self.healthy
