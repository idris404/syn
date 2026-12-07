import asyncio
import json
from app.services import answerability, grounding, rag_service


def test_judge_rejects_related_but_nonanswering_claim(monkeypatch):
    monkeypatch.setattr(rag_service.settings, "groq_api_key", "test")
    passage = {
        "chunk_id": "a",
        "document_id": "study:1",
        "score": 0.8,
        "text": "The study enrolled 20 participants.",
    }

    async def generate(messages, model):
        return json.dumps(
            {"claims": [{"text": passage["text"], "chunk_ids": ["a"]}]}
        ), 10

    async def judge(messages, model):
        return '{"answers_question": false, "opposing": []}', 5

    records = []
    result = asyncio.run(
        rag_service.answer_question(
            "What was the survival rate?",
            [passage],
            completion=generate,
            judge=True,
            judge_completion=judge,
            judge_records=records,
        )
    )
    assert result.status == "insufficient_evidence" and result.claims == []
    assert len(records) == 1 and records[0]["tokens"] == 5


def test_conflicting_passage_is_quoted_with_its_own_citation():
    a = {
        "chunk_id": "a",
        "document_id": "study:1",
        "score": 0.8,
        "text": "The walking program improved six-minute walk distance by 40 metres.",
    }
    b = {
        "chunk_id": "b",
        "document_id": "study:2",
        "score": 0.7,
        "text": "The walking program reduced six-minute walk distance by 20 metres.",
    }
    claim = {"text": a["text"], "chunk_ids": ["a"]}
    raw = json.dumps(
        {"answers_question": True, "opposing": [{"chunk_id": "b", "text": b["text"]}]}
    )
    assert answerability.checked_decision(raw, claim, [a, b]) == (
        True,
        [{"text": b["text"], "chunk_ids": ["b"]}],
    )

    async def judge(messages, model):
        return raw, 6

    answer = grounding.Answer(claims=[claim], status="answered")
    checked, records = asyncio.run(
        answerability.check_answer(
            "How did distance change?", answer, [a, b], "test", judge
        )
    )
    assert len(checked.claims) == 2 and "[b]" in checked.text
    assert records[0]["opposing"][0]["chunk_ids"] == ["b"]


def test_both_v2_conflict_questions_show_both_citations(monkeypatch):
    from pathlib import Path

    corpus = json.loads(
        (Path(__file__).parents[1] / "evaluation/v2/corpus.json").read_text()
    )
    cases = json.loads(
        (Path(__file__).parents[1] / "evaluation/v2/questions.json").read_text()
    )[-10:-8]
    passages = [
        {
            "chunk_id": item["pmid"],
            "document_id": "pmid:" + item["pmid"],
            "score": 0.8,
            "text": item["sections"][0][1],
        }
        for item in corpus[-2:]
    ]
    monkeypatch.setattr(rag_service.settings, "groq_api_key", "test")

    async def generate(messages, model):
        return json.dumps(
            {
                "claims": [
                    {
                        "text": passages[0]["text"],
                        "chunk_ids": [passages[0]["chunk_id"]],
                    }
                ]
            }
        ), 10

    async def judge(messages, model):
        return json.dumps(
            {
                "answers_question": True,
                "opposing": [
                    {"chunk_id": passages[1]["chunk_id"], "text": passages[1]["text"]}
                ],
            }
        ), 6

    for case in cases:
        answer = asyncio.run(
            rag_service.answer_question(
                case["question"],
                passages,
                completion=generate,
                judge=True,
                judge_completion=judge,
            )
        )
        assert answer.status == "answered"
        assert {i for claim in answer.claims for i in claim["chunk_ids"]} == {
            passages[0]["chunk_id"],
            passages[1]["chunk_id"],
        }


def test_conflict_pair_passes_when_each_side_alone_is_incomplete():
    a = {
        "chunk_id": "a",
        "document_id": "study:1",
        "score": 0.8,
        "text": "The walking program improved distance by 40 metres.",
    }
    b = {
        "chunk_id": "b",
        "document_id": "study:2",
        "score": 0.8,
        "text": "The walking program reduced distance by 20 metres.",
    }
    claim = {"text": a["text"], "chunk_ids": ["a"]}

    async def judge(messages, model):
        return json.dumps(
            {
                "answers_question": False,
                "opposing": [{"chunk_id": "b", "text": b["text"]}],
            }
        ), 7

    answer = grounding.Answer(claims=[claim], status="answered")
    result, _ = asyncio.run(
        answerability.check_answer(
            "Do both reports agree?", answer, [a, b], "test", judge
        )
    )
    assert result.status == "answered" and len(result.claims) == 2
