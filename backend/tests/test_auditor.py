from __future__ import annotations

from types import SimpleNamespace

from app.agents.orchestrator import Orchestrator
from app.agents.rag_baseline import RAGBaseline
from app.agents.subq_auditor import SubQAuditor
from app.agents.common import run_chat_completion
from app.config import Settings
from app.corpus_loader import document_map, load_corpus, quote_is_grounded
from app.evals.eval_runner import EvalRunner
from app.golden import golden_cases
from app.models import AuditFinding, Citation, ReviewRequest


def test_corpus_has_expected_documents() -> None:
    documents = load_corpus()
    assert len(documents) == 10
    assert all(document.sections for document in documents)


def test_every_golden_citation_is_verbatim() -> None:
    documents = document_map(load_corpus())
    cases = golden_cases()
    assert len(cases) == 13
    assert sum(1 for case in cases if case["expected_issue"]) == 10
    assert sum(1 for case in cases if case["category"] == "decoy") == 3
    for case in cases:
        if case["expected_issue"]:
            assert case["severity"] in {"critical", "high", "medium"}
        for citation in case["citations"]:
            assert citation["doc_name"] in case["documents"]
            document = documents[citation["doc_name"]]
            assert quote_is_grounded(document, citation["exact_quote"]), (
                f"{case['id']} citation is not verbatim in {citation['doc_name']}"
            )


def test_confidence_gate_forces_hitl() -> None:
    finding = AuditFinding(
        id="F-1",
        title="Low confidence finding",
        category="contradiction",
        severity="high",
        summary="A sufficiently detailed summary for validation.",
        confidence_score=0.62,
        route="board_summary",
        citations=[
            Citation(
                doc_name="02_soc2_security_policy.md",
                section="AC-06",
                exact_quote="Privileged access for administrative and production roles",
            )
        ],
    )
    assert finding.route == "hitl_queue"


def test_mock_ab_evaluation_beats_rag() -> None:
    orchestrator = Orchestrator(Settings(mock_mode=True))
    result = EvalRunner(orchestrator).run()
    by_pipeline = {item.pipeline: item for item in result.results}

    subq = by_pipeline["subq_full_context"]
    rag = by_pipeline["rag_baseline"]

    assert subq.recall >= 0.9
    assert rag.recall < subq.recall
    assert subq.precision >= rag.precision
    assert subq.citation_grounding > rag.citation_grounding
    assert subq.cache_hit_rate > 0.8
    assert rag.cache_hit_rate == 0.0
    assert result.golden_case_count == 13


def test_audit_hitl_and_ticket_workflow() -> None:
    orchestrator = Orchestrator(Settings(mock_mode=True))
    audit = orchestrator.run_audit()
    assert audit.findings
    assert all(
        finding.route == "hitl_queue"
        for finding in audit.findings
        if finding.confidence_score < 0.80
    )
    hitl = next(finding for finding in audit.findings if finding.route == "hitl_queue")

    reviewed = orchestrator.review_finding(
        hitl.id, ReviewRequest(action="approve", reviewer="Test Reviewer")
    )
    assert reviewed.finding.status == "approved"

    ticketed = orchestrator.create_ticket(hitl.id, "GRC Remediation")
    assert ticketed.ticket.finding_id == hitl.id
    assert ticketed.trace_event.tool == "create_remediation_ticket"
    stored = {finding.id: finding for finding in orchestrator.list_findings()}
    assert stored[hitl.id].status == "ticket_created"


def test_live_requests_omit_temperature_by_default(monkeypatch) -> None:
    calls: list[dict] = []

    class FakeCompletions:
        def create(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content='{"findings": []}')
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=100, completion_tokens=20),
            )

    class FakeOpenAI:
        def __init__(self, *args, **kwargs) -> None:
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr("openai.OpenAI", FakeOpenAI)
    settings = Settings(mock_mode=False, subq_api_key="test-key", llm_temperature=None)

    SubQAuditor(settings).run()
    RAGBaseline(settings).run()

    assert len(calls) == 2
    assert all("temperature" not in call for call in calls)


def test_empty_completion_retries_with_larger_budget() -> None:
    calls: list[dict] = []

    class FakeCompletions:
        def create(self, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                return SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(content=None),
                            finish_reason="length",
                        )
                    ],
                    usage=SimpleNamespace(prompt_tokens=100, completion_tokens=90),
                )
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content='{"findings": []}'),
                        finish_reason="stop",
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=110, completion_tokens=12),
            )

    class FakeClient:
        def __init__(self) -> None:
            self.chat = SimpleNamespace(completions=FakeCompletions())

    outcome = run_chat_completion(
        client=FakeClient(),
        model="test-model",
        messages=[{"role": "user", "content": "Find issues."}],
        max_tokens=1_000,
    )

    assert outcome.attempts == 2
    assert outcome.content == '{"findings": []}'
    assert calls[0]["max_tokens"] == 1_000
    assert calls[1]["max_tokens"] == 12_000
    assert "previous response was empty" in calls[1]["messages"][-1]["content"]
