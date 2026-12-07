"""Reapply the current answer check to saved live completions without API calls."""

import argparse
import asyncio
import json
from pathlib import Path

from app.services import answerability, grounding
from evaluation.run import aggregate, score_claims


async def replay(source: Path, destination: Path):
    report = json.loads(source.read_text())
    for case in report["cases"]:
        if not case.get("raw_completion") or not case.get("judge"):
            continue
        passages = grounding.eligible(case["retrieved"])
        answer = grounding.verify(case["raw_completion"], passages)
        responses = iter((entry["raw"], entry["tokens"]) for entry in case["judge"])

        async def saved_completion(messages, model):
            return next(responses)

        answer, _ = await answerability.check_answer(
            case["question"], answer, passages, report["model"], saved_completion
        )
        case.update(answer=answer.text, claims=answer.claims, status=answer.status)
        case["counts"] = score_claims(answer.claims, passages, case["expected"])
    report.update(aggregate(report["cases"]))
    report["replay_of"] = source.name
    report["replay_note"] = (
        "Saved live responses with the current deterministic post-check."
    )
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    asyncio.run(replay(args.source, args.destination))


if __name__ == "__main__":
    main()
