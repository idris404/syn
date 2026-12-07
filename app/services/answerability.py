"""Check answer relevance and opposing evidence after citation validation."""

import json
import time

from app.services import grounding, telemetry

JUDGE_PROMPT = """You are checking a biomedical research answer against retrieved passages.
Return JSON with exactly {"answers_question": true|false, "opposing": [{"chunk_id": "...", "text": "..."}]}.
Answer true only if the cited claim supplies the specific fact requested by the question.
A related study description, population, or protocol does not answer a missing outcome.
For opposing, include a complete verbatim sentence from a different passage only when it
reports a conflicting result for the same intervention and outcome. Otherwise use [].
Never infer facts absent from the passages. Be conservative."""


def judge_messages(question, claim, passages):
    return [
        {"role": "system", "content": JUDGE_PROMPT},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "question": question,
                    "claim": claim,
                    "passages": [
                        {
                            "chunk_id": p["chunk_id"],
                            "text": p["text"],
                            "document_id": p["document_id"],
                        }
                        for p in passages
                    ],
                },
                ensure_ascii=False,
            ),
        },
    ]


def checked_decision(raw, claim, passages):
    try:
        data = json.loads(raw)
        if type(data.get("answers_question")) is not bool or not isinstance(
            data.get("opposing"), list
        ):
            raise ValueError
        by_id = {p["chunk_id"]: p for p in passages}
        opposing = []
        for item in data["opposing"]:
            if not isinstance(item, dict):
                raise ValueError
            identifier, text = item.get("chunk_id"), item.get("text")
            if identifier not in by_id or text not in grounding.units(
                by_id[identifier]
            ):
                raise ValueError
            if identifier not in claim["chunk_ids"] and text != claim["text"]:
                opposing.append({"text": text, "chunk_ids": [identifier]})
        return data["answers_question"], opposing
    except (ValueError, KeyError, TypeError):
        return False, []


async def check_answer(question, answer, passages, model, complete):
    accepted = []
    records = []
    for claim in answer.claims:
        messages = judge_messages(question, claim, passages)
        telemetry.prompt_event(messages, model)
        start = time.perf_counter()
        try:
            raw, tokens = await complete(messages, model)
            valid, opposing = checked_decision(raw, claim, passages)
        except Exception as exc:
            telemetry.event("judge.error", error=type(exc).__name__)
            raw, tokens, valid, opposing = None, None, False, []
        latency_ms = round((time.perf_counter() - start) * 1000, 3)
        telemetry.event(
            "judge.decision",
            accepted=valid,
            opposing=len(opposing),
            latency_ms=latency_ms,
            tokens=tokens,
            model=model,
        )
        records.append(
            {
                "messages": messages,
                "raw": raw,
                "accepted": valid,
                "opposing": opposing,
                "latency_ms": latency_ms,
                "tokens": tokens,
            }
        )
        if valid:
            accepted.append(claim)
            for other in opposing:
                if other not in accepted:
                    accepted.append(other)
    answer.claims = accepted
    answer.status = "answered" if accepted else "insufficient_evidence"
    return answer, records
