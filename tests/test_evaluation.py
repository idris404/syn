import json

from evaluation.run import score_claims, score_proposals, score_retrieval


def test_retrieval_requires_evidence_and_does_not_double_count_overlap():
    gold = [
        {"document_id": "d", "text": "Result."},
        {"document_id": "e", "text": "Second."},
    ]
    hits = [
        {"document_id": "d", "text": "Intro."},
        {"document_id": "d", "text": "Result."},
        {"document_id": "d", "text": "Result."},
    ]
    assert score_retrieval(gold, hits) == {
        "document_recall_at_5": 0.5,
        "passage_recall_at_5": 0.5,
        "mrr_at_5": 0.5,
    }
    assert score_retrieval(gold, [])["mrr_at_5"] == 0
    assert score_retrieval([], hits) is None


def test_irrelevant_but_cited_answer_fails_gold_fact_check():
    hits = [{"chunk_id": "c", "document_id": "d", "text": "Unrelated."}]
    claims = [{"text": "Unrelated.", "chunk_ids": ["c"]}]
    scores = score_claims(claims, hits, [{"text": "Expected.", "document_id": "d"}])
    assert scores["valid"] == 1 and scores["unsupported"] == 0
    assert scores["matched_gold_facts"] == 0
    bad = json.dumps(
        {"claims": [{"text": "Contradicts the evidence.", "chunk_ids": ["x"]}]}
    )
    assert score_proposals(bad, hits) == {
        "proposed": 1,
        "unsupported": 1,
        "citations": 1,
        "valid": 0,
        "malformed": 0,
    }
    assert score_proposals("garbled", hits)["malformed"] == 1
