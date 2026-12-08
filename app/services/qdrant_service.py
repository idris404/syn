import asyncio
import uuid
from weakref import WeakValueDictionary
from functools import lru_cache

from loguru import logger
from qdrant_client import AsyncQdrantClient, models

from app.services import passages
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.config import settings


@lru_cache(maxsize=1)
def get_qdrant_client() -> AsyncQdrantClient:
    return AsyncQdrantClient(location=settings.qdrant_url)


async def ensure_collections() -> None:
    client = get_qdrant_client()
    collections = (
        settings.qdrant_trials_collection,
        settings.qdrant_papers_collection,
        settings.qdrant_ema_collection,
        settings.qdrant_figures_collection,
    )
    for collection_name in collections:
        exists = await client.collection_exists(collection_name)
        if not exists:
            await client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=settings.embedding_dim, distance=Distance.COSINE
                ),
            )
            logger.info(f"Created Qdrant collection: {collection_name}")
        else:
            logger.info(f"Qdrant collection already exists: {collection_name}")


_document_locks = WeakValueDictionary()


async def _index_record(collection, point_id, vector, payload, sections) -> int:
    from app.services.trial_service import get_embedding_model

    model = get_embedding_model()
    metadata = {
        **{k: v for k, v in payload.items() if k != "abstract"},
        "embedding_model": settings.embedding_model,
    }
    chunks = passages.split_record(metadata, sections, model.tokenizer)
    points = [
        PointStruct(
            id=point_id,
            vector=vector,
            payload={
                **payload,
                "kind": "document",
                "embedding_model": settings.embedding_model,
            },
        )
    ]
    if chunks:
        vectors = model.encode(
            [passages.embedding_text(c, model.tokenizer) for c in chunks]
        )
        points.extend(
            PointStruct(
                id=c["chunk_id"],
                vector=v.tolist(),
                payload={**c, "kind": "passage", "parent_point": point_id},
            )
            for c, v in zip(chunks, vectors, strict=True)
        )
    client = get_qdrant_client()
    lock = _document_locks.setdefault((collection, point_id), asyncio.Lock())
    async with lock:
        # Replace this parent's passages together. A failed operation can be retried.
        selector = Filter(
            must=[FieldCondition(key="parent_point", match=MatchValue(value=point_id))]
        )
        await client.batch_update_points(
            collection,
            [
                models.DeleteOperation(delete=models.FilterSelector(filter=selector)),
                models.UpsertOperation(upsert=models.PointsList(points=points)),
            ],
            wait=True,
        )
    return len(chunks)


def _search_filter(exclude_kind, source=None):
    must = (
        [FieldCondition(key="source", match=MatchValue(value=source))] if source else []
    )
    must_not = [FieldCondition(key="kind", match=MatchValue(value=exclude_kind))]
    from app.services.trial_service import BGE, MINILM

    if settings.embedding_model == BGE:
        must.append(FieldCondition(key="embedding_model", match=MatchValue(value=BGE)))
    elif settings.embedding_model == MINILM:
        must_not.append(
            FieldCondition(key="embedding_model", match=MatchValue(value=BGE))
        )
    return Filter(must=must, must_not=must_not)


async def upsert_trial(
    qdrant_id: uuid.UUID,
    vector: list[float],
    nct_id: str,
    title: str | None,
    status: str | None,
    phase: str | None,
    sponsor: str | None,
    sections: list | None = None,
) -> None:
    payload = {
        "source": "clinicaltrials",
        "nct_id": nct_id,
        "title": title,
        "status": status,
        "phase": phase,
        "sponsor": sponsor,
        "url": f"https://clinicaltrials.gov/study/{nct_id}",
    }
    await _index_record(
        settings.qdrant_trials_collection,
        str(qdrant_id),
        vector,
        payload,
        sections or passages.legacy_sections(payload),
    )


async def search_trials(
    vector: list[float], limit: int = 20
) -> list[tuple[str, float]]:
    client = get_qdrant_client()
    results = await client.search(
        collection_name=settings.qdrant_trials_collection,
        query_vector=vector,
        query_filter=_search_filter("passage"),
        limit=limit,
        with_payload=True,
    )
    return [(hit.payload["nct_id"], hit.score) for hit in results]


async def upsert_paper(
    paper_id: str,
    vector: list[float],
    payload: dict,
    collection: str | None = None,
    sections: list | None = None,
) -> int:
    return await _index_record(
        collection or settings.qdrant_papers_collection,
        paper_id,
        vector,
        payload,
        sections if sections is not None else passages.legacy_sections(payload),
    )


async def search_papers(
    vector: list[float],
    limit: int = 20,
    source_filter: str | None = None,
    collection: str | None = None,
    evidence: bool = False,
) -> list[dict]:
    client = get_qdrant_client()
    col = collection or settings.qdrant_papers_collection

    query_filter = _search_filter("document" if evidence else "passage", source_filter)

    results = await client.search(
        collection_name=col,
        query_vector=vector,
        limit=limit,
        with_payload=True,
        query_filter=query_filter,
    )
    hits = []
    for hit in results:
        hits.append({"score": hit.score, **hit.payload})
    return hits


async def scan_passages(
    collection: str,
    source_filter: str | None = None,
) -> list[tuple[dict, list[float] | None]]:
    """Read passage payloads for lexical ranking in clients without BM25 search."""
    client = get_qdrant_client()
    offset = None
    found = []
    while True:
        records, offset = await client.scroll(
            collection_name=collection,
            scroll_filter=_search_filter("document", source_filter),
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=True,
        )
        found.extend((record.payload, record.vector) for record in records)
        if offset is None:
            return found


async def search_papers_by_payload(
    key: str,
    value: str,
    collection: str | None = None,
    limit: int = 10,
) -> list[dict]:
    """Scroll/filter by payload field (no vector needed)."""
    client = get_qdrant_client()
    col = collection or settings.qdrant_papers_collection
    results, _ = await client.scroll(
        collection_name=col,
        scroll_filter=Filter(
            must=[FieldCondition(key=key, match=MatchValue(value=value))],
            must_not=_search_filter("passage").must_not,
        ),
        limit=limit,
        with_payload=True,
        with_vectors=False,
    )
    return [{"score": None, **r.payload} for r in results]


# ── Figures (Phase 3) ──────────────────────────────────────────────────────


async def upsert_figure(
    figure_id: str,
    vector: list[float],
    payload: dict,
) -> None:
    """Upsert a figure interpretation into syn_figures collection."""
    client = get_qdrant_client()
    point = PointStruct(
        id=figure_id,
        vector=vector,
        payload={**payload, "embedding_model": settings.embedding_model},
    )
    await client.upsert(
        collection_name=settings.qdrant_figures_collection, points=[point]
    )


async def search_figures(
    query: str,
    limit: int = 5,
    figure_type_filter: str | None = None,
) -> list[dict]:
    """Semantic search on figure interpretations."""
    from app.services.trial_service import encode_query

    vector = encode_query(query)

    client = get_qdrant_client()
    query_filter = _search_filter("document")
    if figure_type_filter:
        query_filter.must.append(
            FieldCondition(
                key="figure_type", match=MatchValue(value=figure_type_filter)
            )
        )

    results = await client.search(
        collection_name=settings.qdrant_figures_collection,
        query_vector=vector,
        limit=limit,
        with_payload=True,
        query_filter=query_filter,
    )
    return [
        {
            "score": hit.score,
            "payload": hit.payload,
            "raw_interpretation": hit.payload.get("raw_interpretation", ""),
        }
        for hit in results
    ]


async def get_figures_by_upload_id(upload_id: str, limit: int = 50) -> list[dict]:
    """Scroll figures by upload_id payload field."""
    client = get_qdrant_client()
    try:
        results, _ = await client.scroll(
            collection_name=settings.qdrant_figures_collection,
            scroll_filter=Filter(
                must=[
                    FieldCondition(key="upload_id", match=MatchValue(value=upload_id))
                ]
            ),
            limit=limit,
            with_payload=True,
            with_vectors=False,
        )
        return [{"score": None, **r.payload} for r in results]
    except Exception as e:
        logger.warning(f"get_figures_by_upload_id error: {e}")
        return []
