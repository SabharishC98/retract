from eval.run_eval import _verdict_cache_key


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
