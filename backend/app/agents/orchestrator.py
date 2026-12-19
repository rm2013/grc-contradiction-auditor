"""Orchestrator: coordinates audit tools, confidence gating, and HITL state."""

from __future__ import annotations

import threading
import time
import uuid
from datetime import datetime
from typing import Literal

from ..config import Settings, settings as app_settings
from ..corpus_loader import CorpusDocument, corpus_stats, load_corpus
from ..models import (
    AuditFinding,
    AuditRunResponse,
    CorpusStats,
    PipelineUsage,
    ReviewRequest,
    ReviewResponse,
    Ticket,
    TicketResponse,
    TraceEvent,
    utc_now,
)
from .common import preview
from .mcp_tools import MCPToolbox
from .rag_baseline import RAGBaseline
from .subq_auditor import SubQAuditor

_SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def _sort_findings(findings: list[AuditFinding]) -> list[AuditFinding]:
    return sorted(
        findings,
        key=lambda item: (
            _SEVERITY_ORDER.get(item.severity, 9),
            item.route != "hitl_queue",
            -item.confidence_score,
            item.id,
        ),
    )


class Orchestrator:
    def __init__(
        self,
        settings: Settings | None = None,
        documents: tuple[CorpusDocument, ...] | None = None,
    ) -> None:
        self.settings = settings or app_settings
        self.documents = documents or load_corpus(self.settings.corpus_dir)
        self.subq = SubQAuditor(self.settings, self.documents)
        self.rag = RAGBaseline(self.settings, self.documents)
        self.tools = MCPToolbox(self.documents)
        self._lock = threading.RLock()
        self._findings: dict[str, AuditFinding] = {}
        self._tickets: dict[str, Ticket] = {}
        self._ticket_by_finding: dict[str, str] = {}
        self._ticket_sequence = 0

    @property
    def mode(self) -> Literal["mock", "live"]:
        return "mock" if self.settings.mock_mode else "live"

    def corpus_stats(self) -> CorpusStats:
        stats = corpus_stats(self.documents, self.rag.chunks)
        return CorpusStats.model_validate(stats)

    def _trace(
        self,
        *,
        step: str,
        tool: str,
        duration_ms: int,
        payload_preview: str,
        status: Literal["ok", "error", "skipped"] = "ok",
        tokens_in: int = 0,
        tokens_out: int = 0,
        cached_tokens: int = 0,
        cost_usd: float = 0.0,
        metadata: dict | None = None,
    ) -> TraceEvent:
        return TraceEvent(
            id=f"tr-{uuid.uuid4().hex[:10]}",
            step=step,
            tool=tool,
            status=status,
            duration_ms=duration_ms,
            payload_preview=payload_preview,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cached_tokens=cached_tokens,
            cost_usd=cost_usd,
            metadata=metadata or {},
        )

    def _load_corpus_event(self) -> TraceEvent:
        stats = self.corpus_stats()
        return self._trace(
            step="load_corpus",
            tool="load_corpus",
            duration_ms=38,
            payload_preview=(
                f"Loaded {stats.documents} documents, {stats.sections} sections, "
                f"{stats.total_tokens} estimated tokens into the working set."
            ),
            metadata=stats.model_dump(),
        )

    def _policy_lookup_event(self, finding: AuditFinding | None) -> TraceEvent:
        if finding is None:
            return self._trace(
                step="MCP tool call: policy_lookup",
                tool="policy_lookup",
                duration_ms=0,
                payload_preview="Skipped: no finding required clause validation.",
                status="skipped",
            )
        citation = finding.citations[0]
        query = f"{finding.title} {citation.section}"
        started = time.perf_counter()
        matches = self.tools.policy_lookup(query=query, doc_name=citation.doc_name, limit=3)
        duration = max(1, int((time.perf_counter() - started) * 1000))
        top = matches[0] if matches else None
        preview_text = (
            f"query={preview(query, 90)} | "
            + (
                f"top={top['doc_name']} / {top['section']} (score {top['score']})"
                if top
                else "no clause match"
            )
        )
        return self._trace(
            step="MCP tool call: policy_lookup",
            tool="policy_lookup",
            duration_ms=duration,
            payload_preview=preview_text,
            metadata={"matches": matches},
        )

    def _confidence_gate_event(self, findings: list[AuditFinding]) -> TraceEvent:
        board = sum(1 for finding in findings if finding.route == "board_summary")
        hitl = sum(1 for finding in findings if finding.route == "hitl_queue")
        return self._trace(
            step="confidence_gate",
            tool="confidence_gate",
            duration_ms=6,
            payload_preview=(
                f"Threshold 0.80 | {board} routed to Board Summary, {hitl} routed to HITL Queue."
            ),
            metadata={"threshold": 0.80, "board_summary": board, "hitl_queue": hitl},
        )

    def _store_subq_findings(self, findings: list[AuditFinding]) -> None:
        with self._lock:
            for finding in findings:
                existing = self._findings.get(finding.id)
                if existing and existing.status != "pending":
                    finding = finding.model_copy(update={"status": existing.status})
                self._findings[finding.id] = finding

    def execute_subq(self, *, include_load_event: bool = True) -> tuple[PipelineUsage, list[TraceEvent]]:
        trace: list[TraceEvent] = []
        if include_load_event:
            trace.append(self._load_corpus_event())

        started = time.perf_counter()
        usage = self.tools.full_corpus_audit(self.subq)
        measured = int((time.perf_counter() - started) * 1000)
        tool_duration = usage.latency_ms if self.settings.mock_mode else max(measured, usage.latency_ms)

        trace.append(
            self._trace(
                step="MCP tool call: full_corpus_audit",
                tool="full_corpus_audit",
                duration_ms=tool_duration,
                payload_preview=preview(
                    f"SubQ Savant analyzed the entire corpus in one context window "
                    f"({self.subq.cacheable_prefix_tokens} cacheable prefix tokens, "
                    f"cache key {self.subq.cache_key}); returned {len(usage.findings)} findings."
                ),
                tokens_in=usage.input_tokens,
                tokens_out=usage.output_tokens,
                cached_tokens=usage.cached_tokens,
                cost_usd=usage.estimated_cost_usd,
                metadata={
                    "cache_hit_rate": usage.cache_hit_rate,
                    "cache_key": usage.cache_metadata.cache_key,
                    "documents_in_context": len(self.documents),
                },
            )
        )

        sorted_findings = _sort_findings(usage.findings)
        validation_target = next(
            (finding for finding in sorted_findings if finding.route == "hitl_queue"),
            sorted_findings[0] if sorted_findings else None,
        )
        trace.append(self._policy_lookup_event(validation_target))
        trace.append(self._confidence_gate_event(usage.findings))
        self._store_subq_findings(usage.findings)
        return usage, trace

    def execute_rag(self, *, include_load_event: bool = False) -> tuple[PipelineUsage, list[TraceEvent]]:
        trace: list[TraceEvent] = []
        if include_load_event:
            trace.append(self._load_corpus_event())
        usage = self.rag.run()
        retrieval_ms = 280
        generation_ms = max(0, usage.latency_ms - retrieval_ms)
        trace.append(
            self._trace(
                step="rag_chunked_retrieval",
                tool="rag_retrieval",
                duration_ms=retrieval_ms,
                payload_preview=self.rag.retrieval_preview(),
                metadata={"indexed_chunks": len(self.rag.index.chunks), "top_k": self.settings.rag_top_k},
            )
        )
        trace.append(
            self._trace(
                step="rag_generation",
                tool="rag_generation",
                duration_ms=generation_ms,
                payload_preview=preview(
                    f"Baseline generated {len(usage.findings)} findings from retrieved chunks only; "
                    "no full-corpus context."
                ),
                tokens_in=usage.input_tokens,
                tokens_out=usage.output_tokens,
                cached_tokens=usage.cached_tokens,
                cost_usd=usage.estimated_cost_usd,
            )
        )
        trace.append(self._confidence_gate_event(usage.findings))
        return usage, trace

    def run_audit(self) -> AuditRunResponse:
        started_at = utc_now()
        usage, trace = self.execute_subq(include_load_event=True)
        completed_at = utc_now()
        return AuditRunResponse(
            run_id=f"run-{uuid.uuid4().hex[:10]}",
            mode=self.mode,
            mode_label=self.settings.mode_label,
            provider=self.settings.provider_label,
            findings=_sort_findings(usage.findings),
            trace=trace,
            corpus_stats=self.corpus_stats(),
            cache_metadata=usage.cache_metadata,
            latency_ms=sum(event.duration_ms for event in trace),
            started_at=started_at,
            completed_at=completed_at,
        )

    def list_findings(self) -> list[AuditFinding]:
        with self._lock:
            return _sort_findings(list(self._findings.values()))

    def review_finding(self, finding_id: str, request: ReviewRequest) -> ReviewResponse:
        with self._lock:
            finding = self._findings.get(finding_id)
            if finding is None:
                raise KeyError(finding_id)
            if finding.status == "ticket_created":
                raise ValueError("A finding with a remediation ticket cannot be re-reviewed.")
            status = "approved" if request.action == "approve" else "rejected"
            updated = finding.model_copy(update={"status": status})
            self._findings[finding_id] = updated
            return ReviewResponse(
                finding=updated,
                message=f"Finding {updated.id} {status} by {request.reviewer}.",
            )

    def create_ticket(self, finding_id: str, owner: str) -> TicketResponse:
        with self._lock:
            existing_id = self._ticket_by_finding.get(finding_id)
            if existing_id:
                existing = self._tickets[existing_id]
                return TicketResponse(
                    ticket=existing,
                    trace_event=self._trace(
                        step="MCP tool call: create_remediation_ticket",
                        tool="create_remediation_ticket",
                        duration_ms=4,
                        payload_preview=f"Reused existing ticket {existing.id} for {finding_id}.",
                        metadata={"ticket_id": existing.id, "reused": True},
                    ),
                )
            finding = self._findings.get(finding_id)
            if finding is None:
                raise KeyError(finding_id)
            if finding.status == "rejected":
                raise ValueError("Rejected findings cannot be ticketed without re-review.")
            self._ticket_sequence += 1
            ticket_id = f"REM-{datetime.now().year}-{self._ticket_sequence:04d}"
            ticket = self.tools.create_remediation_ticket(
                finding=finding,
                owner=owner,
                ticket_id_factory=lambda: ticket_id,
            )
            self._tickets[ticket.id] = ticket
            self._ticket_by_finding[finding.id] = ticket.id
            self._findings[finding.id] = finding.model_copy(update={"status": "ticket_created"})
            event = self._trace(
                step="MCP tool call: create_remediation_ticket",
                tool="create_remediation_ticket",
                duration_ms=18,
                payload_preview=(
                    f"Created {ticket.id} for {finding.id} ({finding.severity}) "
                    f"assigned to {ticket.owner}."
                ),
                metadata={"ticket_id": ticket.id, "finding_id": finding.id},
            )
            return TicketResponse(ticket=ticket, trace_event=event)

    def list_tickets(self) -> list[Ticket]:
        with self._lock:
            return sorted(self._tickets.values(), key=lambda item: item.created_at, reverse=True)
