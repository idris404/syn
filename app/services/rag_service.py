from groq import AsyncGroq, APIError, APITimeoutError, RateLimitError
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)
from loguru import logger

from app.config import settings
from app.services import (
    answerability,
    grounding,
    passages,
    qdrant_service,
    retrieval,
    telemetry,
)
from app.services.trial_service import BGE, BGE_QUERY_PREFIX, get_embedding_model

_COLLECTION_MAP = {
    "trials": settings.qdrant_trials_collection,
    "papers": settings.qdrant_papers_collection,
    "pubmed": settings.qdrant_papers_collection,
    "biorxiv": settings.qdrant_papers_collection,
    "ema": settings.qdrant_ema_collection,
}


class RetrievalUnavailable(Exception):
    """All requested vector collections failed to respond."""


class SearchResults(list):
    def __init__(self, hits=(), unavailable=()):
        super().__init__(hits)
        self.unavailable = list(unavailable)


async def retrieve(
    query: str,
    sources: list[str] | None = None,
    limit: int = 5,
) -> list[dict]:
    with telemetry.span("rag.retrieval"):
        results = await _retrieve(query, sources, limit)
        telemetry.event(
            "rag.hits",
            hits=[
                {
                    "id": h["chunk_id"],
                    "score": h["score"],
                    "fusion_score": h.get("fusion_score"),
                    "reranker_score": h.get("reranker_score"),
                }
                for h in results
            ],
            unavailable=results.unavailable,
        )
        return results


async def _retrieve(query, sources, limit):
    if not query.strip():
        return SearchResults()
    model = get_embedding_model()
    embedding_query = (
        BGE_QUERY_PREFIX + query if settings.embedding_model == BGE else query
    )
    vector = model.encode(embedding_query).tolist()
    candidate_limit = (
        max(limit, settings.retrieval_candidates)
        if settings.retrieval_strategy == "hybrid" or settings.rerank_enabled
        else limit
    )

    if sources is None:
        collections = [(s, _COLLECTION_MAP[s]) for s in ("trials", "papers", "ema")]
    else:
        collections = [(s, _COLLECTION_MAP[s]) for s in sources if s in _COLLECTION_MAP]

    all_hits: list[dict] = []
    lexical_passages: list[dict] = []
    successful_collections = 0
    unavailable = []

    for source_name, collection in collections:
        try:
            hits = await qdrant_service.search_papers(
                vector=vector,
                limit=candidate_limit,
                collection=collection,
                evidence=True,
                source_filter=source_name
                if source_name in ("pubmed", "biorxiv")
                else None,
            )
            successful_collections += 1
            for hit in hits:
                hit["_source_name"] = source_name
                passage = passages.as_evidence(hit)
                if passage:
                    all_hits.append(passage)
        except Exception as e:
            unavailable.append(source_name)
            logger.warning(f"RAG retrieve error for {source_name}: {e}")
            continue
        if settings.retrieval_strategy == "hybrid":
            try:
                records = await qdrant_service.scan_passages(
                    collection=collection,
                    source_filter=source_name
                    if source_name in ("pubmed", "biorxiv")
                    else None,
                )
                for payload, passage_vector in records:
                    passage = passages.as_evidence(payload)
                    if passage:
                        lexical_passages.append(
                            {
                                **passage,
                                "_source_name": source_name,
                                "score": retrieval.cosine(vector, passage_vector)
                                if passage_vector is not None
                                else 0.0,
                            }
                        )
            except Exception as e:
                logger.warning(f"BM25 scan failed for {source_name}: {e}")

    if collections and successful_collections == 0:
        telemetry.event("rag.hits", hits=[], unavailable=unavailable)
        raise RetrievalUnavailable("Vector search is unavailable")

    all_hits = list({h["chunk_id"]: h for h in all_hits}.values())
    all_hits.sort(key=lambda h: (-(h.get("score") or 0), h["chunk_id"]))
    if settings.retrieval_strategy == "hybrid":
        lexical_passages = list({h["chunk_id"]: h for h in lexical_passages}.values())
        lexical = retrieval.bm25(query, lexical_passages, candidate_limit)
        candidates = retrieval.rrf(all_hits[:candidate_limit], lexical, candidate_limit)
    else:
        candidates = all_hits[:candidate_limit]
    if settings.rerank_enabled:
        try:
            candidates = retrieval.rerank(query, candidates, limit)
        except Exception as exc:
            logger.warning("Reranker unavailable: {}", type(exc).__name__)
            telemetry.event("rag.reranker_unavailable", model=settings.reranker_model)
    return SearchResults(candidates[:limit], unavailable)


async def complete(messages, model):
    async with AsyncGroq(api_key=settings.groq_api_key) as client:
        async for attempt in AsyncRetrying(
            retry=retry_if_exception_type((RateLimitError, APITimeoutError)),
            wait=wait_exponential(multiplier=5, min=10, max=60),
            stop=stop_after_attempt(6),
            reraise=True,
        ):
            with attempt:
                response = await client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=grounding.TEMPERATURE,
                    max_tokens=1536,
                    seed=42,
                    response_format={"type": "json_object"},
                )
    return (
        response.choices[0].message.content or "",
        response.usage.total_tokens if response.usage else None,
    )


async def answer_question(
    query,
    context,
    model=grounding.MODEL,
    *,
    completion=None,
    judge=False,
    judge_records=None,
    judge_completion=None,
):
    with telemetry.span("rag.generation"):
        return await _answer_question(
            query, context, model, completion, judge, judge_records, judge_completion
        )


async def _answer_question(
    query, context, model, completion, judge, judge_records, judge_completion
):
    context = grounding.eligible(context)
    if not query.strip() or not context:
        telemetry.event(
            "llm.skipped", model=None, prompt_chars=0, reason="insufficient_evidence"
        )
        return grounding.Answer()
    if completion is None and not settings.groq_api_key:
        telemetry.event("llm.skipped", model=None, prompt_chars=0, reason="missing_key")
        return grounding.Answer(status="generation_unavailable")
    try:
        messages = grounding.messages_for(query, context)
        telemetry.prompt_event(messages, model)
        raw, tokens = await (completion or complete)(messages, model)
    except APIError as exc:
        logger.warning("Answer generation failed: {}", type(exc).__name__)
        return grounding.Answer(status="generation_unavailable")
    answer = grounding.verify(raw, context, tokens)
    if judge and answer.claims:
        answer, records = await answerability.check_answer(
            query, answer, context, model, judge_completion or complete
        )
        if judge_records is not None:
            judge_records.extend(records)
    return answer


async def generate(query, context, model=grounding.MODEL):
    """Compatibility wrapper for callers expecting an answer and token count."""
    result = await answer_question(query, context, model)
    return result.text, result.tokens
