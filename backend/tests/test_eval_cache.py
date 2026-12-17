from eval.run_eval import _verdict_cache_key


def test_verdict_cache_key_changes_when_prompt_model_or_input_changes():
    baseline = _verdict_cache_key("model-a", "judge prompt v1", "customer input")

    assert baseline == _verdict_cache_key("model-a", "judge prompt v1", "customer input")
    assert baseline != _verdict_cache_key("model-a", "judge prompt v2", "customer input")
    assert baseline != _verdict_cache_key("model-b", "judge prompt v1", "customer input")
    assert baseline != _verdict_cache_key("model-a", "judge prompt v1", "different input")
