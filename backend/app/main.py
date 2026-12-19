"""FastAPI entrypoint for the Board-Ready Compliance & Contradiction Auditor."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .agents.orchestrator import Orchestrator
from .agents.mcp_tools import MCP_TOOL_DEFINITIONS
from .config import settings
from .corpus_loader import corpus_stats
from .evals.eval_runner import EvalRunner
from .models import (
    AuditFinding,
    AuditRunResponse,
    CorpusDocumentInfo,
    CorpusResponse,
    CorpusStats,
    EvalRunResponse,
    HealthResponse,
    ReviewRequest,
    ReviewResponse,
    Ticket,
    TicketCreate,
    TicketResponse,
)

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Full-context SubQ auditing with confidence-gated HITL review, "
        "MCP-style tools, and a chunked-RAG A/B evaluation harness."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = Orchestrator(settings)
eval_runner = EvalRunner(orchestrator)


@app.get("/", tags=["system"])
def root() -> dict[str, str]:
    return {
        "service": settings.app_name,
        "status": "ok",
        "docs": "/docs",
        "mode": settings.mode_label,
    }


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(
        mock_mode=settings.mock_mode,
        mode_label=settings.mode_label,
        provider=settings.provider_label,
        model=settings.active_model,
        corpus_documents=len(orchestrator.documents),
        prompt_cache_enabled=settings.prompt_cache_enabled,
    )


@app.get("/health", response_model=HealthResponse, include_in_schema=False)
def health_alias() -> HealthResponse:
    """Convenience alias for container and load-balancer health probes."""
    return health()


@app.get("/v1/models", include_in_schema=False)
def openai_compatible_models() -> dict:
    """Compatibility stub for clients that probe an OpenAI-style model list.

    The auditor itself is not an OpenAI proxy; this endpoint exists so local
    tooling can discover the configured model without generating a 404.
    """
    return {
        "object": "list",
        "data": [
            {
                "id": settings.active_model,
                "object": "model",
                "created": 0,
                "owned_by": "subq" if settings.subq_api_key else "local",
            }
        ],
    }


@app.get("/api/tools", tags=["system"])
def tools() -> list[dict]:
    """MCP-style tool schemas available to the orchestrator."""
    return MCP_TOOL_DEFINITIONS


@app.get("/api/corpus", response_model=CorpusResponse, tags=["corpus"])
def corpus() -> CorpusResponse:
    stats = corpus_stats(orchestrator.documents, orchestrator.rag.chunks)
    documents = [
        CorpusDocumentInfo(
            doc_id=document.doc_id,
            file_name=document.file_name,
            title=document.title,
            sections=len(document.sections),
            tokens=document.tokens,
            characters=len(document.raw_text),
        )
        for document in orchestrator.documents
    ]
    return CorpusResponse(
        documents=documents,
        stats=CorpusStats.model_validate(stats),
    )


@app.post("/api/audit/run", response_model=AuditRunResponse, tags=["audit"])
def run_audit() -> AuditRunResponse:
    try:
        return orchestrator.run_audit()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # Live provider/network failures are actionable to the UI.
        raise HTTPException(status_code=502, detail=f"Audit pipeline failed: {exc}") from exc


@app.post("/api/evals/run", response_model=EvalRunResponse, tags=["evaluation"])
def run_evaluation() -> EvalRunResponse:
    try:
        return eval_runner.run()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Evaluation failed: {exc}") from exc


@app.get("/api/findings", response_model=list[AuditFinding], tags=["audit"])
def list_findings() -> list[AuditFinding]:
    return orchestrator.list_findings()


@app.post("/api/findings/{finding_id}/review", response_model=ReviewResponse, tags=["audit"])
def review_finding(finding_id: str, request: ReviewRequest) -> ReviewResponse:
    try:
        return orchestrator.review_finding(finding_id, request)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown finding: {finding_id}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/tickets", response_model=TicketResponse, tags=["tickets"])
def create_ticket(request: TicketCreate) -> TicketResponse:
    try:
        return orchestrator.create_ticket(request.finding_id, request.owner)
    except KeyError as exc:
        raise HTTPException(
            status_code=404, detail=f"Unknown finding: {request.finding_id}"
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/tickets", response_model=list[Ticket], tags=["tickets"])
def list_tickets() -> list[Ticket]:
    return orchestrator.list_tickets()
