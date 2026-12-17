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
from app.llm.prompts import JUDGE, SUBJECT_MATCH
from app.memory.hindsight import HindsightMemoryStore
from app.models import Case, Customer, Promise
from app.services import learning
from app.services.impact import PolicySubjectMatch, VerdictResult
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


def _judge_prompt_for_change(item: dict, changed_pk: str, old_policy: str, new_policy: str) -> str:
    """Build judge prompt using only product-visible promise data + the changed policy."""
    filed_pk = item.get("filed_policy_key", changed_pk)
    return (
        f"Customer Plan: {item['customer_plan']}\n"
        f"Promise Date: {item['promise_date']}\n"
        f"Policy Key: {filed_pk}\n"
        f"Policy Version at Promise Time: {old_policy}\n"
        f"New Policy: {new_policy}\n\n"
        f"Promise Claim: {item['promise_text']}\n"
        f"Promise Exact Quote: \"{item['quote']}\"\n"
        f"Conditional: {item['conditional']}\n"
    )


def _subject_match_prompt(item: dict, changed_pk: str, old_policy: str, new_policy: str) -> str:
    return (
        f"Changed Policy Key: {changed_pk}\n"
        f"Old Policy: {old_policy}\n"
        f"New Policy: {new_policy}\n"
        f"Promise Claim: {item['promise_text']}\n"
        f"Promise Quote: {item['quote']}\n"
    )


async def _evaluate_method_pairs(
    dataset: list[dict],
    policies_seen: dict[str, tuple[str, str]],
    recalled_by_policy: dict[str, set[str]],
    llm: LLMClient,
    verdict_cache: dict[str, str],
    run_index: int,
    num_runs: int,
    judge_sem: asyncio.Semaphore | None = None,
) -> dict:
    """Evaluate all recalled (promise, changed_policy) pairs using production subject-match + judge."""
    by_doc = {f"eval:{it['id']}": it for it in dataset}
    model = getattr(llm, "_model", get_settings().groq_model)
    sem = asyncio.Semaphore(1)

    async def _cached_json(system: str, user: str, model_cls):
        key = _verdict_cache_key(model, system, user, run_index=run_index, num_runs=num_runs)
        if key in verdict_cache:
            raw = verdict_cache[key]
            try:
                return model_cls.model_validate_json(raw)
            except Exception:
                if model_cls is VerdictResult and raw in ("affected", "unaffected", "unsure"):
                    return VerdictResult(verdict=raw, reason="cached")
        async with sem:
            if hasattr(llm, "_client"):
                await asyncio.sleep(6.2)
            res = await llm.complete_json(system, user, model_cls)
        verdict_cache[key] = res.model_dump_json()
        _save_verdict_cache(verdict_cache)
        return res

    # Evaluate every recalled (doc_id, changed_pk) pair without leaking ground-truth item['policy_key']
    pair_tasks = []
    for changed_pk, (old_p, new_p) in policies_seen.items():
        for doc_id in recalled_by_policy.get(changed_pk, set()):
            item = by_doc.get(doc_id)
            if not item:
                continue
            pair_tasks.append((item, changed_pk, old_p, new_p))

    async def _eval_pair(item: dict, changed_pk: str, old_p: str, new_p: str) -> tuple[str, str, str]:
        filed_pk = item.get("filed_policy_key", item["policy_key"])
        if filed_pk != changed_pk:
            subj = await _cached_json(
                SUBJECT_MATCH,
                _subject_match_prompt(item, changed_pk, old_p, new_p),
                PolicySubjectMatch,
            )
            if not subj.relevant:
                return f"eval:{item['id']}", changed_pk, "skipped"
        vres = await _cached_json(
            JUDGE,
            _judge_prompt_for_change(item, changed_pk, old_p, new_p),
            VerdictResult,
        )
        return f"eval:{item['id']}", changed_pk, vres.verdict

    pair_results = await asyncio.gather(*(_eval_pair(*t) for t in pair_tasks))

    # Map predictions back to (doc_id, changed_pk)
    pred_map: dict[tuple[str, str], str] = {(doc_id, pk): v for doc_id, pk, v in pair_results}

    tp = fp = fn = unsure_count = 0
    expected_positives = 0
    recalled_positives = 0

    for item in dataset:
        doc_id = f"eval:{item['id']}"
        target_pk = item["policy_key"]
        exp_aff = bool(item["expected_affected"])
        was_recalled = doc_id in recalled_by_policy.get(target_pk, set())
        if exp_aff:
            expected_positives += 1
            if was_recalled:
                recalled_positives += 1

        target_verdict = pred_map.get((doc_id, target_pk), "unaffected")
        if target_verdict == "unsure":
            unsure_count += 1
        pred_aff = target_verdict == "affected"
        if pred_aff and exp_aff:
            tp += 1
        elif pred_aff and not exp_aff:
            fp += 1
        elif not pred_aff and exp_aff:
            fn += 1

    # Any cross-policy false positive where an unrelated change marked an item affected
    for (doc_id, changed_pk), verdict in pred_map.items():
        item = by_doc[doc_id]
        if changed_pk != item["policy_key"]:
            if verdict == "unsure":
                unsure_count += 1
            elif verdict == "affected":
                fp += 1

    precision, recall, f1 = _compute_metrics(tp, fp, fn)
    retrieval_recall = round(recalled_positives / expected_positives, 4) if expected_positives else 0.0
    return {
        "retrieval_recall": retrieval_recall,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "unsure": unsure_count,
    }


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
                hits = vector_retriever.search(
                    old_p,
                    policy_key=pk,
                    threshold=0.25,
                    extra_queries=[
                        new_p,
                        f"Pro plan promises about {pk}: {old_p[:120]}",
                        f"Enterprise plan promises about {pk}: {old_p[:120]}",
                    ],
                )
            else:
                hits = await retrieve_hindsight(store, pk, old_p, new_p)
            recalled_by_policy[pk] = {h.document_id for h in hits}

        metrics = await _evaluate_method_pairs(
            dataset=dataset,
            policies_seen=policies_seen,
            recalled_by_policy=recalled_by_policy,
            llm=llm,
            verdict_cache=verdict_cache,
            run_index=run_index,
            num_runs=num_runs,
            judge_sem=judge_sem,
        )
        total_elapsed_ms = (time.perf_counter() - t_start) * 1000.0
        avg_lat = round(total_elapsed_ms / len(dataset), 2)
        methods_summary[method_name] = {
            "method": method_name,
            "run": run_index,
            **metrics,
            "avg_latency_ms": avg_lat,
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

        correct = 0
        for idx, h in enumerate(held_out, start=1):
            # Evaluate every held-out case independently with a clean suggestion cache
            learning.invalidate_cache()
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
            if hasattr(llm, "_client") and target_n > 0:
                await asyncio.sleep(6.2)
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
                "unsure": entries[-1].get("unsure", 0),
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
