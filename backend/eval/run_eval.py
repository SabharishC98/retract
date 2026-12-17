import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time
from app.config import get_settings
from app.errors import LLMError
from app.llm.client import GroqLLMClient, LLMClient
from app.llm.prompts import JUDGE
from app.memory.hindsight import HindsightMemoryStore
from app.models import Case, Customer, Promise
from app.services import learning
from app.services.impact import VerdictResult
from eval.baselines import EvalDoc, PlainVectorRetriever, retrieve_hindsight, retrieve_memory_off

EVAL_BANK_ID = "retract-eval"
VERDICT_CACHE_PATH = Path(__file__).resolve().parent / "verdict_cache.json"


def _verdict_cache_key(
    model: str,
    system_prompt: str,
    user_prompt: str,
    run_index: int = 1,
    num_runs: int = 1,
) -> str:
    """Key a verdict by model and prompt inputs; prefix with r{run_index} only when num_runs > 1."""
    payload = json.dumps(
        [model, system_prompt, user_prompt], ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    if num_runs > 1:
        return f"r{run_index}:{digest}"
    return digest


def _load_verdict_cache() -> dict[str, str]:
    if VERDICT_CACHE_PATH.exists():
        try:
            return json.loads(VERDICT_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_verdict_cache(cache: dict[str, str]) -> None:
    VERDICT_CACHE_PATH.write_text(json.dumps(cache, indent=2), encoding="utf-8")


def _compute_metrics(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return round(precision, 4), round(recall, 4), round(f1, 4)


def _judge_prompt(item: dict) -> str:
    return (
        f"Customer Plan: {item['customer_plan']}\n"
        f"Promise Date: {item['promise_date']}\n"
        f"Policy Key: {item['policy_key']}\n"
        f"Policy Version at Promise Time: {item['old_policy']}\n"
        f"New Policy: {item['new_policy']}\n\n"
        f"Promise Claim: {item['promise_text']}\n"
        f"Promise Exact Quote: \"{item['quote']}\"\n"
        f"Conditional: {item['conditional']}\n"
    )


async def _judge_item(llm: LLMClient, item: dict) -> str:
    """Use live Groq LLM judge with only what the product would know (no label leakage)."""
    user_prompt = _judge_prompt(item)
    res = await llm.complete_json(JUDGE, user_prompt, VerdictResult)
    return res.verdict


async def _recreate_eval_bank(store: HindsightMemoryStore) -> None:
    try:
        await store._client.adelete_bank(bank_id=EVAL_BANK_ID)
    except Exception:
        pass
    await store._client.acreate_bank(bank_id=EVAL_BANK_ID, name="Retract Eval Bank")


async def _wait_until_indexed(store: HindsightMemoryStore, expected_docs: int, timeout_s: float = 60.0) -> None:
    """Poll Hindsight documents API until every eval document is indexed."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            resp = await store._client.alist_documents(bank_id=EVAL_BANK_ID, limit=250)
            items = getattr(resp, "items", None) or []
            if len(items) >= expected_docs:
                return
        except Exception:
            pass
        await asyncio.sleep(0.5)
    raise TimeoutError(f"Timed out waiting for {expected_docs} documents to be indexed in {EVAL_BANK_ID}")


async def _run_single_pass(
    dataset: list[dict],
    store: HindsightMemoryStore,
    llm: LLMClient,
    vector_retriever: PlainVectorRetriever,
    run_index: int,
    verdict_cache: dict[str, str],
    num_runs: int = 3,
) -> dict:
    await _recreate_eval_bank(store)
    sem = asyncio.Semaphore(6)

    async def _retain_one(item: dict) -> None:
        doc_id = f"eval:{item['id']}"
        filed_pk = item.get("filed_policy_key", item["policy_key"])
        content = (
            f"Customer ({item['customer_plan']}) on {item['promise_date']} was promised "
            f"(policy {filed_pk}): {item['promise_text']} "
            f"Exact quote: \"{item['quote']}\". Conditional: {item['conditional']}."
        )
        async with sem:
            await store.retain(
                content=content,
                document_id=doc_id,
                tags=["kind:promise", f"policy:{filed_pk}"],
                context=f"Eval {item['conversation_id']}",
                timestamp=datetime(2026, 6, 15, tzinfo=timezone.utc),
            )

    await asyncio.gather(*(_retain_one(it) for it in dataset))
    await _wait_until_indexed(store, len(dataset))

    policies_seen: dict[str, tuple[str, str]] = {}
    for item in dataset:
        if item["policy_key"] not in policies_seen:
            policies_seen[item["policy_key"]] = (item["old_policy"], item["new_policy"])

    judge_sem = asyncio.Semaphore(5)
    methods_summary: dict[str, dict] = {}

    for method_name in ("memory_off", "plain_vector_search", "hindsight"):
        t_start = time.perf_counter()
        recalled_by_policy: dict[str, set[str]] = {}

        for pk, (old_p, new_p) in policies_seen.items():
            if method_name == "memory_off":
                hits = await retrieve_memory_off()
            elif method_name == "plain_vector_search":
                hits = vector_retriever.search(old_p, policy_key=pk, threshold=0.25)
            else:
                hits = await retrieve_hindsight(store, pk, old_p, new_p)
            recalled_by_policy[pk] = {h.document_id for h in hits}

        async def _eval_item(item: dict) -> tuple[bool, bool, bool]:
            doc_id = f"eval:{item['id']}"
            was_recalled = doc_id in recalled_by_policy[item["policy_key"]]
            predicted_affected = False
            if was_recalled:
                model = getattr(llm, "_model", get_settings().groq_model)
                cache_key = _verdict_cache_key(
                    model, JUDGE, _judge_prompt(item), run_index=run_index, num_runs=num_runs
                )
                verdict = verdict_cache.get(cache_key)
                if verdict is None:
                    async with judge_sem:
                        verdict = await _judge_item(llm, item)
                    verdict_cache[cache_key] = verdict
                    _save_verdict_cache(verdict_cache)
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


async def _run_learning_eval(store: HindsightMemoryStore, llm: LLMClient) -> list[dict]:
    """Measure suggestion accuracy on held-out cases after 0, 5, and 15 retained decisions."""
    learn_path = Path(__file__).resolve().parent / "learning_dataset.json"
    if not learn_path.exists():
        return []
    learn_data = json.loads(learn_path.read_text(encoding="utf-8"))
    train = learn_data["train"]
    held_out = learn_data["held_out"]

    curve: list[dict] = []
    await _recreate_eval_bank(store)

    retained_count = 0
    for target_n in (0, 5, 15):
        if target_n > retained_count:
            batch = train[retained_count:target_n]
            for d in batch:
                await store.retain(
                    content=(
                        f"Decision for {d['id']} on {d['policy_key']} for {d['plan']} "
                        f"(${d['deal_value']:,}): action={d['action']}. Reason: {d['reason']}"
                    ),
                    document_id=f"eval-decision:{d['id']}",
                    tags=["kind:decision", f"policy:{d['policy_key']}"],
                    context="Learning eval precedent",
                    timestamp=datetime(2026, 6, 15, tzinfo=timezone.utc),
                )
            retained_count = target_n
            await _wait_until_indexed(store, retained_count)

        # Reset learning cache for clean measurement at this decision count
        learning._suggestion_cache.clear()
        correct = 0
        for idx, h in enumerate(held_out, start=1):
            cust = Customer(id=idx, name=f"Hold-{idx}", plan=h["plan"], deal_value=float(h["deal_value"]))
            prom = Promise(
                id=idx,
                customer_id=idx,
                conversation_id=f"hold-{idx}",
                policy_key=h["policy_key"],
                policy_version=1,
                claim=h["claim"],
                quote=h["claim"],
                conditional=False,
                document_id=f"promise:hold-{idx}:1:1",
            )
            case = Case(
                id=idx,
                change_id=1,
                promise_id=idx,
                verdict="affected",
                reason="Conflicts",
                risk_score=70.0,
                draft="",
                status="open",
            )
            sugg = await learning.suggest(store, llm, case, cust, prom)
            if sugg is not None and sugg.action == h["expected_action"]:
                correct += 1

        acc = round(correct / len(held_out), 4) if held_out else 0.0
        curve.append({"decisions": target_n, "accuracy": acc, "correct": correct, "total": len(held_out)})
    return curve


async def run_evaluation(num_runs: int = 3) -> dict:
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
        EvalDoc(
            document_id=f"eval:{it['id']}",
            policy_key=it.get("filed_policy_key", it["policy_key"]),
            text=it["promise_text"],
        )
        for it in dataset
    ]
    vector_retriever = PlainVectorRetriever()
    vector_retriever.index(docs)

    verdict_cache = _load_verdict_cache()
    runs: list[dict[str, dict]] = []
    try:
        for r in range(1, num_runs + 1):
            print(f"Running evaluation pass {r}/{num_runs} against live Hindsight ({EVAL_BANK_ID}) + Groq...")
            runs.append(
                await _run_single_pass(
                    dataset, store, llm, vector_retriever, r, verdict_cache, num_runs=num_runs
                )
            )
        learning_curve = await _run_learning_eval(store, llm)
    except LLMError as exc:
        print(f"ERROR: Groq LLM failed (partial verdicts saved to {VERDICT_CACHE_PATH} for resume): {exc}", file=sys.stderr)
        sys.exit(1)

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
        "num_runs": num_runs,
        "bank_id": EVAL_BANK_ID,
        "methods": methods_out,
        "learning_curve": learning_curve,
    }
    out_path = Path(__file__).resolve().parent / "results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Retract live evaluation against Hindsight + Groq.")
    parser.add_argument("--runs", type=int, default=3, help="Number of evaluation runs (default: 3)")
    args = parser.parse_args()
    res = asyncio.run(run_evaluation(num_runs=args.runs))
    print(json.dumps(res, indent=2))
