from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol, runtime_checkable


@dataclass(slots=True)
class Hit:
    text: str
    document_id: str
    tags: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Reflection:
    text: str
    sources: list[Hit] = field(default_factory=list)


@runtime_checkable
class MemoryStore(Protocol):
    async def retain(
        self,
        content: str,
        document_id: str,
        tags: list[str],
        context: str | None = None,
        timestamp: datetime | None = None,
    ) -> None: ...

    async def recall(
        self,
        query: str,
        tags: list[str] | None = None,
        max_tokens: int = 2048,
        budget: str = "mid",
    ) -> list[Hit]: ...

    async def reflect(
        self,
        query: str,
        tags: list[str] | None = None,
    ) -> Reflection: ...

    async def delete_document(self, document_id: str) -> None: ...

    async def health(self) -> bool: ...
