import json

from evaluation.live_floor_replay import replay


def test_higher_floor_rechecks_saved_live_citations():
    report = {
        "model": "openai/gpt-oss-120b",
        "reranker": "cross-encoder/ms-marco-MiniLM-L-6-v2",
        "minimum_score": 0.4,
        "cases": [
            {
                "id": "answerable",
                "expected": [{"text": "The effect improved."}],
                "status": "answered",
                "retrieved": [
                    {"chunk_id": "a", "score": 0.5, "text": "The effect improved."},
                    {
                        "chunk_id": "b",
                        "score": 0.8,
                        "text": "The study enrolled adults.",
                    },
                ],
                "raw_completion": json.dumps(
                    {"claims": [{"text": "The effect improved.", "chunk_ids": ["a"]}]}
                ),
            },
            {
                "id": "unanswerable",
                "expected": [],
                "status": "answered",
                "retrieved": [
                    {"chunk_id": "c", "score": 0.5, "text": "No dose was reported."}
                ],
                "raw_completion": json.dumps(
                    {"claims": [{"text": "No dose was reported.", "chunk_ids": ["c"]}]}
                ),
            },
        ],
    }
    results = replay(report, [0.4, 0.6])
    assert (results[0]["correct_refusals"], results[0]["wrong_refusals"]) == (0, 0)
    assert (results[1]["correct_refusals"], results[1]["wrong_refusals"]) == (1, 1)
