# Board-Ready Compliance & Contradiction Auditor

A full-stack Forward Deployed Engineer demo for regulated enterprise GRC and audit workflows. It puts **SubQ Savant ultra-long-context auditing** side by side with a conventional **chunked RAG baseline**, adds confidence-gated human review, and scores both pipelines against a planted Golden Dataset.

The core thesis: chunked RAG is optimized for answering a question from a few relevant passages. It is poorly suited to finding a contradiction whose evidence lives in a vendor addendum, a policy, and an audit footnote. SubQ loads the whole corpus, reconciles obligations across documents, and returns grounded findings that a board or audit committee can review.

```
                       +-------------------------------+
                       |      React / Vite UI          |
                       | Findings + HITL | Evals/Trace |
                       +---------------+---------------+
                                       |
                                  REST / JSON
                                       |
+--------------------------------------v--------------------------------------+
| FastAPI Orchestrator                                                        |
|                                                                              |
|  load_corpus -> full_corpus_audit -> policy_lookup -> confidence_gate        |
|                      |                    |                   |              |
|             +--------v--------+   +-------v-------+   +-------v-------+      |
|             | SubQ Savant     |   | MCP toolbox   |   | HITL routing  |      |
|             | full corpus +   |   | policy clause |   | < 0.80 =>     |      |
|             | prompt caching  |   | validation    |   | review queue  |      |
|             +--------+--------+   +---------------+   +-------+-------+      |
|                      |                                        |              |
|             +--------v--------+                     +---------v--------+     |
|             | Chunked RAG     |                     | Ticket creation  |     |
|             | TF-IDF top-k    |                     | POST /api/tickets |     |
|             +--------+--------+                     +------------------+     |
|                      |                                                       |
|             +--------v--------------------------------------------------+    |
|             | Golden Dataset evaluation harness                         |    |
|             | recall / precision / grounding / latency / tokens / cost   |    |
|             +-----------------------------------------------------------+    |
+------------------------------------------------------------------------------+
                                       |
                   10 synthetic GRC documents + 13 controls
```

## What is included

- **10 realistic synthetic GRC documents** in `backend/data/corpus/`: bylaws, SOC 2 policy, SOX control matrix, vendor MSA, vendor addendum, internal audit report, board minutes, board deck, retention policy, and incident playbook.
- **10 planted cross-document issues** plus **3 no-issue decoy controls** in `backend/app/evals/golden_dataset.json`.
- **Strict Pydantic finding contract** with an automatic HITL gate at confidence `< 0.80`.
- **SubQ full-context auditor** with an OpenAI-compatible client, stable cacheable corpus prefix, provider usage extraction, and configurable token pricing.
- **Local chunked-RAG baseline** with section-aware chunks, TF-IDF cosine retrieval, and constrained generation.
- **MCP-style tools**: `full_corpus_audit`, `policy_lookup`, and `create_remediation_ticket`.
- **Executive dashboard** with Board Summary and HITL lanes, expandable verbatim citations, approve/reject/ticket actions, A/B scorecard, and agent trace.
- **MOCK_MODE** enabled by default so the full workflow is demoable without any API key.

## Quick start

### 1. Backend (FastAPI)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

API: `http://localhost:8000`  
Interactive docs: `http://localhost:8000/docs`

### 2. Frontend (React + Vite + Tailwind)

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

The frontend defaults to `http://localhost:8000/api`. To change it, copy `frontend/.env.example` to `frontend/.env` and edit `VITE_API_BASE_URL`.

No API key is needed with the default `MOCK_MODE=true`.

## Configuration

Backend settings live in `backend/.env` (copy from `backend/.env.example`).

| Variable | Default | Purpose |
|---|---|---|
| `MOCK_MODE` | `true` | Deterministic demo pipelines. Set `false` for live model calls. |
| `SUBQ_API_KEY` | empty | Primary live provider credential. |
| `SUBQ_BASE_URL` | `https://api.subq.ai/v1` | OpenAI-compatible SubQ endpoint. Change if your deployment uses another URL. |
| `SUBQ_MODEL` | `subq-savant-1.4` | SubQ model identifier. |
| `OPENAI_API_KEY` | empty | Optional development fallback when `SUBQ_API_KEY` is empty. |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | Fallback OpenAI-compatible endpoint. |
| `OPENAI_FALLBACK_MODEL` | `gpt-4.1-mini` | Fallback model identifier. |
| `SUBQ_PROMPT_CACHE` | `true` | Enables the stable full-corpus prefix and cache metadata. |
| `SUBQ_INPUT_COST_PER_MILLION` | `0.10` | USD per 1M uncached input tokens. |
| `SUBQ_CACHED_INPUT_COST_PER_MILLION` | `0.01` | USD per 1M cached input tokens. |
| `SUBQ_OUTPUT_COST_PER_MILLION` | `0.40` | USD per 1M output tokens. |
| `LLM_TEMPERATURE` | unset | Optional sampling temperature. Omitted by default; some SubQ models accept only `1`. |
| `LLM_MAX_OUTPUT_TOKENS` | `12000` | Output-token budget (not the context window). Must fit alongside input within the model context. |
| `LLM_REQUEST_TIMEOUT_SECONDS` | `240` | Per-request timeout passed to the OpenAI-compatible client. |
| `LLM_MAX_RETRIES` | `0` | SDK transport retries. The auditor also performs one empty-response retry itself. |
| `RAG_TOP_K` | `4` | Chunks retrieved per audit probe in the baseline. |
| `RAG_CHUNK_CHARS` | `900` | Maximum chunk size for the baseline index. |
| `CORS_ORIGINS` | localhost Vite origins | Comma-separated browser origins allowed by FastAPI. |

### MOCK_MODE vs live SubQ

**MOCK_MODE=true (default)** runs deterministic fixture replay for both pipelines. It exercises the real orchestration, Pydantic contracts, HITL routing, ticket creation, API responses, evaluation matching, and dashboard. The SubQ fixture returns 9 of the 10 planted issues with high-quality citations; the RAG fixture returns 4 true positives plus 1 decoy false positive. No network call is made.

**MOCK_MODE=false** requires `SUBQ_API_KEY` (or the OpenAI fallback). The SubQ auditor sends the entire corpus in one stable system prefix followed by the audit task. It records provider-reported cached tokens when the endpoint exposes them through common OpenAI-compatible usage fields (`prompt_tokens_details.cached_tokens`, `cache_read_input_tokens`, or `prompt_cache_hit_tokens`). If the provider does not report cache reads, the dashboard shows a 0% hit rate rather than inventing one. The RAG baseline sends only retrieved chunks.

Live cost is an **estimate** using the rates above, not a provider invoice. Token counts use provider usage when available and a deterministic subword estimate otherwise.

## Golden Dataset

`backend/app/evals/golden_dataset.json` contains 13 controls. Every citation stores the exact filename, section/clause, and verbatim quote. A pytest check verifies every ground-truth quote exists in its named document.

| ID | Expected | Severity | Category | Scenario |
|---|---|---|---|---|
| GC-01 | Issue | high | contradiction | 90-day privileged access reviews vs 180-day vendor cadence |
| GC-02 | Issue | critical | risk_gap | Critical ERP vulnerability in an audit footnote, absent from the Board deck |
| GC-03 | Issue | high | contradiction | 7-year customer-log deletion vs 10-year vendor retention |
| GC-04 | Issue | high | contradiction | 24-hour Board notification vs 72-hour Board direction |
| GC-05 | Issue | critical | risk_gap | Terminated contractors retained access for an average of 47 days |
| GC-06 | Issue | high | risk_gap | SOX access findings aged 118/96 days against a 45-day SLA |
| GC-07 | Issue | high | contradiction | AES-256 at-rest policy vs AES-128 archival backups |
| GC-08 | Issue | high | risk_gap | $1.2M related-party renewal bypassed the Audit Committee |
| GC-09 | Issue | high | risk_gap | 22-hour disaster recovery test reported despite 4-hour/8-hour RTOs |
| GC-10 | Issue | medium | contradiction | Vendor may add subprocessors without the required notice or CISO approval |
| GC-D01 | Decoy | none | decoy | MFA wording differs, but the vendor requirement is stricter |
| GC-D02 | Decoy | none | decoy | SOC 2 bridge-letter windows are aligned |
| GC-D03 | Decoy | none | decoy | Incident-evidence retention is seven years in both documents |

The `mock` hints in the dataset are used **only** when `MOCK_MODE=true`. Live pipelines receive the corpus and task, never the labels. Decoy controls intentionally carry `severity: null` because no finding is expected; the ten planted issues use `critical`, `high`, or `medium`.

## Evaluation methodology

The harness runs both pipelines over the same corpus, then matches each predicted finding to a Golden case using document overlap, verbatim-quote similarity, and category. Unmatched predictions are false positives.

- **Recall** = matched planted issues / 10.
- **Precision** = true positives / (true positives + false positives).
- **Citation Grounding** = share of citations whose document exists and whose quote appears verbatim.
- **Latency** = pipeline-reported end-to-end milliseconds.
- **Total Tokens** = input + output tokens.
- **Cache Hit Rate** = cached input tokens / input tokens.
- **Cost per Audit** = estimated USD using the configured input, cached-input, and output rates.

Representative MOCK_MODE results:

| Pipeline | Recall | Precision | Grounding | Latency | Cache hit | Cost/audit |
|---|---:|---:|---:|---:|---:|---:|
| SubQ full context | 0.90 | 1.00 | 1.00 | 8,940 ms | 91.5% | ~$0.00118 |
| Chunked RAG | 0.40 | 0.80 | 0.909 | 1,860 ms | 0% | ~$0.00121 |

The RAG pipeline is much faster, but it misses six planted issues and raises one false positive on a decoy. The SubQ pipeline pays a latency premium and recovers nine issues with fully grounded citations; prompt caching keeps its estimated cost slightly below the uncached RAG run in this fixture.

## HITL workflow

The Pydantic `AuditFinding` validator enforces the route:

- `confidence_score >= 0.80` may route to `board_summary`.
- `confidence_score < 0.80` is always forced to `hitl_queue`, even if a model or caller supplied `board_summary`.

In the UI, HITL cards expose **Approve**, **Reject**, and **Create Remediation Ticket**. The ticket call creates a `REM-YYYY-NNNN` record and appends its MCP trace event to the trace viewer. Findings and tickets are held in memory for the demo and reset when the API restarts.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Mode, provider, model, corpus count |
| GET | `/api/tools` | MCP-style tool schemas |
| GET | `/api/corpus` | Document inventory and corpus statistics |
| POST | `/api/audit/run` | Full-context SubQ audit with trace |
| POST | `/api/evals/run` | A/B evaluation of SubQ vs RAG |
| GET | `/api/findings` | Current findings and review status |
| POST | `/api/findings/{id}/review` | Approve or reject a finding |
| POST | `/api/tickets` | Create a remediation ticket |
| GET | `/api/tickets` | List created tickets |

Example ticket request:

```json
{"finding_id": "SUBQ-GC-01", "owner": "GRC Remediation"}
```

## Demo walkthrough (5-8 minutes)

1. **Open the dashboard.** Point out the mode badge (`DEMO / MOCK` or `LIVE SUBQ`), corpus size, model, and the auto-loaded audit.
2. **Read the Board Summary lane.** Six high-confidence findings are board-ready. Open a citation on the access-review contradiction and show the exact SOC 2 clause next to the vendor addendum.
3. **Move to the HITL Review Queue.** Three findings are below 80% confidence. Explain that the Pydantic gate makes this impossible to bypass.
4. **Approve one HITL finding.** The status changes immediately. Then click **Create Remediation Ticket** and point out the new ticket ID and appended `create_remediation_ticket` trace.
5. **Click Run A/B Eval vs RAG.** Compare recall, precision, grounding, latency, tokens, cache hit rate, and cost. Explain the RAG failure mode: the two halves of a cross-document contradiction land in different chunks or are never retrieved together.
6. **Open Trace & Cost.** Walk through `load_corpus`, `full_corpus_audit`, `policy_lookup`, and `confidence_gate`. Point out cached tokens and the cache strategy panel.
7. **Close with the deployment story.** In MOCK mode the product is fully demoable. Add `SUBQ_API_KEY` and set `MOCK_MODE=false` to switch both agent paths to live SubQ without changing the UI, contracts, or eval harness.

## Verification

Backend:

```bash
cd backend
source .venv/bin/activate
python -m pytest -q
```

The suite checks corpus loading, verbatim Golden citations, the confidence gate, the A/B evaluation, and the review/ticket workflow.

Frontend:

```bash
cd frontend
npm run build
```

API smoke test:

```bash
curl -s http://localhost:8000/api/health
curl -s -X POST http://localhost:8000/api/audit/run | head
curl -s -X POST http://localhost:8000/api/evals/run | head
```

GitHub Actions runs the backend test suite and the frontend production build on pushes and pull requests via `.github/workflows/ci.yml`.

## Repository layout

```text
backend/
  app/
    main.py              FastAPI routes and CORS
    config.py            Environment, pricing, provider selection
    models.py            Strict Pydantic contracts
    corpus_loader.py     Document parsing, sections, chunks, token estimate
    golden.py            Golden Dataset access
    agents/
      orchestrator.py    Tool coordination, trace, confidence gate, HITL
      subq_auditor.py    Full-corpus SubQ auditor and cache metadata
      rag_baseline.py    TF-IDF top-k RAG baseline
      mcp_tools.py       MCP-style tool schemas and implementations
    evals/
      eval_runner.py     Matching and scoring harness
      golden_dataset.json
  data/corpus/           10 synthetic GRC documents
  tests/test_auditor.py
  requirements.txt
  .env.example
frontend/
  src/
    App.tsx              2-pane executive dashboard
    api.ts               Typed REST client
    components/
      FindingsPane.tsx   Board Summary + HITL queue
      EvalScorecard.tsx  A/B metrics and bars
      TraceViewer.tsx    MCP trace, tokens, cache, cost
  package.json
  index.html
README.md
```

## Design notes and limits

- This is a demo, not a production records system: it has no authentication, durable database, or multi-tenant isolation. Findings and tickets are in-memory.
- Token counts are estimates unless the provider returns usage. SubQ tokenization may differ.
- Prompt-cache behavior depends on the provider and on exact prefix stability. The UI distinguishes provider-reported cache reads from modeled demo values.
- Pricing defaults are configuration values for the demo, not a quote from SubQ.
- Mock behavior intentionally uses the Golden Dataset's scenario hints for a stable demo. The live paths do not import or read those hints.
- The corpus is synthetic. Company, vendor, and individual names are fictional.
