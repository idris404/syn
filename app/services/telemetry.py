"""Correlate structured evidence and timing events without logging source text."""

import json
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps

from loguru import logger

trace_id = ContextVar("syn_trace_id", default=None)


def event(name, **fields):
    logger.info("{}", json.dumps({"event": name, "trace_id": trace_id.get(), **fields}))


@contextmanager
def span(name, identifier=None, **fields):
    token = trace_id.set(identifier or trace_id.get() or str(uuid.uuid4()))
    start = time.perf_counter()
    status = "ok"
    try:
        yield
    except BaseException:
        status = "error"
        raise
    finally:
        try:
            event(
                name,
                latency_ms=round((time.perf_counter() - start) * 1000, 3),
                status=status,
                **fields,
            )
        finally:
            trace_id.reset(token)


def timed_node(name, function):
    @wraps(function)
    async def wrapped(state):
        with span("graph.node", state.get("run_id"), node=name):
            return await function(state)

    return wrapped


def prompt_event(messages, model):
    event(
        "llm.prompt", model=model, prompt_chars=sum(len(m["content"]) for m in messages)
    )
