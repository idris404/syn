"""Opt-in smoke test for a fresh local stack with all outbound publishers disabled."""

import os
import time

import fitz
import httpx
import pytest

from app.services import grounding


@pytest.mark.skipif(
    not os.getenv("SYN_SMOKE_URL"), reason="requires a disposable running SYN stack"
)
def test_real_ingestion_search_and_report():
    with httpx.Client(base_url=os.environ["SYN_SMOKE_URL"], timeout=180) as client:

        def post(path, **kwargs):
            response = client.post(path, **kwargs)
            response.raise_for_status()
            return response.json()

        assert client.get("/health").json()["status"] == "ok"
        assert (
            post("/rag/query", json={"question": "What was measured?", "sources": []})[
                "status"
            ]
            == "insufficient_evidence"
        )
        with fitz.open() as pdf:
            for _ in range(3):
                page = pdf.new_page()
                page.insert_text(
                    (32, 50), "Methods\nParticipants completed walking assessments."
                )
            pdf[-1].insert_text(
                (32, 100), "Results\nFollow-up lasted precisely seventeen weeks."
            )
            upload = post(
                "/ingest/pdf",
                files={"file": ("sample.pdf", pdf.tobytes(), "application/pdf")},
            )
        assert upload["chunks_created"] == 4
        answer = post(
            "/rag/query",
            json={
                "question": "How many weeks did follow-up last?",
                "sources": ["papers"],
            },
        )
        assert answer["status"] == "generation_unavailable"
        assert any(
            h["page"] == 2
            and h["section"] == "results"
            and "seventeen" in h["text"]
            and h["chunk_id"]
            for h in answer["sources_used"]
        )
        trial_id = "NCT00000620"
        params = {"query": trial_id, "max_results": 1}
        existing = client.get(f"/trials/{trial_id}").status_code == 200
        first = post("/ingest/trials", params=params)
        assert (
            first["updated" if existing else "inserted"] == 1 and first["errors"] == 0
        ), first
        repeat = post("/ingest/trials", params=params)
        assert repeat["updated"] == 1 and repeat["errors"] == 0, repeat
        results = client.get("/trials/search", params={"q": "ACCORD diabetes"}).json()[
            "results"
        ]
        assert [r["nct_id"] for r in results] == [trial_id]
        run = post(
            "/agents/run",
            json={"targets": [{"source": "clinicaltrials", "query": trial_id}]},
        )
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            response = client.get(f"/agents/runs/{run['run_id']}")
            if response.is_success and response.json().get("status") == "done":
                break
            time.sleep(0.5)
        else:
            pytest.fail("Graph did not finish")
        state = response.json()
        assert state["raw_results"][0]["hits"]
        assert state["key_findings"] == []
        hits = state["raw_results"][0]["hits"]
        expected = (
            "Answer generation is unavailable."
            if grounding.eligible(hits)
            else grounding.REFUSAL
        )
        assert state["report_body"] == expected
