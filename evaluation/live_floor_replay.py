"""Reapply evidence floors to saved live completions without another model call."""

import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://syn:syn@localhost/syn")
os.environ.setdefault("NCBI_EMAIL", "offline@example.invalid")

from app.config import settings  # noqa: E402
from app.services import grounding  # noqa: E402


def replay(report, floors):
    if not report["reranker"] or report["model"] == "minilm-extractive-v1":
        raise ValueError("Live reranker report required")
    output = []
    original_floor = settings.evidence_floor
    try:
        for floor in floors:
            if floor < report["minimum_score"]:
                raise ValueError("Lower floors need new model completions")
            settings.evidence_floor = floor
            cases = []
            for case in report["cases"]:
                if case["status"] == "generation_unavailable":
                    status = "generation_unavailable"
                else:
                    allowed = grounding.eligible(case["retrieved"])
                    raw = case["raw_completion"]
                    if raw is None and allowed:
                        raise ValueError(f"Missing completion for {case['id']}")
                    status = (
                        grounding.verify(raw, allowed).status
                        if raw is not None and allowed
                        else "insufficient_evidence"
                    )
                cases.append({"id": case["id"], "status": status})
            answerable = [
                (saved, result)
                for saved, result in zip(report["cases"], cases, strict=True)
                if saved["expected"] and result["status"] != "generation_unavailable"
            ]
            unanswerable = [
                (saved, result)
                for saved, result in zip(report["cases"], cases, strict=True)
                if not saved["expected"]
                and result["status"] != "generation_unavailable"
            ]
            refusals = {"insufficient_evidence", "unsupported_claims"}
            output.append(
                {
                    "floor": floor,
                    "correct_refusals": sum(
                        r["status"] in refusals for _, r in unanswerable
                    ),
                    "unanswerable": len(unanswerable),
                    "wrong_refusals": sum(
                        r["status"] in refusals for _, r in answerable
                    ),
                    "answerable": len(answerable),
                    "unavailable": len(cases) - len(answerable) - len(unanswerable),
                    "cases": cases,
                }
            )
    finally:
        settings.evidence_floor = original_floor
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    parser.add_argument("--floors", default="0.40,0.60,0.80,0.90")
    args = parser.parse_args()
    floors = [float(value) for value in args.floors.split(",")]
    for path in args.reports:
        report = json.loads(path.read_text())
        results = replay(report, floors)
        reference = next(
            (r for r in results if r["floor"] == report["minimum_score"]), None
        )
        if reference and any(
            saved["status"] != result["status"]
            for saved, result in zip(report["cases"], reference["cases"], strict=True)
        ):
            raise ValueError(f"Replay diverged from saved run: {path}")
        output = path.with_name(path.stem + "-live-floor-replay.json")
        output.write_text(
            json.dumps({"source": str(path), "floors": results}, indent=2) + "\n"
        )
        print(output)


if __name__ == "__main__":
    main()
