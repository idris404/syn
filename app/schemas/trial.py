import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field


class InterventionSchema(BaseModel):
    type: str | None = None
    name: str | None = None


class PrimaryOutcomeSchema(BaseModel):
    measure: str | None = None
    timeFrame: str | None = None


class TrialCreate(BaseModel):
    nct_id: str
    title: str | None = None
    status: str | None = None
    phase: str | None = None
    sponsor: str | None = None
    conditions: list[str] = Field(default_factory=list)
    interventions: list[dict] = Field(default_factory=list)
    primary_outcomes: list[dict] = Field(default_factory=list)
    enrollment: int | None = None
    start_date: date | None = None
    completion_date: date | None = None
    raw_data: dict | None = None


class TrialResponse(BaseModel):
    id: uuid.UUID
    nct_id: str
    title: str | None
    status: str | None
    phase: str | None
    sponsor: str | None
    conditions: list | None
    interventions: list | None
    primary_outcomes: list | None
    enrollment: int | None
    start_date: date | None
    completion_date: date | None
    qdrant_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    semantic_score: float | None = None

    model_config = {"from_attributes": True}


class TrialSearchParams(BaseModel):
    q: str
    phase: str | None = None
    status: str | None = None
    limit: int = 20


class IngestReport(BaseModel):
    query: str
    total_fetched: int
    inserted: int
    updated: int
    skipped: int
    errors: int
    duration_seconds: float


class TrialSearchResponse(BaseModel):
    query: str
    count: int
    results: list[TrialResponse]


# Phase 1 schemas

class PaperResponse(BaseModel):
    id: str
    source: str
    title: str | None
    abstract: str | None
    score: float | None = None
    external_id: str | None = None
    date: str | None = None
    authors: list[str] = Field(default_factory=list)
    url: str | None = None


class RAGQuery(BaseModel):
    question: str
    sources: list[str] | None = None  # ["trials", "papers", "ema"] or None = all
    limit: int = Field(default=5, ge=1, le=20)


class RAGSourceUsed(BaseModel):
    chunk_id: str | None = None
    document_id: str | None = None
    section: str | None = None
    page: int | None = None
    text: str | None = None
    cited: bool = False
    legacy: bool = False
    nct_id: str | None = None
    external_id: str | None = None
    url: str | None = None
    title: str | None = None
    score: float | None = None
    source: str | None = None


class CitedClaim(BaseModel):
    text: str
    chunk_ids: list[str]


class ClaimSupport(BaseModel):
    supporting_documents: list[str]
    document_count: int
    best_score: float


class EvidenceConfidence(BaseModel):
    level: str
    minimum_score: float
    claims: list[ClaimSupport]


class RAGResponse(BaseModel):
    confidence: EvidenceConfidence | None = None
    unavailable_sources: list[str] = Field(default_factory=list)
    claims: list[CitedClaim] = Field(default_factory=list)
    status: str = "answered"
    rejected_claims: int = 0
    question: str
    answer: str
    sources_used: list[RAGSourceUsed]
    model: str
    tokens_used: int | None = None


class PDFUploadResponse(BaseModel):
    filename: str
    pages: int
    chunks_created: int
    upload_id: str
    duration_seconds: float
