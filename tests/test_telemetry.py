import asyncio
import json

import pytest
from app.services import telemetry


def test_node_timings_correlate_events_and_reset_after_failure(monkeypatch):
    entries = []
    monkeypatch.setattr(
        telemetry.logger, "info", lambda _, raw: entries.append(json.loads(raw))
    )

    async def failing(state):
        telemetry.prompt_event([{"content": "private text"}], "test-model")
        raise ValueError("unavailable")

    with pytest.raises(ValueError):
        asyncio.run(telemetry.timed_node("analyzer", failing)({"run_id": "run-1"}))
    assert {e["trace_id"] for e in entries} == {"run-1"}
    assert entries[0]["model"] == "test-model" and entries[0]["prompt_chars"] == 12
    assert entries[1]["status"] == "error" and entries[1]["latency_ms"] >= 0
    assert "private text" not in str(entries)
    assert telemetry.trace_id.get() is None
