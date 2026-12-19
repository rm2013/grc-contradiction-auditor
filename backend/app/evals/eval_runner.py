"""Golden Dataset evaluation for the SubQ full-context and chunked-RAG pipelines."""

from __future__ import annotations

import re
import uuid
from typing import Any

from ..agents.orchestrator import Orchestrator
from ..corpus_loader import document_map, load_corpus, normalize_text, quote_is_grounded
from ..golden import load_golden_dataset
from ..models import EvalResult, EvalRunResponse, PipelineUsage

_WORD_RE = re.compile(r"\w+")


def _tokens(text: str) -> set[str]:
    return set(_WORD_RE.findall(normalize_text(text)))


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _quote_similarity(finding_quotes: list[str], golden_quotes: list[str]) -> float:
    if not finding_quotes or not golden_quotes:
        return 0.0
    scores = []
    for quote in finding_quotes:
        best = max(_jaccard(_tokens(quote), _tokens(golden)) for golden in golden_quotes)
        scores.append(best)
    return sum(scores) / len(scores)


def _match_score(case: dict[str, Any], finding: Any) -> float:
    case_docs = set(case.get("documents", []))
    finding_docs = {citation.doc_name for citation in finding.citations}
    if not case_docs or not finding_docs or not (case_docs & finding_docs):
        return 0.0
    doc_score = _jaccard(case_docs, finding_docs)
    golden_quotes = [citation["exact_quote"] for citation in case.get("citations", [])]
    quote_score = _quote_similarity(
        [citation.exact_quote for citation in finding.citations], golden_quotes
    )
    if case.get("expected_issue"):
        category_score = 1.0 if finding.category == case.get("category") else 0.0
    else:
        # A decoy is a negative control: any substantive finding that matches
        # its documents/quotes is a false positive, regardless of its label.
        category_score = 0.0
    return (0.50 * doc_score) + (0.30 * quote_score) + (0.20 * category_score)


def _match_findings(
    cases: list[dict[str, Any]],
    findings: list[Any],
) -> tuple[list[tuple[Any, dict[str, Any]]], list[Any]]:
    candidates: list[tuple[float, int, int]] = []
    for finding_index, finding in enumerate(findings):
        for case_index, case in enumerate(cases):
            score = _match_score(case, finding)
            if score >= 0.45:
                candidates.append((score, finding_index, case_index))
    candidates.sort(reverse=True)

    matched_findings: set[int] = set()
    matched_cases: set[int] = set()
    assignments: list[tuple[Any, dict[str, Any]]] = []
    for _score, finding_index, case_index in candidates:
        if finding_index in matched_findings or case_index in matched_cases:
            continue
        matched_findings.add(finding_index)
        matched_cases.add(case_index)
        assignments.append((findings[finding_index], cases[case_index]))

    unmatched = [
        finding for index, finding in enumerate(findings) if index not in matched_findings
    ]
    return assignments, unmatched


def _grounding(
    findings: list[Any],
    documents: dict[str, Any],
) -> float:
    citations = [citation for finding in findings for citation in finding.citations]
    if not citations:
        return 0.0
    grounded = 0
    for citation in citations:
        document = documents.get(citation.doc_name)
        if document and quote_is_grounded(document, citation.exact_quote):
            grounded += 1
    return grounded / len(citations)


def _score_pipeline(
    usage: PipelineUsage,
    cases: list[dict[str, Any]],
    documents: dict[str, Any],
    display_name: str,
) -> EvalResult:
    assignments, unmatched = _match_findings(cases, usage.findings)
    true_positives = sum(1 for _finding, case in assignments if case.get("expected_issue"))
    false_positives = len(assignments) - true_positives + len(unmatched)
    issue_count = sum(1 for case in cases if case.get("expected_issue"))
    false_negatives = max(0, issue_count - true_positives)
    recall = true_positives / issue_count if issue_count else 0.0
    denominator = true_positives + false_positives
    precision = true_positives / denominator if denominator else 0.0
    grounding = _grounding(usage.findings, documents)

    notes: list[str] = []
    if usage.pipeline == "subq_full_context":
        notes.append(
            f"Full corpus in context: {true_positives}/{issue_count} planted issues recovered; "
            f"{false_positives} false positives."
        )
        if usage.cache_hit_rate:
            notes.append(
                f"Prompt cache served {usage.cached_tokens:,} input tokens "
                f"({usage.cache_hit_rate:.1%} hit rate)."
            )
    else:
        notes.append(
            f"Top-k retrieval recovered {true_positives}/{issue_count} planted issues; "
            f"{false_positives} false positives."
        )
        notes.append("Cross-document evidence is split across chunks and probes.")

    return EvalResult(
        pipeline=usage.pipeline,
        display_name=display_name,
        recall=round(recall, 4),
        precision=round(precision, 4),
        citation_grounding=round(grounding, 4),
        latency_ms=usage.latency_ms,
        total_tokens=usage.input_tokens + usage.output_tokens,
        cached_tokens=usage.cached_tokens,
        cache_hit_rate=usage.cache_hit_rate,
        estimated_cost_usd=usage.estimated_cost_usd,
        true_positives=true_positives,
        false_positives=false_positives,
        false_negatives=false_negatives,
        findings_count=len(usage.findings),
        notes=notes,
    )


class EvalRunner:
    def __init__(self, orchestrator: Orchestrator) -> None:
        self.orchestrator = orchestrator

    def run(self) -> EvalRunResponse:
        dataset = load_golden_dataset(self.orchestrator.settings.golden_dataset_path)
        cases: list[dict[str, Any]] = list(dataset["cases"])
        documents = document_map(load_corpus(self.orchestrator.settings.corpus_dir))

        subq_usage, subq_trace = self.orchestrator.execute_subq(include_load_event=True)
        rag_usage, rag_trace = self.orchestrator.execute_rag(include_load_event=False)

        results = [
            _score_pipeline(
                subq_usage,
                cases,
                documents,
                "SubQ Savant - Full Context",
            ),
            _score_pipeline(
                rag_usage,
                cases,
                documents,
                "Chunked RAG Baseline",
            ),
        ]
        notes = [
            f"Scored {sum(1 for case in cases if case.get('expected_issue'))} planted issues "
            f"and {sum(1 for case in cases if case.get('category') == 'decoy')} decoy controls.",
            "A predicted finding is matched to a golden case by citation documents, verbatim-quote similarity, and category. Unmatched findings count as false positives.",
            "Citation grounding checks that every cited filename exists and every quote appears verbatim in that document.",
        ]
        return EvalRunResponse(
            run_id=f"eval-{uuid.uuid4().hex[:10]}",
            mode=self.orchestrator.mode,
            mode_label=self.orchestrator.settings.mode_label,
            results=results,
            trace=[*subq_trace, *rag_trace],
            findings=self.orchestrator.list_findings(),
            golden_case_count=len(cases),
            notes=notes,
        )
