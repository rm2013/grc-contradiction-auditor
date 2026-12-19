"""Local chunked-RAG baseline used for the A/B comparison.

The baseline is intentionally conventional: section-aware chunks, TF-IDF
cosine retrieval, top-k context assembly, and a single constrained generation
step.  It is fast and cheap, but it can only reason over the chunks retrieved
for each probe, so cross-document contradictions are often split apart.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from typing import Any

from ..config import Settings, settings as app_settings
from ..corpus_loader import (
    Chunk,
    CorpusDocument,
    chunk_documents,
    estimate_tokens,
    load_corpus,
)
from ..golden import decoy_cases, issue_cases
from ..models import AuditFinding, CacheMetadata, Citation, PipelineUsage
from .common import (
    clamp_confidence,
    extract_json_object,
    findings_payload,
    preview,
    run_chat_completion,
    safe_float,
)

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_-]+")
_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "has",
    "have",
    "if",
    "in",
    "is",
    "it",
    "may",
    "must",
    "not",
    "of",
    "on",
    "or",
    "shall",
    "that",
    "the",
    "their",
    "this",
    "to",
    "under",
    "was",
    "were",
    "will",
    "with",
}

AUDIT_PROBES: tuple[dict[str, str], ...] = (
    {
        "id": "P-ACCESS",
        "query": "privileged access review frequency recertification third-party administrators",
    },
    {
        "id": "P-VULN",
        "query": "critical vulnerability remediation SLA ERP board reporting open findings",
    },
    {
        "id": "P-RETENTION",
        "query": "customer log retention years deletion vendor contract data retention",
    },
    {
        "id": "P-INCIDENT",
        "query": "board notification hours material cyber incident escalation playbook minutes",
    },
    {
        "id": "P-TERM",
        "query": "terminated contractor access revoked deprovisioning terminated users",
    },
    {
        "id": "P-SOX",
        "query": "SOX deficiency remediation days high-risk access findings control effective",
    },
    {
        "id": "P-ENCRYPTION",
        "query": "encryption at rest AES archival backups customer data vendor",
    },
    {
        "id": "P-RELATED",
        "query": "related party transaction Audit Committee approval director renewal",
    },
    {
        "id": "P-RTO",
        "query": "disaster recovery recovery time objective RTO backup restoration exercise board",
    },
    {
        "id": "P-SUBPROC",
        "query": "subprocessor notice CISO approval vendor addendum confidential data",
    },
)


class TfidfIndex:
    """Tiny dependency-free TF-IDF cosine index."""

    def __init__(self, chunks: list[Chunk]) -> None:
        self.chunks = chunks
        self._tokens = [self._tokenize(chunk.text) for chunk in chunks]
        document_frequency: Counter[str] = Counter()
        for tokens in self._tokens:
            document_frequency.update(set(tokens))
        count = max(1, len(chunks))
        self.idf = {
            term: math.log((1 + count) / (1 + frequency)) + 1.0
            for term, frequency in document_frequency.items()
        }
        self.vectors = [self._vectorise(tokens) for tokens in self._tokens]

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return [token for token in _TOKEN_RE.findall(text.lower()) if token not in _STOPWORDS]

    def _vectorise(self, tokens: list[str]) -> dict[str, float]:
        counts = Counter(tokens)
        vector = {
            term: (1.0 + math.log(frequency)) * self.idf.get(term, 1.0)
            for term, frequency in counts.items()
        }
        norm = math.sqrt(sum(value * value for value in vector.values())) or 1.0
        return {term: value / norm for term, value in vector.items()}

    def search(self, query: str, top_k: int = 4) -> list[tuple[Chunk, float]]:
        query_vector = self._vectorise(self._tokenize(query))
        scored: list[tuple[Chunk, float]] = []
        for chunk, vector in zip(self.chunks, self.vectors, strict=True):
            score = sum(weight * vector.get(term, 0.0) for term, weight in query_vector.items())
            if score > 0:
                scored.append((chunk, score))
        scored.sort(key=lambda item: (-item[1], item[0].doc_name, item[0].line_start))
        return scored[:top_k]


class RAGBaseline:
    def __init__(
        self,
        settings: Settings | None = None,
        documents: tuple[CorpusDocument, ...] | None = None,
    ) -> None:
        self.settings = settings or app_settings
        self.documents = documents or load_corpus(self.settings.corpus_dir)
        self.chunks = chunk_documents(
            self.documents,
            max_chars=self.settings.rag_chunk_chars,
            overlap=120,
        )
        self.index = TfidfIndex(self.chunks)
        self.last_retrieved: list[tuple[Chunk, float]] = []

    def _retrieve_all(self) -> list[tuple[Chunk, float]]:
        best_by_chunk: dict[str, tuple[Chunk, float]] = {}
        for probe in AUDIT_PROBES:
            for chunk, score in self.index.search(probe["query"], top_k=self.settings.rag_top_k):
                existing = best_by_chunk.get(chunk.id)
                if existing is None or score > existing[1]:
                    best_by_chunk[chunk.id] = (chunk, score)
        retrieved = sorted(
            best_by_chunk.values(), key=lambda item: (-item[1], item[0].doc_name, item[0].line_start)
        )
        self.last_retrieved = retrieved
        return retrieved

    def _context_from_retrieved(self, retrieved: list[tuple[Chunk, float]]) -> str:
        blocks = []
        for chunk, score in retrieved:
            blocks.append(
                f"[doc={chunk.doc_name} | section={chunk.section} | line={chunk.line_start} | score={score:.3f}]\n{chunk.text}"
            )
        return "\n\n".join(blocks)

    def _cache_metadata(self) -> CacheMetadata:
        return CacheMetadata(
            cache_key=hashlib.sha256(
                "|".join(chunk.id for chunk, _ in self.last_retrieved).encode("utf-8")
            ).hexdigest()[:20],
            strategy="No prompt cache: per-probe top-k chunks are assembled into a fresh context",
            caching_enabled=False,
            cacheable_prefix_tokens=0,
            cached_tokens=0,
            cache_hit_rate=0.0,
            estimated_savings_usd=0.0,
        )

    @staticmethod
    def _normalise_confidence(raw: dict[str, Any]) -> float:
        value = raw.get("confidence_score", raw.get("confidence", 0.0))
        if isinstance(value, str):
            value = value.strip()
            if value.endswith("%"):
                return clamp_confidence(safe_float(value[:-1], 0.0) / 100.0)
        return clamp_confidence(value)

    def _mock_run(self) -> PipelineUsage:
        retrieved = self._retrieve_all()
        context = self._context_from_retrieved(retrieved)
        findings: list[AuditFinding] = []

        for case in [*issue_cases(), *decoy_cases()]:
            hint = case.get("mock", {})
            if not hint.get("rag_detects"):
                continue
            citations = [Citation.model_validate(item) for item in case.get("citations", [])]
            # Simulate one chunk-boundary paraphrase from the baseline.  The
            # quote is plausible but not verbatim, so grounding catches it.
            if case["id"] == "GC-09" and citations:
                citations[0] = Citation(
                    doc_name=citations[0].doc_name,
                    section=citations[0].section,
                    exact_quote=(
                        "The disaster recovery exercise restored core systems in about 22 hours, "
                        "which the Board accepted as within the recovery target."
                    ),
                )
            severity = case.get("severity") or "medium"
            category = case["category"] if case["category"] in {"contradiction", "risk_gap"} else "contradiction"
            findings.append(
                AuditFinding(
                    id=f"RAG-{case['id']}",
                    title=case["title"] if case["expected_issue"] else "Possible MFA standard conflict",
                    category=category,
                    severity=severity,
                    summary=hint.get("rag_summary") or case["ground_truth"],
                    confidence_score=clamp_confidence(hint.get("rag_confidence", 0.5)),
                    citations=citations,
                )
            )

        context_tokens = estimate_tokens(context)
        prompt_overhead = 920
        input_tokens = context_tokens + prompt_overhead
        output_tokens = 620 + 110 * len(findings)
        cost = self.settings.estimate_cost(input_tokens, 0, output_tokens)
        return PipelineUsage(
            pipeline="rag_baseline",
            findings=findings,
            latency_ms=1_860,
            input_tokens=input_tokens,
            cached_tokens=0,
            output_tokens=output_tokens,
            estimated_cost_usd=round(cost, 8),
            cache_hit_rate=0.0,
            cache_metadata=self._cache_metadata(),
            notes=[
                "MOCK_MODE: deterministic replay of the chunked-RAG baseline.",
                f"Retrieved {len(retrieved)} unique chunks for {len(AUDIT_PROBES)} audit probes; no full-corpus context.",
            ],
        )

    def _live_run(self) -> PipelineUsage:
        self.settings.require_live_credentials()
        from openai import OpenAI

        retrieved = self._retrieve_all()
        context = self._context_from_retrieved(retrieved)
        client = OpenAI(
            api_key=self.settings.active_api_key,
            base_url=self.settings.active_base_url,
            timeout=self.settings.request_timeout_seconds,
            max_retries=max(0, self.settings.max_retries),
        )
        system_prompt = f"""You are a GRC audit assistant using a conventional retrieval-augmented pipeline.

You do NOT have the full corpus. You only have the retrieved excerpts below. Identify contradictions or unmitigated risk gaps that are fully supported by these excerpts. If a conclusion would require a document or clause that is not present, omit it rather than guessing.

RETRIEVED EXCERPTS
{context}

Return one JSON object with a "findings" array. Each finding must contain id, title, category ("contradiction" or "risk_gap"), severity ("critical"|"high"|"medium"|"low"), summary, confidence_score (0.0-1.0), and citations. Each citation must be {{"doc_name": exact filename, "section": heading or clause, "exact_quote": verbatim excerpt text}}. Never cite a document that is not in the retrieved excerpts. Be concise: at most 8 findings, each summary under 70 words, and at most two citations per finding."""
        user_prompt = (
            "Review the retrieved excerpts against the audit probes (access reviews, vulnerability "
            "remediation, retention, incident notification, deprovisioning, SOX remediation, "
            "encryption, related-party approval, resilience, and subprocessors). Return only JSON."
        )
        outcome = run_chat_completion(
            client=client,
            model=self.settings.active_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=self.settings.max_output_tokens,
            temperature=self.settings.llm_temperature,
        )
        latency_ms = outcome.latency_ms
        content = outcome.content
        input_tokens = outcome.input_tokens
        cached_tokens = outcome.cached_tokens
        output_tokens = outcome.output_tokens
        if input_tokens == 0:
            input_tokens = estimate_tokens(system_prompt) + estimate_tokens(user_prompt)
        if output_tokens == 0:
            output_tokens = estimate_tokens(content)

        payload = extract_json_object(content)
        findings: list[AuditFinding] = []
        notes: list[str] = []
        if outcome.attempts > 1:
            notes.append(
                "Provider returned an empty first response; the request was retried with a "
                "larger output budget."
            )
        for index, raw in enumerate(findings_payload(payload), start=1):
            normalised = dict(raw)
            normalised.setdefault("id", f"RAG-LIVE-{index}")
            normalised.setdefault("status", "pending")
            normalised["confidence_score"] = self._normalise_confidence(raw)
            normalised.pop("confidence", None)
            try:
                findings.append(AuditFinding.model_validate(normalised))
            except Exception as exc:
                notes.append(f"Dropped malformed RAG finding {index}: {exc}")

        cost = self.settings.estimate_cost(input_tokens, cached_tokens, output_tokens)
        return PipelineUsage(
            pipeline="rag_baseline",
            findings=findings,
            latency_ms=latency_ms,
            input_tokens=input_tokens,
            cached_tokens=cached_tokens,
            output_tokens=output_tokens,
            estimated_cost_usd=round(cost, 8),
            cache_hit_rate=round(cached_tokens / input_tokens, 4) if input_tokens else 0.0,
            cache_metadata=self._cache_metadata(),
            notes=notes,
        )

    def retrieval_preview(self) -> str:
        if not self.last_retrieved:
            return "No retrieval performed"
        docs = sorted({chunk.doc_name for chunk, _ in self.last_retrieved})
        top = self.last_retrieved[0]
        return preview(
            f"{len(self.last_retrieved)} unique chunks from {len(docs)} documents; "
            f"top match {top[0].doc_name} / {top[0].section} (score {top[1]:.3f})"
        )

    def run(self) -> PipelineUsage:
        if self.settings.mock_mode:
            return self._mock_run()
        return self._live_run()
