import asyncio
import uuid
from types import SimpleNamespace

import numpy as np
from qdrant_client import AsyncQdrantClient, models

from app.services import (
    grounding,
    qdrant_service,
    rag_service,
    retrieval,
    trial_service,
)


def hit(identifier, text, score=0.5):
    return {
        "chunk_id": identifier,
        "document_id": f"pmid:{identifier}",
        "pmid": identifier,
        "source": "pubmed",
        "title": "Study",
        "section": "abstract",
        "text": text,
        "score": score,
    }


def test_bm25_and_rrf_recover_lexical_passage():
    dense = [
        hit("dense", "Unrelated outcome.", 0.9),
        hit("target", "Rare enzyme improved.", 0.4),
    ]
    lexical = retrieval.bm25("rare enzyme", dense)
    assert lexical[0]["chunk_id"] == "target"
    fused = retrieval.rrf(dense, lexical)
    assert fused[0]["chunk_id"] == "target"
    assert fused[0]["fusion_score"] > fused[1]["fusion_score"]


def test_reranker_scores_are_used_for_order_and_evidence_floor(monkeypatch):
    model = SimpleNamespace(predict=lambda pairs, **kwargs: np.array([0.2, 0.8]))
    monkeypatch.setattr(retrieval, "get_reranker", lambda: model)
    ranked = retrieval.rerank("outcome?", [hit("a", "First."), hit("b", "Second.")])
    assert [h["chunk_id"] for h in ranked] == ["b", "a"]
    assert ranked[0]["score"] == ranked[0]["reranker_score"] == 0.8
    assert ranked[0]["dense_score"] == 0.5
    monkeypatch.setattr(rag_service.settings, "evidence_floor", 0.7)
    assert grounding.eligible(ranked) == [ranked[0]]


def test_hybrid_retrieval_includes_lexical_only_candidate(monkeypatch):
    async def exercise():
        monkeypatch.setattr(rag_service.settings, "retrieval_strategy", "hybrid")
        monkeypatch.setattr(rag_service.settings, "rerank_enabled", False)
        monkeypatch.setattr(rag_service.settings, "retrieval_candidates", 30)
        monkeypatch.setattr(
            rag_service,
            "get_embedding_model",
            lambda: SimpleNamespace(encode=lambda q: np.array([1.0, 0.0])),
        )

        async def dense(**kwargs):
            return [hit("dense", "Unrelated outcome.", 0.9)]

        async def scan(**kwargs):
            return [
                (hit("dense", "Unrelated outcome."), [1.0, 0.0]),
                (hit("target", "Rare enzyme improved."), [0.5, 0.866]),
            ]

        monkeypatch.setattr(rag_service.qdrant_service, "search_papers", dense)
        monkeypatch.setattr(rag_service.qdrant_service, "scan_passages", scan)
        results = await rag_service.retrieve("rare enzyme", sources=["pubmed"])
        target = next(h for h in results if h["chunk_id"] == "target")
        assert target["score"] > 0.4

    asyncio.run(exercise())


def test_bge_query_prefix_and_index_filter(monkeypatch):
    monkeypatch.setattr(rag_service.settings, "embedding_model", trial_service.BGE)
    seen = []
    monkeypatch.setattr(
        rag_service,
        "get_embedding_model",
        lambda: SimpleNamespace(
            encode=lambda q: seen.append(q) or np.array([1.0, 0.0])
        ),
    )

    async def dense(**kwargs):
        return []

    monkeypatch.setattr(rag_service.qdrant_service, "search_papers", dense)
    asyncio.run(rag_service.retrieve("walking speed", sources=["pubmed"]))
    assert seen == [trial_service.BGE_QUERY_PREFIX + "walking speed"]
    query_filter = qdrant_service._search_filter("document")
    assert any(
        condition.key == "embedding_model"
        and condition.match.value == trial_service.BGE
        for condition in query_filter.must
    )


def test_shared_query_encoder_prefixes_bge(monkeypatch):
    seen = []
    monkeypatch.setattr(trial_service.settings, "embedding_model", trial_service.BGE)
    monkeypatch.setattr(
        trial_service,
        "get_embedding_model",
        lambda: SimpleNamespace(
            encode=lambda value: seen.append(value) or np.array([1.0, 0.0])
        ),
    )
    assert trial_service.encode_query("walking speed") == [1.0, 0.0]
    assert seen == [trial_service.BGE_QUERY_PREFIX + "walking speed"]


def test_rerank_receives_thirty_candidates_and_returns_five(monkeypatch):
    monkeypatch.setattr(rag_service.settings, "retrieval_strategy", "dense")
    monkeypatch.setattr(rag_service.settings, "rerank_enabled", True)
    monkeypatch.setattr(rag_service.settings, "retrieval_candidates", 30)
    monkeypatch.setattr(
        rag_service,
        "get_embedding_model",
        lambda: SimpleNamespace(encode=lambda q: np.array([1.0, 0.0])),
    )
    calls = []

    async def dense(**kwargs):
        calls.append(kwargs["limit"])
        return [hit(str(i), f"Finding {i}.", 1 - i / 100) for i in range(40)]

    def rerank(query, candidates, limit):
        assert len(candidates) == 30
        assert limit == 5
        return candidates[:limit]

    monkeypatch.setattr(rag_service.qdrant_service, "search_papers", dense)
    monkeypatch.setattr(rag_service.retrieval, "rerank", rerank)
    results = asyncio.run(rag_service.retrieve("finding", sources=["pubmed"]))
    assert calls == [30]
    assert len(results) == 5


def test_reranker_failure_falls_back_to_dense_evidence(monkeypatch):
    monkeypatch.setattr(rag_service.settings, "retrieval_strategy", "dense")
    monkeypatch.setattr(rag_service.settings, "rerank_enabled", True)
    monkeypatch.setattr(
        rag_service,
        "get_embedding_model",
        lambda: SimpleNamespace(encode=lambda q: np.array([1.0, 0.0])),
    )

    async def dense(**kwargs):
        return [hit("source", "Measured benefit.", 0.8)]

    def failed(*args, **kwargs):
        raise OSError("model unavailable")

    monkeypatch.setattr(rag_service.qdrant_service, "search_papers", dense)
    monkeypatch.setattr(rag_service.retrieval, "rerank", failed)
    results = asyncio.run(rag_service.retrieve("benefit", sources=["pubmed"]))
    assert results[0]["chunk_id"] == "source"
    assert results[0]["score"] == 0.8


def test_bge_figure_search_excludes_old_embedding_space(monkeypatch):
    async def exercise():
        client = AsyncQdrantClient(":memory:")
        monkeypatch.setattr(qdrant_service, "get_qdrant_client", lambda: client)
        monkeypatch.setattr(
            qdrant_service.settings, "embedding_model", trial_service.BGE
        )
        monkeypatch.setattr(
            qdrant_service.settings, "qdrant_figures_collection", "figures"
        )
        monkeypatch.setattr(
            trial_service,
            "get_embedding_model",
            lambda: SimpleNamespace(encode=lambda query: np.array([1.0, 0.0])),
        )
        await client.create_collection(
            "figures",
            vectors_config=models.VectorParams(size=2, distance=models.Distance.COSINE),
        )
        await qdrant_service.upsert_figure(
            str(uuid.uuid4()), [1.0, 0.0], {"figure_type": "chart", "name": "bge"}
        )
        await client.upsert(
            "figures",
            [
                models.PointStruct(
                    id=str(uuid.uuid4()),
                    vector=[1.0, 0.0],
                    payload={"figure_type": "chart", "name": "legacy"},
                )
            ],
        )
        results = await qdrant_service.search_figures(
            "chart", figure_type_filter="chart"
        )
        assert [r["payload"]["name"] for r in results] == ["bge"]
        await client.close()

    asyncio.run(exercise())
