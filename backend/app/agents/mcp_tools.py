"""MCP-style tool surface exposed to the orchestrator.

The schemas below are intentionally transport-neutral: they can be registered
with an MCP server or passed to an OpenAI-compatible tool-calling model.  The
in-process toolbox implements the same contracts for this demo.
"""

from __future__ import annotations

import re
from typing import Any, Callable

from ..corpus_loader import CorpusDocument, load_corpus
from ..models import AuditFinding, Ticket, TraceEvent, utc_now
from .common import preview

_WORD_RE = re.compile(r"[a-z0-9][a-z0-9_-]+")
_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "is", "it", "may", "must", "not", "of", "on", "or", "shall", "that",
    "the", "their", "to", "under", "was", "were", "will", "with",
}


def _terms(text: str) -> set[str]:
    return {token for token in _WORD_RE.findall(text.lower()) if token not in _STOPWORDS}


MCP_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "full_corpus_audit",
        "description": (
            "Load the complete GRC corpus into the long-context auditor and return "
            "contradictions and unmitigated risk gaps with grounded citations."
        ),
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "policy_lookup",
        "description": (
            "Find the most relevant policy or contract sections for a query. "
            "Used to validate a clause reference before a finding is routed."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Clause, control, or obligation to locate"},
                "doc_name": {"type": "string", "description": "Optional exact document filename"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 8, "default": 3},
            },
            "required": ["query"],
        },
    },
    {
        "name": "create_remediation_ticket",
        "description": (
            "Create a remediation ticket for an approved or HITL-reviewed finding. "
            "The ticket is owned by the GRC remediation queue."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "finding_id": {"type": "string"},
                "owner": {"type": "string", "default": "GRC Remediation"},
            },
            "required": ["finding_id"],
        },
    },
]


class MCPToolbox:
    def __init__(self, documents: tuple[CorpusDocument, ...] | None = None) -> None:
        self.documents = documents or load_corpus()

    def full_corpus_audit(self, auditor: Any) -> Any:
        """Invoke the full-context auditor through the MCP tool boundary."""
        return auditor.run()

    def policy_lookup(
        self,
        query: str,
        doc_name: str | None = None,
        limit: int = 3,
    ) -> list[dict[str, Any]]:
        query_terms = _terms(query)
        if not query_terms:
            return []
        results: list[dict[str, Any]] = []
        for document in self.documents:
            if doc_name and document.file_name != doc_name:
                continue
            for section in document.sections:
                section_terms = _terms(section.text)
                overlap = query_terms & section_terms
                if not overlap:
                    continue
                # Normalize for section length so a long policy does not
                # dominate solely because it contains more words.
                score = len(overlap) / (len(query_terms) ** 0.5 * (len(section_terms) + 1) ** 0.5)
                results.append(
                    {
                        "doc_name": document.file_name,
                        "section": section.heading,
                        "line_start": section.line_start,
                        "line_end": section.line_end,
                        "score": round(score, 4),
                        "excerpt": preview(section.text, 480),
                    }
                )
        results.sort(key=lambda item: (-item["score"], item["doc_name"], item["line_start"]))
        return results[: max(1, min(limit, 8))]

    def create_remediation_ticket(
        self,
        finding: AuditFinding,
        owner: str,
        ticket_id_factory: Callable[[], str],
    ) -> Ticket:
        return Ticket(
            id=ticket_id_factory(),
            finding_id=finding.id,
            title=f"Remediate: {finding.title}",
            severity=finding.severity,
            owner=owner,
            summary=finding.summary,
        )


def tool_call_event(
    tool: str,
    duration_ms: int,
    payload_preview: str,
    *,
    status: str = "ok",
    metadata: dict[str, Any] | None = None,
) -> TraceEvent:
    return TraceEvent(
        id=f"trace-{tool}-{utc_now().timestamp()}",
        step=f"MCP tool call: {tool}",
        tool=tool,
        status=status,  # type: ignore[arg-type]
        duration_ms=duration_ms,
        payload_preview=payload_preview,
        metadata=metadata or {},
    )
