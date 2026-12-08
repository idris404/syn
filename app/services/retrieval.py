"""Deterministic lexical ranking, rank fusion, and passage reranking."""

import math
import re
from collections import Counter
from functools import lru_cache

import numpy as np
import torch
from sentence_transformers import CrossEncoder

from app.config import settings

RERANKER = "cross-encoder/ms-marco-MiniLM-L-6-v2"
RERANKER_REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
RRF_K = 60
_WORDS = re.compile(r"[\w]+", re.UNICODE)


def terms(text):
    return _WORDS.findall(text.casefold())


def bm25(query, passages, limit=30):
    """Score all indexed passages, retaining stable IDs for ties."""
    tokens = [terms(f"{h.get('title') or ''} {h.get('text') or ''}") for h in passages]
    query_terms = set(terms(query))
    if not tokens or not query_terms:
        return []
    lengths = [len(t) for t in tokens]
    average_length = sum(lengths) / len(lengths)
    document_frequency = Counter(term for words in tokens for term in set(words))
    ranked = []
    for hit, words, length in zip(passages, tokens, lengths, strict=True):
        counts = Counter(words)
        score = 0.0
        for term in query_terms & counts.keys():
            frequency = counts[term]
            idf = math.log(
                1
                + (len(tokens) - document_frequency[term] + 0.5)
                / (document_frequency[term] + 0.5)
            )
            score += (
                idf
                * frequency
                * 2.5
                / (frequency + 1.5 * (0.25 + 0.75 * length / average_length))
            )
        if score > 0:
            ranked.append({**hit, "bm25_score": score})
    ranked.sort(key=lambda h: (-h["bm25_score"], h["chunk_id"]))
    return ranked[:limit]


def rrf(dense, lexical, limit=30):
    by_id = {}
    scores = Counter()
    for ranking in (dense, lexical):
        for rank, hit in enumerate(ranking, 1):
            key = hit["chunk_id"]
            by_id.setdefault(key, hit)
            by_id[key].update(hit)
            scores[key] += 1 / (RRF_K + rank)
    fused = [{**hit, "fusion_score": scores[key]} for key, hit in by_id.items()]
    fused.sort(key=lambda h: (-h["fusion_score"], h["chunk_id"]))
    return fused[:limit]


def cosine(query_vector, passage_vector):
    a = np.asarray(query_vector, dtype=np.float32)
    b = np.asarray(passage_vector, dtype=np.float32)
    denominator = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / denominator) if denominator else 0.0


@lru_cache(maxsize=1)
def get_reranker():
    return CrossEncoder(
        settings.reranker_model,
        revision=settings.reranker_revision
        or (RERANKER_REVISION if settings.reranker_model == RERANKER else None),
        device=settings.embedding_device or "cpu",
        default_activation_function=torch.nn.Sigmoid(),
    )


def rerank(query, candidates, limit=5):
    if not candidates:
        return []
    model = get_reranker()
    pairs = [(query, f"{h.get('title') or ''} | {h['text']}") for h in candidates]
    scores = model.predict(pairs, batch_size=16, show_progress_bar=False)
    ranked = [
        {
            **hit,
            "dense_score": hit.get("score"),
            "score": float(score),
            "reranker_score": float(score),
        }
        for hit, score in zip(candidates, scores, strict=True)
    ]
    ranked.sort(key=lambda h: (-h["reranker_score"], h["chunk_id"]))
    return ranked[:limit]
