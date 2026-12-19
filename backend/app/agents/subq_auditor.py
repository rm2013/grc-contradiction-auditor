"""SubQ Savant ultra-long-context auditor.

The live path sends the entire GRC corpus in one stable, cacheable prompt
prefix and asks SubQ to reconcile obligations across every document.  The
mock path replays deterministic scenario fixtures so the product can be
demonstrated without credentials.
"""

from __future__ import annotations

import hashlib
import logging
from typing import Any

from ..config import Settings, settings as app_settings
from ..corpus_loader import CorpusDocument, estimate_tokens, load_corpus
from ..golden import issue_cases
from ..models import AuditFinding, CacheMetadata, Citation, PipelineUsage
from .common import (
    clamp_confidence,
    extract_json_object,
    findings_payload,
    run_chat_completion,
    safe_float,
)

PROMPT_VERSION = "subq-auditor-v3"
logger = logging.getLogger(__name__)


class SubQAuditor:
    def __init__(
        self,
        settings: Settings | None = None,
        documents: tuple[CorpusDocument, ...] | None = None,
    ) -> None:
        self.settings = settings or app_settings
        self.documents = documents or load_corpus(self.settings.corpus_dir)
        self.corpus_context = self._format_corpus()
        self.corpus_tokens = sum(doc.tokens for doc in self.documents)
        self.system_prompt = self._build_system_prompt()
        self.user_prompt = self._build_user_prompt()
        self.cache_key = hashlib.sha256(
            f"{PROMPT_VERSION}\n{self.system_prompt}".encode("utf-8")
        ).hexdigest()[:20]
        self.cacheable_prefix_tokens = estimate_tokens(self.system_prompt)

    def _format_corpus(self) -> str:
        blocks: list[str] = []
        for index, doc in enumerate(self.documents, start=1):
            blocks.append(
                "\n".join(
                    [
                        f"===== DOCUMENT {index}: {doc.file_name} =====",
                        f"TITLE: {doc.title}",
                        f"ESTIMATED_TOKENS: {doc.tokens}",
                        "----- BEGIN DOCUMENT -----",
                        doc.raw_text.strip(),
                        "----- END DOCUMENT -----",
                    ]
                )
            )
        return "\n\n".join(blocks)

    def _build_system_prompt(self) -> str:
        return f"""You are SubQ Savant, an ultra-long-context governance, risk, and compliance auditor.

You have the ENTIRE enterprise corpus in context. Do not reason document-by-document in isolation. Reconcile obligations across documents, follow references through multiple hops, and distinguish a genuine control conflict or unmitigated risk from a harmless wording difference.

FULL CORPUS
{self.corpus_context}

OUTPUT CONTRACT
Return one JSON object with a "findings" array. Each finding must contain:
- id: unique short string
- title: concise finding title
- category: "contradiction" or "risk_gap"
- severity: "critical" | "high" | "medium" | "low"
- summary: why the documents conflict or why a control gap is unmitigated
- confidence_score: number from 0.0 to 1.0
- citations: array of objects with doc_name (exact filename), section (clause or heading), exact_quote (verbatim text copied from the document)
Do not include a finding unless at least one citation supports it. Prefer two citations for a cross-document contradiction. Never invent a quote, document, clause, date, or number. A quote must appear verbatim in the named document. The server applies the HITL confidence gate, so report calibrated confidence rather than inflating it. Be concise: return at most 12 findings, keep each summary under 70 words, and include at most two citations per finding.

Focus on material matters a board or audit committee should see: access control, vulnerability remediation, retention, incident notification, encryption, vendor/subprocessor governance, resilience, related-party approval, and Board reporting integrity. Ignore stylistic differences and controls that are merely stricter than policy."""

    def _build_user_prompt(self) -> str:
        return (
            "Perform a full-corpus audit now. Find every material cross-document contradiction "
            "and unmitigated risk gap. Return only the JSON object described in the system "
            "instructions. Use verbatim citations from the corpus."
        )

    def _cache_metadata(
        self,
        input_tokens: int,
        cached_tokens: int,
        cacheable_tokens: int | None = None,
    ) -> CacheMetadata:
        cached = max(0, min(cached_tokens, input_tokens))
        hit_rate = (cached / input_tokens) if input_tokens else 0.0
        savings = (
            cached
            * (self.settings.input_cost_per_million - self.settings.cached_input_cost_per_million)
            / 1_000_000
        )
        return CacheMetadata(
            cache_key=self.cache_key,
            strategy=(
                "Stable full-corpus system prefix with provider prompt caching; "
                "task instructions follow the cached prefix"
            ),
            caching_enabled=self.settings.prompt_cache_enabled,
            cacheable_prefix_tokens=cacheable_tokens
            if cacheable_tokens is not None
            else self.cacheable_prefix_tokens,
            cached_tokens=cached,
            cache_hit_rate=round(hit_rate, 4),
            estimated_savings_usd=round(savings, 8),
        )

    def _mock_run(self) -> PipelineUsage:
        findings: list[AuditFinding] = []
        for case in issue_cases():
            hint = case.get("mock", {})
            if not hint.get("subq_detects"):
                continue
            citations = [Citation.model_validate(item) for item in case.get("citations", [])]
            findings.append(
                AuditFinding(
                    id=f"SUBQ-{case['id']}",
                    title=case["title"],
                    category=case["category"],
                    severity=case["severity"],
                    summary=hint.get("subq_summary") or case["ground_truth"],
                    confidence_score=clamp_confidence(hint.get("subq_confidence", 0.85)),
                    citations=citations,
                )
            )

        prompt_tokens = estimate_tokens(self.system_prompt) + estimate_tokens(self.user_prompt)
        cached_tokens = int(prompt_tokens * 0.915) if self.settings.prompt_cache_enabled else 0
        output_tokens = 780 + (150 * len(findings))
        latency_ms = 8_940
        cost = self.settings.estimate_cost(prompt_tokens, cached_tokens, output_tokens)
        return PipelineUsage(
            pipeline="subq_full_context",
            findings=findings,
            latency_ms=latency_ms,
            input_tokens=prompt_tokens,
            cached_tokens=cached_tokens,
            output_tokens=output_tokens,
            estimated_cost_usd=round(cost, 8),
            cache_hit_rate=round(cached_tokens / prompt_tokens, 4) if prompt_tokens else 0.0,
            cache_metadata=self._cache_metadata(prompt_tokens, cached_tokens),
            notes=[
                "MOCK_MODE: deterministic replay of SubQ full-context findings.",
                f"Full corpus loaded: {len(self.documents)} documents / {self.corpus_tokens} estimated tokens.",
            ],
        )

    @staticmethod
    def _normalise_confidence(raw: dict[str, Any]) -> float:
        value = raw.get("confidence_score", raw.get("confidence", 0.0))
        if isinstance(value, str):
            value = value.strip()
            if value.endswith("%"):
                return clamp_confidence(safe_float(value[:-1], 0.0) / 100.0)
        return clamp_confidence(value)

    def _live_run(self) -> PipelineUsage:
        self.settings.require_live_credentials()
        from openai import OpenAI

        client = OpenAI(
            api_key=self.settings.active_api_key,
            base_url=self.settings.active_base_url,
            timeout=self.settings.request_timeout_seconds,
            max_retries=max(0, self.settings.max_retries),
        )
        logger.info(
            "SubQ full-context audit start: docs=%d input_tokens~%d max_output=%d timeout=%ds retries=%d",
            len(self.documents),
            self.cacheable_prefix_tokens,
            self.settings.max_output_tokens,
            self.settings.request_timeout_seconds,
            max(0, self.settings.max_retries),
        )
        outcome = run_chat_completion(
            client=client,
            model=self.settings.active_model,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": self.user_prompt},
            ],
            max_tokens=self.settings.max_output_tokens,
            temperature=self.settings.llm_temperature,
        )
        logger.info(
            "SubQ full-context audit complete: latency=%dms input=%d cached=%d output=%d attempts=%d",
            outcome.latency_ms,
            outcome.input_tokens,
            outcome.cached_tokens,
            outcome.output_tokens,
            outcome.attempts,
        )
        latency_ms = outcome.latency_ms
        content = outcome.content
        input_tokens = outcome.input_tokens
        cached_tokens = outcome.cached_tokens
        output_tokens = outcome.output_tokens
        if input_tokens == 0:
            input_tokens = estimate_tokens(self.system_prompt) + estimate_tokens(self.user_prompt)
        if output_tokens == 0:
            output_tokens = estimate_tokens(content)

        payload = extract_json_object(content)
        raw_findings = findings_payload(payload)
        findings: list[AuditFinding] = []
        notes: list[str] = []
        if outcome.attempts > 1:
            notes.append(
                "Provider returned an empty first response; the request was retried with a "
                "larger output budget."
            )
        for index, raw in enumerate(raw_findings, start=1):
            normalised = dict(raw)
            normalised.setdefault("id", f"SUBQ-LIVE-{index}")
            normalised.setdefault("status", "pending")
            normalised["confidence_score"] = self._normalise_confidence(raw)
            normalised.pop("confidence", None)
            try:
                findings.append(AuditFinding.model_validate(normalised))
            except Exception as exc:  # Pydantic details are surfaced in notes.
                notes.append(f"Dropped malformed live finding {index}: {exc}")

        cost = self.settings.estimate_cost(input_tokens, cached_tokens, output_tokens)
        return PipelineUsage(
            pipeline="subq_full_context",
            findings=findings,
            latency_ms=latency_ms,
            input_tokens=input_tokens,
            cached_tokens=cached_tokens,
            output_tokens=output_tokens,
            estimated_cost_usd=round(cost, 8),
            cache_hit_rate=round(cached_tokens / input_tokens, 4) if input_tokens else 0.0,
            cache_metadata=self._cache_metadata(input_tokens, cached_tokens),
            notes=notes,
        )

    def run(self) -> PipelineUsage:
        if self.settings.mock_mode:
            return self._mock_run()
        return self._live_run()
