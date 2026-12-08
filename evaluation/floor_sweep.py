"""Replay saved offline retrieved passages under alternative evidence floors."""

import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://syn:syn@localhost/syn")
os.environ.setdefault("NCBI_EMAIL", "offline@example.invalid")

import torch  # noqa: E402

from app.config import settings  # noqa: E402
from app.services import grounding, trial_service  # noqa: E402
from evaluation.run import SentenceBaseline  # noqa: E402


def sweep(report, floors, encoder):
    if report["model"] != "minilm-extractive-v1" or not report["reranker"]:
        raise ValueError("Floor sweep requires an offline reranker report")
    baseline = SentenceBaseline(encoder)
    outcomes = []
    for floor in floors:
        settings.evidence_floor = floor
        correct_refusals = wrong_refusals = 0
        cases = []
        for case in report["cases"]:
            allowed = grounding.eligible(case["retrieved"])
            answer = (
                grounding.verify(baseline.answer(case["question"], allowed), allowed)
                if allowed
                else grounding.Answer()
            )
            refusal = answer.status in ("insufficient_evidence", "unsupported_claims")
            correct_refusals += refusal and not case["expected"]
            wrong_refusals += refusal and bool(case["expected"])
            cases.append({"id": case["id"], "status": answer.status})
        outcomes.append(
            {
                "floor": floor,
                "correct_refusals": int(correct_refusals),
                "unanswerable": sum(not c["expected"] for c in report["cases"]),
                "wrong_refusals": int(wrong_refusals),
                "answerable": sum(bool(c["expected"]) for c in report["cases"]),
                "cases": cases,
            }
        )
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    parser.add_argument("--floors", default="0.20,0.40,0.60,0.80")
    args = parser.parse_args()
    floors = [float(value) for value in args.floors.split(",")]
    torch.manual_seed(42)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    settings.embedding_device = "cpu"
    encoders = {}
    for path in args.reports:
        report = json.loads(path.read_text())
        name = report["encoder"]
        if name not in encoders:
            settings.embedding_model = name
            settings.embedding_revision = report["encoder_revision"]
            trial_service.get_embedding_model.cache_clear()
            encoders[name] = trial_service.get_embedding_model()
        encoder = encoders[name]
        results = sweep(report, floors, encoder)
        reference = next(
            (r for r in results if r["floor"] == report["minimum_score"]), None
        )
        if reference and any(
            before["status"] != after["status"]
            for before, after in zip(report["cases"], reference["cases"], strict=True)
        ):
            raise ValueError(f"Replay diverged from saved run: {path}")
        output = path.with_name(path.stem + "-floor-sweep.json")
        output.write_text(
            json.dumps({"source": str(path), "floors": results}, indent=2) + "\n"
        )
        print(output)


if __name__ == "__main__":
    main()
