import json
from pathlib import Path

from app.services import grounding


def test_similarity_floor_rejects_weak_passages_and_keeps_moderate_evidence():
    weak = {
        "chunk_id": "weak",
        "document_id": "d1",
        "score": 0.39,
        "text": "Follow-up lasted one year.",
    }
    moderate = {**weak, "chunk_id": "moderate", "score": 0.41}
    assert grounding.eligible([weak]) == []
    assert grounding.eligible([moderate]) == [moderate]


def test_v2_fixture_preserves_v1_and_contains_conflict_and_refusals():
    root = Path(__file__).parents[1] / "evaluation"
    old = json.loads((root / "v1/questions.json").read_text())
    new = json.loads((root / "v2/questions.json").read_text())
    docs = json.loads((root / "v2/corpus.json").read_text())
    assert new[:20] == old
    assert len(new) == 30
    assert sum(not q["expected"] for q in new[20:]) == 5
    assert sum(q.get("conflict", False) for q in new[20:]) == 2
    for question in new[20:]:
        for expected in question["expected"]:
            document = next(
                d for d in docs if "pmid:" + d["pmid"] == expected["document_id"]
            )
            assert any(expected["text"] in text for _, text in document["sections"])
