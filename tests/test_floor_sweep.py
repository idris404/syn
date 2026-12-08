import numpy as np

from evaluation.floor_sweep import sweep


class Encoder:
    def encode(self, texts, normalize_embeddings=False):
        if isinstance(texts, list):
            return np.tile([1.0, 0.0], (len(texts), 1))
        return np.array([1.0, 0.0])


def test_floor_sweep_counts_refusals_without_retrieving_again():
    from app.config import settings

    original = settings.evidence_floor
    report = {
        "model": "minilm-extractive-v1",
        "reranker": "cross-encoder/ms-marco-MiniLM-L-6-v2",
        "cases": [
            {
                "id": "answerable",
                "question": "What was found?",
                "expected": [{"text": "The effect improved.", "document_id": "pmid:1"}],
                "retrieved": [
                    {"chunk_id": "1", "score": 0.7, "text": "The effect improved."}
                ],
            },
            {
                "id": "unanswerable",
                "question": "What dose?",
                "expected": [],
                "retrieved": [
                    {"chunk_id": "2", "score": 0.3, "text": "No dose was reported."}
                ],
            },
        ],
    }
    try:
        outcomes = sweep(report, [0.4, 0.8], Encoder())
    finally:
        settings.evidence_floor = original
    assert [(r["correct_refusals"], r["wrong_refusals"]) for r in outcomes] == [
        (1, 0),
        (1, 1),
    ]
