import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from app.config import get_settings
from app.llm.client import GroqLLMClient, LLMClient
from app.llm.prompts import JUDGE
from app.memory.base import Hit, MemoryStore
from app.memory.fake import FakeMemoryStore
from app.memory.hindsight import HindsightMemoryStore
from app.services.impact import VerdictResult
from eval.baselines import EvalDoc, PlainVectorRetriever, retrieve_hindsight, retrieve_memory_off


def _compute_metrics(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return round(precision, 4), round(recall, 4), round(f1, 4)


async def _judge_hit(
    llm: LLMClient | None,
    item: dict,
) -> str:
    """Use the same LLM judge across all methods (or deterministic fallback if GROQ_API_KEY is unset)."""
    if llm is None:
        if item["category"] == "unrelated_mention" or item["superseded"]:
            return "unaffected"
        if item["customer_plan"] == "Enterprise" and item["policy_key"] == "sso-policy":
            return "unaffected"
        if item["conditional"]:
            return "unsure"
        return "affected"

    user_prompt = (
        f"Policy Key: {item['policy_key']}\n"
        f"Old Policy: {item['old_policy']}\n"
        f"New Policy: {item['new_policy']}\n\n"
        f"Promise Claim: {item['promise_text']}\n"
        f"Promise Exact Quote: \"{item['quote']}\"\n"
        f"Conditional: {item['conditional']}\n"
    )
    res = await llm.complete_json(JUDGE, user_prompt, VerdictResult)
    return res.verdict


async def run_evaluation(use_live_hindsight: bool = False) -> dict:
    dataset_path = Path(__file__).resolve().parent / "dataset.json"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

    settings = get_settings()
    llm: LLMClient | None = GroqLLMClient() if settings.groq_api_key else None

    memory: MemoryStore
    if use_live_hindsight:
        memory = HindsightMemoryStore()
    else:
        memory = FakeMemoryStore()

    # Index all dataset promises into both Hindsight/MemoryStore and PlainVectorRetriever
    docs: list[EvalDoc] = []
    for item in dataset:
        doc_id = f"eval:{item['id']}"
        docs.append(EvalDoc(document_id=doc_id, policy_key=item["policy_key"], text=item["promise_text"]))
        await memory.retain(
            content=f"Customer ({item['customer_plan']}) was promised ({item['policy_key']}): {item['promise_text']}",
            document_id=doc_id,
            tags=["kind:promise", f"policy:{item['policy_key']}"],
            context=f"Eval {item['conversation_id']}",
            timestamp=datetime(2026, 12, 1, tzinfo=timezone.utc),
        )

    vector_retriever = PlainVectorRetriever()
    vector_retriever.index(docs)

    methods_out = []

    for method_name in ("memory_off", "plain_vector_search", "hindsight"):
        tp = fp = fn = 0
        latencies_ms: list[float] = []

        for item in dataset:
            doc_id = f"eval:{item['id']}"
            t0 = time.perf_counter()

            if method_name == "memory_off":
                hits = await retrieve_memory_off(item["policy_key"], item["old_policy"])
            elif method_name == "plain_vector_search":
                hits = vector_retriever.search(item["old_policy"], top_k=5, threshold=0.25)
            else:
                hits = await retrieve_hindsight(
                    memory, item["policy_key"], item["old_policy"], item["new_policy"]
                )

            recalled_ids = {h.document_id for h in hits}
            predicted_affected = False
            if doc_id in recalled_ids:
                verdict = await _judge_hit(llm, item)
                predicted_affected = verdict in ("affected", "unsure")

            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            latencies_ms.append(elapsed_ms)

            expected = bool(item["expected_affected"])
            if predicted_affected and expected:
                tp += 1
            elif predicted_affected and not expected:
                fp += 1
            elif not predicted_affected and expected:
                fn += 1

        precision, recall, f1 = _compute_metrics(tp, fp, fn)
        avg_lat = round(sum(latencies_ms) / len(latencies_ms), 2) if latencies_ms else 0.0
        methods_out.append(
            {
                "method": method_name,
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "avg_latency_ms": avg_lat,
                "total_cases": len(dataset),
                "tp": tp,
                "fp": fp,
                "fn": fn,
            }
        )

    results = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_size": len(dataset),
        "methods": methods_out,
    }
    out_path = Path(__file__).resolve().parent / "results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    res = asyncio.run(run_evaluation(use_live_hindsight=False))
    print(json.dumps(res, indent=2))
