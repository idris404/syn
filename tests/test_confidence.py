import asyncio

from app.services import grounding, rag_service


def test_low_scores_and_empty_questions_skip_provider(monkeypatch):
    monkeypatch.setattr(rag_service.settings, "groq_api_key", "test")
    hit = {
        "text": "Trial enrollment was 10.",
        "score": 0.1,
        "chunk_id": "c",
        "document_id": "d",
    }
    assert (
        asyncio.run(rag_service.answer_question("Enrollment?", [hit])).status
        == "insufficient_evidence"
    )
    assert asyncio.run(rag_service.retrieve("  ")) == []


def test_confidence_counts_distinct_supporting_documents_for_weakest_claim():
    claim = {"text": "Follow-up lasted one year.", "chunk_ids": ["one"]}
    base = {
        "text": claim["text"],
        "score": 0.65,
        "chunk_id": "one",
        "document_id": "d1",
    }
    hits = [
        base,
        {**base, "chunk_id": "two"},
        {**base, "document_id": "d2", "text": "No follow-up."},
    ]
    assert grounding.evidence_summary([claim], hits)["level"] == "single_source"
    hits.append({**base, "document_id": "d3", "score": 0.8})
    evidence = grounding.evidence_summary([claim], hits)
    assert evidence["level"] == "corroborated"
    assert evidence["claims"][0] == {
        "supporting_documents": ["d1", "d3"],
        "document_count": 2,
        "best_score": 0.8,
    }
    assert grounding.evidence_summary([], hits)["level"] == "none"
