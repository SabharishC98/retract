import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
from app.config import get_settings
from app.llm.client import GroqLLMClient, LLMClient
from app.llm.prompts import JUDGE
from app.memory.hindsight import HindsightMemoryStore
from app.services.impact import VerdictResult
from eval.baselines import EvalDoc, PlainVectorRetriever, retrieve_hindsight, retrieve_memory_off

EVAL_BANK_ID = "retract-eval"
NUM_RUNS = 3


def _compute_metrics(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return round(precision, 4), round(recall, 4), round(f1, 4)


async def _judge_item(llm: LLMClient, item: dict) -> str:
    """Use live Groq LLM judge with only what the product would know (no label leakage)."""
    user_prompt = (
        f"Customer Plan: {item['customer_plan']}\n"
        f"Promise Date: {item['promise_date']}\n"
        f"Policy Key: {item['policy_key']}\n"
        f"Policy Version at Promise Time: {item['old_policy']}\n"
        f"New Policy: {item['new_policy']}\n\n"
        f"Promise Claim: {item['promise_text']}\n"
        f"Promise Exact Quote: \"{item['quote']}\"\n"
        f"Conditional: {item['conditional']}\n"
    )
    res = await llm.complete_json(JUDGE, user_prompt, VerdictResult)
    return res.verdict


async def _recreate_eval_bank(store: HindsightMemoryStore) -> None:
    try:
        await store._client.adelete_bank(bank_id=EVAL_BANK_ID)
    except Exception:
        pass
    await store._client.acreate_bank(bank_id=EVAL_BANK_ID, name="Retract Eval Bank")


async def _run_single_pass(
    dataset: list[dict],
    store: HindsightMemoryStore,
    llm: LLMClient,
    vector_retriever: PlainVectorRetriever,
    run_index: int,
    judge_cache: dict[str, str],
) -> dict:
    # Recreate retract-eval bank each run and retain all promises (waiting for completion)
    await _recreate_eval_bank(store)
    sem = asyncio.Semaphore(6)

    async def _retain_one(item: dict) -> None:
        doc_id = f"eval:{item['id']}"
        content = (
            f"Customer ({item['customer_plan']}) on {item['promise_date']} was promised "
            f"(policy {item['policy_key']}): {item['promise_text']} "
            f"Exact quote: \"{item['quote']}\". Conditional: {item['conditional']}."
        )
        async with sem:
            await store.retain(
                content=content,
                document_id=doc_id,
                tags=["kind:promise", f"policy:{item['policy_key']}"],
                context=f"Eval {item['conversation_id']}",
                timestamp=datetime(2026, 6, 15, tzinfo=timezone.utc),
            )

    await asyncio.gather(*(_retain_one(it) for it in dataset))

    # Wait briefly / verify documents are indexed in retract-eval before recall
    await asyncio.sleep(2.0)

    # Pre-fetch retrieval per (method, policy_key) so we measure realistic policy-change retrieval
    policies_seen: dict[str, tuple[str, str]] = {}
    for item in dataset:
        if item["policy_key"] not in policies_seen:
            policies_seen[item["policy_key"]] = (item["old_policy"], item["new_policy"])

    judge_sem = asyncio.Semaphore(5)
    methods_summary: dict[str, dict] = {}

    for method_name in ("memory_off", "plain_vector_search", "hindsight"):
        t_start = time.perf_counter()
        recalled_by_policy: dict[str, set[str]] = {}
        per_policy_latencies: list[float] = []

        for pk, (old_p, new_p) in policies_seen.items():
            t0 = time.perf_counter()
            if method_name == "memory_off":
                hits = await retrieve_memory_off()
            elif method_name == "plain_vector_search":
                hits = vector_retriever.search(old_p, policy_key=pk, threshold=0.25)
            else:
                hits = await retrieve_hindsight(store, pk, old_p, new_p)
            per_policy_latencies.append((time.perf_counter() - t0) * 1000.0)
            recalled_by_policy[pk] = {h.document_id for h in hits}

        # Judge recalled items concurrently with shared LLM judge (cached per item across methods/runs)
        async def _eval_item(item: dict) -> tuple[bool, bool, bool]:
            doc_id = f"eval:{item['id']}"
            was_recalled = doc_id in recalled_by_policy[item["policy_key"]]
            predicted_affected = False
            if was_recalled:
                verdict = judge_cache.get(item["id"])
                if verdict is None:
                    async with judge_sem:
                        verdict = await _judge_item(llm, item)
                    judge_cache[item["id"]] = verdict
                predicted_affected = verdict in ("affected", "unsure")
            return was_recalled, predicted_affected, bool(item["expected_affected"])

        outcomes = await asyncio.gather(*(_eval_item(it) for it in dataset))
        total_elapsed_ms = (time.perf_counter() - t_start) * 1000.0

        tp = fp = fn = 0
        expected_positives = 0
        recalled_positives = 0
        for was_recalled, pred_aff, exp_aff in outcomes:
            if exp_aff:
                expected_positives += 1
                if was_recalled:
                    recalled_positives += 1
            if pred_aff and exp_aff:
                tp += 1
            elif pred_aff and not exp_aff:
                fp += 1
            elif not pred_aff and exp_aff:
                fn += 1

        precision, recall, f1 = _compute_metrics(tp, fp, fn)
        retrieval_recall = round(recalled_positives / expected_positives, 4) if expected_positives else 0.0
        avg_lat = round(total_elapsed_ms / len(dataset), 2)
        methods_summary[method_name] = {
            "method": method_name,
            "run": run_index,
            "retrieval_recall": retrieval_recall,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "avg_latency_ms": avg_lat,
            "tp": tp,
            "fp": fp,
            "fn": fn,
        }

    return methods_summary


async def run_evaluation() -> dict:
    settings = get_settings()
    if not settings.groq_api_key:
        print("ERROR: GROQ_API_KEY is required for live evaluation.", file=sys.stderr)
        sys.exit(1)

    store = HindsightMemoryStore(bank_id=EVAL_BANK_ID)
    if not await store.health():
        print(f"ERROR: Hindsight at {settings.hindsight_url} is not reachable.", file=sys.stderr)
        sys.exit(1)

    llm = GroqLLMClient()
    dataset_path = Path(__file__).resolve().parent / "dataset.json"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

    docs = [
        EvalDoc(document_id=f"eval:{it['id']}", policy_key=it["policy_key"], text=it["promise_text"])
        for it in dataset
    ]
    vector_retriever = PlainVectorRetriever()
    vector_retriever.index(docs)

    runs: list[dict[str, dict]] = []
    judge_cache: dict[str, str] = {}
    for r in range(1, NUM_RUNS + 1):
        print(f"Running evaluation pass {r}/{NUM_RUNS} against live Hindsight ({EVAL_BANK_ID}) + Groq...")
        runs.append(await _run_single_pass(dataset, store, llm, vector_retriever, r, judge_cache))

    methods_out = []
    for method_name in ("memory_off", "plain_vector_search", "hindsight"):
        entries = [run[method_name] for run in runs]

        def _stats(key: str) -> dict:
            vals = [e[key] for e in entries]
            return {
                "mean": round(sum(vals) / len(vals), 4),
                "min": round(min(vals), 4),
                "max": round(max(vals), 4),
            }

        ret_s = _stats("retrieval_recall")
        prec_s = _stats("precision")
        rec_s = _stats("recall")
        f1_s = _stats("f1")
        lat_s = _stats("avg_latency_ms")

        methods_out.append(
            {
                "method": method_name,
                "retrieval_recall": ret_s["mean"],
                "retrieval_recall_range": [ret_s["min"], ret_s["max"]],
                "precision": prec_s["mean"],
                "precision_range": [prec_s["min"], prec_s["max"]],
                "recall": rec_s["mean"],
                "recall_range": [rec_s["min"], rec_s["max"]],
                "f1": f1_s["mean"],
                "f1_range": [f1_s["min"], f1_s["max"]],
                "avg_latency_ms": lat_s["mean"],
                "avg_latency_range": [lat_s["min"], lat_s["max"]],
                "total_cases": len(dataset),
                "tp": entries[-1]["tp"],
                "fp": entries[-1]["fp"],
                "fn": entries[-1]["fn"],
                "runs": entries,
            }
        )

    results = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_size": len(dataset),
        "num_runs": NUM_RUNS,
        "bank_id": EVAL_BANK_ID,
        "methods": methods_out,
    }
    out_path = Path(__file__).resolve().parent / "results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    res = asyncio.run(run_evaluation())
    print(json.dumps(res, indent=2))
