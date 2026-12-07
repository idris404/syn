from fastapi import APIRouter, HTTPException

from app.schemas.trial import RAGQuery, RAGResponse, RAGSourceUsed
from app.services import grounding, rag_service, telemetry

router = APIRouter(prefix="/rag", tags=["rag"])

_DEFAULT_MODEL = grounding.MODEL


@router.post("/query", response_model=RAGResponse)
async def rag_query(body: RAGQuery) -> RAGResponse:
    with telemetry.span("rag.request"):
        return await _answer(body)


async def _answer(body: RAGQuery) -> RAGResponse:
    try:
        context = await rag_service.retrieve(
            query=body.question,
            sources=body.sources,
            limit=body.limit,
        )
    except rag_service.RetrievalUnavailable:
        raise HTTPException(
            status_code=503, detail="Vector search is unavailable"
        ) from None

    result = await rag_service.answer_question(
        query=body.question,
        context=context,
        model=_DEFAULT_MODEL,
        judge=True,
    )

    cited = {i for claim in result.claims for i in claim["chunk_ids"]}
    sources_used = [
        RAGSourceUsed(
            **{
                k: hit[k]
                for k in (
                    "chunk_id",
                    "section",
                    "page",
                    "text",
                    "document_id",
                    "legacy",
                )
                if k in hit
            },
            cited=hit.get("chunk_id") in cited,
            nct_id=hit.get("nct_id"),
            external_id=hit.get("nct_id")
            or hit.get("pmid")
            or hit.get("doi")
            or hit.get("product_number")
            or hit.get("upload_id"),
            url=hit.get("url")
            or (
                f"https://clinicaltrials.gov/study/{hit['nct_id']}"
                if hit.get("nct_id")
                else None
            ),
            title=hit.get("title"),
            score=hit.get("score"),
            source=hit.get("source") or hit.get("_source_name"),
        )
        for hit in context
    ]

    return RAGResponse(
        question=body.question,
        answer=result.text,
        claims=result.claims,
        status=result.status,
        rejected_claims=result.rejected,
        confidence=grounding.evidence_summary(result.claims, context),
        unavailable_sources=getattr(context, "unavailable", []),
        sources_used=sources_used,
        model=_DEFAULT_MODEL,
        tokens_used=result.tokens,
    )
