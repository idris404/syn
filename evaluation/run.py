"""Evaluate the production passage and answer paths against a frozen public corpus."""

import argparse
import asyncio
import hashlib
import json
import os
import platform
import subprocess
import time
import uuid
from importlib.metadata import version
from pathlib import Path

import numpy as np
import torch

# The CLI runs in its own process. It never connects to a configured service index.
if __name__ == "__main__":
    os.environ["QDRANT_URL"] = ":memory:"
    os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://syn:syn@localhost/syn")
    os.environ.setdefault("NCBI_EMAIL", "offline@example.invalid")


from app.services import (
    grounding,
    qdrant_service,
    rag_service,
    retrieval,
    trial_service,
)  # noqa: E402
from app.config import settings  # noqa: E402
from evaluation.completion_cache import CompletionCache  # noqa: E402

DATA_ROOT = Path(__file__).parent
DATA = DATA_ROOT / "v1"
K = 5
BASELINE = "minilm-extractive-v1"


class SentenceBaseline:
    """Select one sentence with a fixed sentence-similarity guard, independent of evidence floor."""

    def __init__(self, encoder):
        self.encoder = encoder
        self.vectors = {}

    def answer(self, question, hits):
        options = [
            (sentence, h["chunk_id"]) for h in hits for sentence in grounding.units(h)
        ]
        missing = sorted({s for s, _ in options if s not in self.vectors})
        if missing:
            vectors = self.encoder.encode(missing, normalize_embeddings=True)
            self.vectors.update(zip(missing, vectors, strict=True))
        query = self.encoder.encode(question, normalize_embeddings=True)
        score, text, chunk_id = max(
            (float(np.dot(query, self.vectors[s])), s, i) for s, i in options
        )
        claims = (
            [{"text": text, "chunk_ids": [chunk_id]}]
            if score >= grounding.MIN_SCORE
            else []
        )
        return json.dumps({"claims": claims})


def score_retrieval(gold, hits):
    if not gold:
        return None
    ranked = [
        {
            idx
            for idx, ref in enumerate(gold)
            if h["document_id"] == ref["document_id"]
            and ref["text"] in grounding.units(h)
        }
        for h in hits
    ]
    docs = {ref["document_id"] for ref in gold}
    found_docs = docs.intersection(h["document_id"] for h in hits)
    first = next((i for i, labels in enumerate(ranked, 1) if labels), None)
    return {
        "document_recall_at_5": len(found_docs) / len(docs),
        "passage_recall_at_5": len(set().union(*ranked)) / len(gold),
        "mrr_at_5": 1 / first if first else 0,
    }


def score_claims(claims, context, expected):
    by_id = {h["chunk_id"]: h for h in context}
    ids = [i for c in claims for i in c["chunk_ids"]]
    supported = sum(
        bool(c["chunk_ids"])
        and all(
            i in by_id and c["text"] in grounding.units(by_id[i])
            for i in c["chunk_ids"]
        )
        for c in claims
    )
    matches = {
        idx
        for idx, ref in enumerate(expected)
        for c in claims
        if ref["text"] == c["text"]
        and any(
            by_id.get(i, {}).get("document_id") == ref["document_id"]
            for i in c["chunk_ids"]
        )
    }
    return {
        "citations": len(ids),
        "valid": sum(i in by_id for i in ids),
        "claims": len(claims),
        "unsupported": len(claims) - supported,
        "matched_gold_facts": len(matches),
    }


def score_proposals(raw, context):
    """Count invalid and unsupported proposals before the production guard drops them."""
    if raw is None:
        return {
            "proposed": 0,
            "unsupported": 0,
            "citations": 0,
            "valid": 0,
            "malformed": 0,
        }
    try:
        claims = json.loads(raw)["claims"]
        if not isinstance(claims, list):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        return {
            "proposed": 0,
            "unsupported": 0,
            "citations": 0,
            "valid": 0,
            "malformed": 1,
        }
    valid_ids = {h["chunk_id"] for h in context}
    ids = []
    unsupported = 0
    for claim in claims:
        proposed_ids = claim.get("chunk_ids") if isinstance(claim, dict) else None
        if isinstance(proposed_ids, list):
            ids.extend(proposed_ids)
        if not grounding.verify(json.dumps({"claims": [claim]}), context).claims:
            unsupported += 1
    return {
        "proposed": len(claims),
        "unsupported": unsupported,
        "citations": len(ids),
        "valid": sum(isinstance(i, str) and i in valid_ids for i in ids),
        "malformed": 0,
    }


def ratio(a, b):
    return a / b if b else None


def aggregate(rows):
    rankings = [r["retrieval"] for r in rows if r["retrieval"] is not None]
    scored = [r for r in rows if r["status"] != "generation_unavailable"]
    counts = {
        key: sum(r["counts"][key] for r in scored)
        for key in ("citations", "valid", "claims", "unsupported", "matched_gold_facts")
    }
    raw = {
        k: sum(r["proposal_counts"][k] for r in scored)
        for k in ("proposed", "unsupported", "citations", "valid", "malformed")
    }
    judge_records = [j for r in rows for j in r.get("judge", [])]
    judge_tokens = sum(j["tokens"] or 0 for j in judge_records)
    judge_latency_ms = sum(j["latency_ms"] for j in judge_records)
    gold_count = sum(len(r["expected"]) for r in scored)
    unanswerable = [r for r in scored if not r["expected"]]

    def correct(r):
        return r["status"] == (
            "answered" if r["expected"] else "insufficient_evidence"
        ) or (not r["expected"] and r["status"] == "unsupported_claims")

    return {
        "retrieval": {
            k: sum(row[k] for row in rankings) / len(rankings) for k in rankings[0]
        },
        "generation": {
            "scored_questions": len(scored),
            "judge_calls": len(judge_records),
            "judge_tokens": judge_tokens,
            "judge_latency_ms": judge_latency_ms,
            "judge_mean_latency_ms": ratio(judge_latency_ms, len(judge_records)),
            "raw_citation_validity": ratio(raw["valid"], raw["citations"]),
            "raw_unsupported_claim_rate": ratio(raw["unsupported"], raw["proposed"]),
            "malformed_completions": raw["malformed"],
            "unavailable": len(rows) - len(scored),
            "citation_validity": ratio(counts["valid"], counts["citations"]),
            "unsupported_claim_rate": ratio(counts["unsupported"], counts["claims"]),
            "refusal_correctness": ratio(sum(map(correct, scored)), len(scored)),
            "unanswerable_refusal_rate": ratio(
                sum(map(correct, unanswerable)), len(unanswerable)
            ),
            "gold_fact_recall": ratio(counts["matched_gold_facts"], gold_count),
            "rejected_before_return": sum(r["rejected_claims"] for r in scored),
            **counts,
        },
    }


async def evaluate(args):
    if settings.qdrant_url != ":memory:":
        raise ValueError("Evaluation requires a private in-memory index")
    torch.manual_seed(42)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    settings.embedding_model = (
        trial_service.BGE if args.encoder == "bge" else trial_service.MINILM
    )
    settings.embedding_revision = (
        trial_service.BGE_REVISION
        if args.encoder == "bge"
        else trial_service.MINILM_REVISION
    )
    settings.embedding_device = "cpu"
    settings.retrieval_strategy = args.retrieval
    settings.retrieval_candidates = args.candidates
    settings.rerank_enabled = args.rerank
    settings.evidence_floor = args.floor
    encoder = trial_service.get_embedding_model()
    baseline = SentenceBaseline(encoder)
    data = DATA_ROOT / args.version
    corpus = json.loads((data / "corpus.json").read_text())
    questions = json.loads((data / "questions.json").read_text())
    distractor_path = DATA_ROOT / "distractors" / "pubmed_abstracts.json"
    distractors = json.loads(distractor_path.read_text()) if args.distractors else []
    if len(distractors) != len({doc["pmid"] for doc in distractors}):
        raise ValueError("Duplicate distractor PMID")
    if {doc["pmid"] for doc in corpus} & {doc["pmid"] for doc in distractors}:
        raise ValueError("Distractor overlaps the gold corpus")
    corpus.extend(distractors)
    await qdrant_service.ensure_collections()
    for doc in corpus:
        record = {k: v for k, v in doc.items() if k != "sections"}
        await qdrant_service.upsert_paper(
            str(uuid.uuid5(uuid.NAMESPACE_URL, f"pmid:{doc['pmid']}")),
            encoder.encode(doc["title"]).tolist(),
            record,
            sections=doc["sections"],
        )
    model = BASELINE if args.generator == "extractive" else grounding.MODEL
    completion_cache = (
        CompletionCache(args.completion_cache) if args.completion_cache else None
    )
    rows = []
    for case in questions:
        q = case["question"]
        retrieval_start = time.perf_counter()
        context = await rag_service.retrieve(q, limit=K)
        retrieval_latency_ms = (time.perf_counter() - retrieval_start) * 1000
        allowed = grounding.eligible(context)
        logged = {"messages": None, "raw_completion": None, "completion_cached": False}
        judge_records = []

        async def capture(messages, model):
            logged["messages"] = messages
            if model == BASELINE:
                raw, tokens = baseline.answer(q, allowed), None
            else:
                cached = (
                    completion_cache.get(messages, model) if completion_cache else None
                )
                if cached is not None:
                    raw, tokens = cached["raw"], cached["tokens"]
                    logged["completion_cached"] = True
                else:
                    raw, tokens = await rag_service.complete(messages, model)
                    if completion_cache:
                        completion_cache.put(messages, model, raw, tokens)
            logged["raw_completion"] = raw
            return raw, tokens

        available = args.generator == "extractive" or bool(settings.groq_api_key)
        generation_start = time.perf_counter()
        if available:
            result = await rag_service.answer_question(
                q,
                context,
                model,
                completion=capture,
                judge=args.judge and args.generator == "groq",
                judge_records=judge_records,
                judge_completion=rag_service.complete,
            )
        else:
            result = grounding.Answer(status="generation_unavailable")
        generation_latency_ms = (time.perf_counter() - generation_start) * 1000
        rows.append(
            {
                **case,
                **logged,
                "retrieved": [
                    {
                        k: h[k]
                        for k in (
                            "chunk_id",
                            "document_id",
                            "section",
                            "score",
                            "text",
                            "dense_score",
                            "fusion_score",
                            "reranker_score",
                            "bm25_score",
                            "partial_start",
                            "partial_end",
                            "legacy",
                        )
                        if k in h
                    }
                    for h in context
                ],
                "answer": result.text,
                "claims": result.claims,
                "status": result.status,
                "retrieval_latency_ms": retrieval_latency_ms,
                "generation_latency_ms": generation_latency_ms,
                "rejected_claims": result.rejected,
                "judge": judge_records,
                "proposal_counts": score_proposals(logged["raw_completion"], allowed),
                "counts": score_claims(result.claims, allowed, case["expected"]),
                "retrieval": score_retrieval(case["expected"], context),
            }
        )
        if (
            args.request_pause
            and logged["raw_completion"]
            and not logged["completion_cached"]
        ):
            await asyncio.sleep(args.request_pause)
    await qdrant_service.get_qdrant_client().close()
    hashes = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in data.glob("*.json")
    }
    if args.distractors:
        hashes["pubmed_abstracts.json"] = hashlib.sha256(
            distractor_path.read_bytes()
        ).hexdigest()
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=data, capture_output=True, text=True
    )
    return {
        "corpus_version": args.version,
        "hashes": hashes,
        "git_revision": revision.stdout.strip() or None,
        "documents": len(corpus),
        "distractors": len(distractors),
        "questions": len(rows),
        "model": model,
        "temperature": grounding.TEMPERATURE if args.generator == "groq" else None,
        "judge_enabled": args.judge,
        "seed": 42,
        "encoder": settings.embedding_model,
        "encoder_revision": settings.embedding_revision,
        "device": "cpu",
        "top_k": K,
        "request_pause_s": args.request_pause,
        "completion_cache": str(args.completion_cache)
        if args.completion_cache
        else None,
        "cached_completions": sum(r["completion_cached"] for r in rows),
        "new_completions": sum(
            r["raw_completion"] is not None and not r["completion_cached"] for r in rows
        )
        if args.generator == "groq"
        else 0,
        "retrieval_strategy": args.retrieval,
        "retrieval_candidates": args.candidates,
        "reranker": settings.reranker_model if args.rerank else None,
        "reranker_revision": (
            settings.reranker_revision or retrieval.RERANKER_REVISION
            if args.rerank
            else None
        ),
        "score_kind": "reranker_sigmoid" if args.rerank else "dense_cosine",
        "minimum_score": settings.evidence_floor,
        "latency_ms": {
            "retrieval_mean": sum(r["retrieval_latency_ms"] for r in rows) / len(rows),
            "retrieval_p95": float(
                np.percentile([r["retrieval_latency_ms"] for r in rows], 95)
            ),
            "generation_mean": sum(r["generation_latency_ms"] for r in rows)
            / len(rows),
        },
        "python": platform.python_version(),
        "packages": {
            p: version(p)
            for p in (
                "sentence-transformers",
                "transformers",
                "torch",
                "numpy",
                "qdrant-client",
                "groq",
            )
        },
        **aggregate(rows),
        "cases": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--judge", action="store_true")
    parser.add_argument("--distractors", action="store_true")
    parser.add_argument("--retrieval", choices=["dense", "hybrid"], default="dense")
    parser.add_argument("--rerank", action="store_true")
    parser.add_argument("--encoder", choices=["minilm", "bge"], default="minilm")
    parser.add_argument("--candidates", type=int, default=30)
    parser.add_argument("--floor", type=float, default=0.40)
    parser.add_argument("--request-pause", type=float, default=0.0)
    parser.add_argument("--completion-cache", type=Path)
    parser.add_argument("--version", choices=["v1", "v2"], default="v1")
    parser.add_argument(
        "--generator", choices=["extractive", "groq"], default="extractive"
    )
    parser.add_argument("--out", type=Path, default=Path("eval-results"))
    args = parser.parse_args()
    if not 0 <= args.floor <= 1 or args.request_pause < 0 or args.candidates < K:
        parser.error("floor must be 0..1, pause nonnegative, candidates at least 5")
    report = asyncio.run(evaluate(args))
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / (
        (args.generator if args.version == "v1" else f"{args.version}-{args.generator}")
        + ("-judged" if args.judge else "")
        + ("-distractors" if args.distractors else "")
        + ("-hybrid" if args.retrieval == "hybrid" else "")
        + ("-rerank" if args.rerank else "")
        + ("-bge" if args.encoder == "bge" else "")
        + (f"-floor-{args.floor:.2f}" if args.floor != 0.40 else "")
    )
    path.with_suffix(".json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    lines = [
        "# SYN evaluation",
        "",
        f"Model `{report['model']}` · {report['questions']} questions · "
        f"{report['documents']} records · corpus {args.version}",
        "",
    ]
    for group in ("retrieval", "generation"):
        lines.extend([f"## {group.title()}", "", "| Metric | Value |", "|---|---:|"])
        for name, value in report[group].items():
            formatted = (
                "unmeasured"
                if value is None
                else f"{value:.4f}"
                if isinstance(value, float)
                else str(value)
            )
            lines.append(f"| {name} | {formatted} |")
        lines.append("")
    lines.extend(
        ["## Latency per question (ms)", "", "| Metric | Value |", "|---|---:|"]
    )
    for name, value in report["latency_ms"].items():
        lines.append(f"| {name} | {value:.3f} |")
    lines.append("")
    lines.extend(
        [
            "## Cases",
            "",
            "| Case | Question | Status | Expected facts found |",
            "|---|---|---|---:|",
        ]
    )
    for row in report["cases"]:
        lines.append(
            f"| {row['id']} | {row['question']} | {row['status']} | "
            f"{row['counts']['matched_gold_facts']}/{len(row['expected'])} |"
        )
    path.with_suffix(".md").write_text("\n".join(lines) + "\n")
    print(path.with_suffix(".md"))
    if report["generation"]["unavailable"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
