import pytest
from app.services.impact import PolicySubjectMatch, VerdictResult
from eval.run_eval import _evaluate_method_pairs, _verdict_cache_key


def test_verdict_cache_key_changes_when_prompt_model_or_input_changes():
    baseline = _verdict_cache_key("model-a", "judge prompt v1", "customer input")

    assert baseline == _verdict_cache_key("model-a", "judge prompt v1", "customer input")
    assert baseline != _verdict_cache_key("model-a", "judge prompt v2", "customer input")
    assert baseline != _verdict_cache_key("model-b", "judge prompt v1", "customer input")
    assert baseline != _verdict_cache_key("model-a", "judge prompt v1", "different input")


def test_verdict_cache_key_single_vs_multi_run_prefix():
    single = _verdict_cache_key("model-a", "prompt", "input", run_index=1, num_runs=1)
    assert not single.startswith("r1:")

    r1 = _verdict_cache_key("model-a", "prompt", "input", run_index=1, num_runs=3)
    r2 = _verdict_cache_key("model-a", "prompt", "input", run_index=2, num_runs=3)
    assert r1.startswith("r1:")
    assert r2.startswith("r2:")
    assert r1 != r2
    assert r1 == f"r1:{single}"


@pytest.mark.asyncio
async def test_eval_checks_cross_policy_relevance_and_reports_unsure_separately(tmp_path, monkeypatch):
    import eval.run_eval as reval

    monkeypatch.setattr(reval, "VERDICT_CACHE_PATH", tmp_path / "vc.json")

    class FakeEvalLLM:
        _model = "fake-eval"

        async def complete_json(self, system: str, user: str, model_cls):
            if model_cls is PolicySubjectMatch:
                return PolicySubjectMatch(relevant=False, reason="Unrelated refund promise")
            if "unsure-case" in user:
                return VerdictResult(verdict="unsure", reason="Unmet condition")
            return VerdictResult(verdict="affected", reason="Conflicts")

    dataset = [
        {
            "id": "p1",
            "policy_key": "sso-policy",
            "customer_plan": "Pro",
            "promise_date": "2026-01-10",
            "old_policy": "SSO on Pro",
            "new_policy": "SSO Enterprise only",
            "promise_text": "unsure-case conditional SSO",
            "quote": "unsure-case conditional SSO",
            "conditional": True,
            "expected_affected": True,
        },
        {
            "id": "p2",
            "policy_key": "refund-policy",
            "customer_plan": "Pro",
            "promise_date": "2026-01-10",
            "old_policy": "30-day refund",
            "new_policy": "14-day refund",
            "promise_text": "30-day full refund guaranteed",
            "quote": "30-day full refund guaranteed",
            "conditional": False,
            "expected_affected": False,
        },
    ]
    policies_seen = {
        "sso-policy": ("SSO on Pro", "SSO Enterprise only"),
        "refund-policy": ("30-day refund", "14-day refund"),
    }
    # Second pass recalls refund promise under sso-policy too
    recalled_by_policy = {
        "sso-policy": {"eval:p1", "eval:p2"},
        "refund-policy": set(),
    }
    metrics = await _evaluate_method_pairs(
        dataset=dataset,
        policies_seen=policies_seen,
        recalled_by_policy=recalled_by_policy,
        llm=FakeEvalLLM(),
        verdict_cache={},
        run_index=1,
        num_runs=1,
    )
    assert metrics["unsure"] == 1
    assert metrics["tp"] == 0  # unsure is NOT counted as confirmed affected
    assert metrics["fp"] == 0  # cross-policy refund promise was filtered by SUBJECT_MATCH
    assert metrics["fn"] == 1
