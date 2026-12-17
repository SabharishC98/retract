import asyncio
from dataclasses import dataclass
from typing import Any, Iterable
from app.memory.base import Hit, MemoryStore


@dataclass
class EvalDoc:
    document_id: str
    policy_key: str
    text: str


class PlainVectorRetriever:
    """Baseline (b): plain cosine vector search using local sentence-transformers with identical two-pass retrieval."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name)
        self._docs: list[EvalDoc] = []
        self._embeddings: Any = None

    def index(self, docs: Iterable[EvalDoc]) -> None:
        import numpy as np

        self._docs = list(docs)
        if not self._docs:
            self._embeddings = None
            return
        texts = [d.text for d in self._docs]
        embs = self._model.encode(texts, normalize_embeddings=True)
        self._embeddings = np.asarray(embs, dtype=np.float32)

    def search(
        self,
        query: str,
        policy_key: str,
        threshold: float = 0.25,
        extra_queries: list[str] | None = None,
    ) -> list[Hit]:
        """Pass 1 with policy_key filter + Pass 2 without policy filter (matching Hindsight)."""
        if self._embeddings is None or not self._docs:
            return []
        import numpy as np

        queries = [query, *(extra_queries or [])]
        q_embs = np.asarray(self._model.encode(queries, normalize_embeddings=True), dtype=np.float32)
        scores_mat = self._embeddings @ q_embs.T
        max_scores = scores_mat.max(axis=1)
        seen: dict[str, Hit] = {}
        for idx in np.argsort(max_scores)[::-1]:
            doc = self._docs[int(idx)]
            score = float(max_scores[idx])
            if doc.policy_key == policy_key and score >= threshold:
                seen[doc.document_id] = Hit(text=doc.text, document_id=doc.document_id, tags=[f"policy:{doc.policy_key}"])
            elif score >= max(threshold, 0.35):
                # Second pass without policy filter
                seen[doc.document_id] = Hit(text=doc.text, document_id=doc.document_id, tags=[f"policy:{doc.policy_key}"])
        return list(seen.values())


async def retrieve_memory_off() -> list[Hit]:
    """Baseline (a): Memory OFF returns zero candidates."""
    return []


async def retrieve_hindsight(
    memory: MemoryStore,
    policy_key: str,
    old_policy: str,
    new_policy: str,
) -> list[Hit]:
    """Method (c): Hindsight multi-query recall (pass 1 with policy tag, pass 2 without policy filter)."""
    queries = [
        old_policy,
        new_policy,
        f"Pro plan promises about {policy_key}: {old_policy[:120]}",
        f"Enterprise plan promises about {policy_key}: {old_policy[:120]}",
    ]
    pass1 = asyncio.gather(
        *(
            memory.recall(
                query=q,
                tags=["kind:promise", f"policy:{policy_key}"],
                max_tokens=4096,
                budget="high",
            )
            for q in queries
        )
    )
    pass2 = asyncio.gather(
        memory.recall(query=old_policy, tags=["kind:promise"], max_tokens=4096, budget="high"),
        memory.recall(query=new_policy, tags=["kind:promise"], max_tokens=4096, budget="high"),
    )
    results1, results2 = await asyncio.gather(pass1, pass2)
    seen: dict[str, Hit] = {}
    for hits in [*results1, *results2]:
        for h in hits:
            if h.document_id and h.document_id not in seen:
                seen[h.document_id] = h
    return list(seen.values())
