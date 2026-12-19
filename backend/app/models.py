"""Pydantic data contracts shared by the API, agents, and evaluation harness."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

FindingCategory = Literal["contradiction", "risk_gap"]
Severity = Literal["critical", "high", "medium", "low"]
FindingRoute = Literal["board_summary", "hitl_queue"]
FindingStatus = Literal["pending", "approved", "rejected", "ticket_created"]
PipelineName = Literal["subq_full_context", "rag_baseline"]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Citation(BaseModel):
    """A precise pointer into a source document.

    ``section`` carries the human-readable clause or heading, while
    ``exact_quote`` must be verbatim source text for a citation to count as
    grounded.
    """

    model_config = ConfigDict(extra="forbid")

    doc_name: str = Field(min_length=1)
    section: str = Field(min_length=1)
    exact_quote: str = Field(min_length=8)

    @field_validator("doc_name", "section", "exact_quote")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("citation fields may not be blank")
        return cleaned


class AuditFinding(BaseModel):
    """The strict finding contract returned by the orchestrator."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    title: str = Field(min_length=3)
    category: FindingCategory
    severity: Severity
    summary: str = Field(min_length=10)
    confidence_score: float = Field(ge=0.0, le=1.0)
    route: FindingRoute = "board_summary"
    citations: list[Citation] = Field(min_length=1)
    status: FindingStatus = "pending"

    @field_validator("id", "title", "summary")
    @classmethod
    def _strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("field may not be blank")
        return cleaned

    @model_validator(mode="after")
    def _enforce_confidence_gate(self) -> "AuditFinding":
        # Low-confidence findings can never bypass human review, regardless of
        # what a model or caller supplied in the route field.
        if self.confidence_score < 0.80:
            self.route = "hitl_queue"
        return self


class TraceEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    timestamp: datetime = Field(default_factory=utc_now)
    step: str
    tool: str
    status: Literal["ok", "error", "skipped"] = "ok"
    duration_ms: int = Field(ge=0, default=0)
    payload_preview: str = ""
    tokens_in: int = Field(ge=0, default=0)
    tokens_out: int = Field(ge=0, default=0)
    cached_tokens: int = Field(ge=0, default=0)
    cost_usd: float = Field(ge=0.0, default=0.0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CacheMetadata(BaseModel):
    cache_key: str
    strategy: str
    caching_enabled: bool
    cacheable_prefix_tokens: int = Field(ge=0)
    cached_tokens: int = Field(ge=0, default=0)
    cache_hit_rate: float = Field(ge=0.0, le=1.0, default=0.0)
    estimated_savings_usd: float = Field(ge=0.0, default=0.0)


class PipelineUsage(BaseModel):
    """Internal result returned by each audit pipeline."""

    pipeline: PipelineName
    findings: list[AuditFinding]
    latency_ms: int = Field(ge=0)
    input_tokens: int = Field(ge=0)
    cached_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    estimated_cost_usd: float = Field(ge=0.0)
    cache_hit_rate: float = Field(ge=0.0, le=1.0)
    cache_metadata: CacheMetadata
    notes: list[str] = Field(default_factory=list)


class EvalResult(BaseModel):
    pipeline: PipelineName
    display_name: str
    recall: float = Field(ge=0.0, le=1.0)
    precision: float = Field(ge=0.0, le=1.0)
    citation_grounding: float = Field(ge=0.0, le=1.0)
    latency_ms: int = Field(ge=0)
    total_tokens: int = Field(ge=0)
    cached_tokens: int = Field(ge=0)
    cache_hit_rate: float = Field(ge=0.0, le=1.0)
    estimated_cost_usd: float = Field(ge=0.0)
    true_positives: int = Field(ge=0)
    false_positives: int = Field(ge=0)
    false_negatives: int = Field(ge=0)
    findings_count: int = Field(ge=0)
    notes: list[str] = Field(default_factory=list)


class Ticket(BaseModel):
    id: str
    finding_id: str
    title: str
    severity: Severity
    owner: str
    status: Literal["open", "in_progress", "closed"] = "open"
    created_at: datetime = Field(default_factory=utc_now)
    summary: str


class TicketCreate(BaseModel):
    finding_id: str = Field(min_length=1)
    owner: str = Field(default="GRC Remediation", min_length=2)


class TicketResponse(BaseModel):
    ticket: Ticket
    trace_event: TraceEvent


class ReviewRequest(BaseModel):
    action: Literal["approve", "reject"]
    reviewer: str = Field(default="Board reviewer", min_length=2)


class ReviewResponse(BaseModel):
    finding: AuditFinding
    message: str


class CorpusDocumentInfo(BaseModel):
    doc_id: str
    file_name: str
    title: str
    sections: int
    tokens: int
    characters: int


class CorpusStats(BaseModel):
    documents: int
    sections: int
    chunks: int
    total_tokens: int
    total_characters: int


class CorpusResponse(BaseModel):
    documents: list[CorpusDocumentInfo]
    stats: CorpusStats


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    mock_mode: bool
    mode_label: str
    provider: str
    model: str
    corpus_documents: int
    prompt_cache_enabled: bool


class AuditRunResponse(BaseModel):
    run_id: str
    mode: Literal["mock", "live"]
    mode_label: str
    provider: str
    findings: list[AuditFinding]
    trace: list[TraceEvent]
    corpus_stats: CorpusStats
    cache_metadata: CacheMetadata
    latency_ms: int
    started_at: datetime
    completed_at: datetime


class EvalRunResponse(BaseModel):
    run_id: str
    mode: Literal["mock", "live"]
    mode_label: str
    results: list[EvalResult]
    trace: list[TraceEvent]
    findings: list[AuditFinding]
    golden_case_count: int
    evaluated_at: datetime = Field(default_factory=utc_now)
    notes: list[str] = Field(default_factory=list)
