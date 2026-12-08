from evaluation.completion_cache import CompletionCache


def test_cache_persists_only_exact_model_and_prompt(tmp_path):
    path = tmp_path / "completions.json"
    messages = [{"role": "user", "content": "What happened?"}]
    cache = CompletionCache(path)
    cache.put(messages, "model-a", '{"claims": []}', 12)
    again = CompletionCache(path)
    assert again.get(messages, "model-a") == {"raw": '{"claims": []}', "tokens": 12}
    assert again.get(messages, "model-b") is None
    assert again.get([{**messages[0], "content": "What changed?"}], "model-a") is None
