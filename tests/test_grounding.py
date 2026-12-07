import asyncio
import json

from agents.analyzer import analyzer_node
from agents.writer import writer_node
from app.services import grounding, rag_service


def test_each_claim_must_match_each_cited_passage_in_full():
    context = [
        {
            "chunk_id": "a",
            "text": "Benefit was not observed. Follow-up lasted 12 months.",
        },
        {"chunk_id": "b", "text": "Follow-up lasted 12 months."},
    ]
    claims = [
        {"text": t, "chunk_ids": ids}
        for t, ids in [
            ("Benefit was observed.", ["a"]),
            ("Benefit was not observed.", ["z"]),
            ("Follow-up lasted 12 months.", ["a", "b"]),
            ("Benefit was not observed.", ["a", "b"]),
            ("Follow-up lasted 2 months.", ["b"]),
            ("Benefit was not observed.", []),
        ]
    ]
    answer = grounding.verify(json.dumps({"claims": claims}), context)
    assert answer.rejected == 5
    assert answer.text == "Follow-up lasted 12 months. [a] [b]"


def test_invalid_output_and_partial_sentences_fail_closed():
    hit = {
        "chunk_id": "a",
        "text": "seemed effective. Complete sentence. A partial",
        "partial_start": True,
        "partial_end": True,
    }
    assert grounding.units(hit) == ["Complete sentence."]
    for malformed in ("null", "[]", "{}", '{"claims":1}', "unstructured"):
        assert grounding.verify(malformed, [hit]).status == "invalid_output"


def test_report_cannot_add_prose_after_validation(monkeypatch):
    context = [
        {
            "text": "Enrollment was 45.",
            "chunk_id": "a",
            "section": "Registry",
            "document_id": "nct_id:1",
            "score": 0.8,
        }
    ]

    async def complete(messages, model):
        if "answers_question" in messages[0]["content"]:
            return '{"answers_question": true, "opposing": []}', 3
        return '{"claims":[{"text":"Enrollment was 45.","chunk_ids":["a"]}]}', 10

    monkeypatch.setattr(rag_service.settings, "groq_api_key", "test")
    monkeypatch.setattr(rag_service, "complete", complete)
    state = {"raw_results": [{"query": "Enrollment?", "hits": context}]}
    state.update(asyncio.run(analyzer_node(state)))
    body = asyncio.run(writer_node(state))["report_body"]
    assert "Enrollment was 45. [a]" in body and "nct_id:1" in body
    state = {"raw_results": [{"query": "Enrollment?", "hits": []}]}
    state.update(asyncio.run(analyzer_node(state)))
    assert asyncio.run(writer_node(state))["report_body"] == grounding.REFUSAL


def test_report_preserves_retrieval_failure():
    state = {
        "raw_results": [
            {
                "query": "Enrollment?",
                "source": "pubmed",
                "hits": [],
                "error": "connection failed",
            }
        ]
    }
    state.update(asyncio.run(analyzer_node(state)))
    assert asyncio.run(writer_node(state))["report_body"] == "Retrieval is unavailable."


def test_discord_fields_keep_claim_and_citation_together(monkeypatch):
    from agents import publisher

    posted = []

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, json):
            posted.append(json)
            return type("Response", (), {"status_code": 204})()

    monkeypatch.setattr(
        publisher.settings, "discord_webhook_url", "https://example.invalid"
    )
    monkeypatch.setattr(publisher.httpx, "AsyncClient", lambda **kwargs: Client())
    findings = [
        {"finding": "A checked result.", "evidence": "[abc]"},
        {"finding": "a" * 1024, "evidence": "[long]"},
    ]
    asyncio.run(publisher._send_discord({"key_findings": findings}, None))
    assert posted[0]["embeds"][0]["fields"][0]["value"] == "• A checked result. [abc]"
