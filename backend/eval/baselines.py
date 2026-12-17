from dataclasses import dataclass
from typing import Iterable
import numpy as np
from app.memory.base import Hit, MemoryStore


@dataclass
class EvalDoc:
    document_id: str
    policy_key: str
    text: str


class PlainVectorRetriever:
    """Baseline (b): plain cosine vector search using local sentence-transformers."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name)
        self._docs: list[EvalDoc] = []
        self._embeddings: np.ndarray | None = None

    def index(self, docs: Iterable[EvalDoc]) -> None:
        self._docs = list(docs)
        if not self._docs:
            self._embeddings = None
            return
        texts = [d.text for d in self._docs]
        embs = self._model.encode(texts, normalize_embeddings=True)
        self._embeddings = np.asarray(embs, dtype=np.float32)

    def search(self, query: str, top_k: int = 5, threshold: float = 0.25) -> list[Hit]:
        if self._embeddings is None or not self._docs:
            return []
        q_emb = np.asarray(self._model.encode([query], normalize_embeddings=True)[0], dtype=np.float32)
        scores = self._embeddings @ q_emb
        top_idx = np.argsort(scores)[::-1][:top_k]
        hits: list[Hit] = []
        for idx in top_idx:
            if float(scores[idx]) >= threshold:
                doc = self._docs[int(idx)]
                hits.append(Hit(text=doc.text, document_id=doc.document_id, tags=[f"policy:{doc.policy_key}"]))
        return hits


async def retrieve_memory_off(_: str, __: str) -> list[Hit]:
    """Baseline (a): Memory OFF returns zero candidates."""
    return []


async def retrieve_hindsight(
    memory: MemoryStore,
    policy_key: str,
    old_policy: str,
    new_policy: str,
) -> list[Hit]:
    """Method (c): Hindsight multi-query recall with strict tags."""
    queries = [
        old_policy,
        new_policy,
        f"promises about {policy_key} plan tier limits",
    ]
    seen: dict[str, Hit] = {}
    for q in queries:
        hits = await memory.recall(query=q, tags=["kind:promise", f"policy:{policy_key}"], max_tokens=2048)
        for h in hits:
            if h.document_id not in seen:
                seen[h.document_id] = h
    return list(seen.values())
