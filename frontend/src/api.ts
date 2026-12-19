export type Severity = "critical" | "high" | "medium" | "low";
export type FindingCategory = "contradiction" | "risk_gap";
export type FindingRoute = "board_summary" | "hitl_queue";
export type FindingStatus = "pending" | "approved" | "rejected" | "ticket_created";

export interface Citation {
  doc_name: string;
  section: string;
  exact_quote: string;
}

export interface Finding {
  id: string;
  title: string;
  category: FindingCategory;
  severity: Severity;
  summary: string;
  confidence_score: number;
  route: FindingRoute;
  citations: Citation[];
  status: FindingStatus;
}

export interface TraceEvent {
  id: string;
  timestamp: string;
  step: string;
  tool: string;
  status: "ok" | "error" | "skipped";
  duration_ms: number;
  payload_preview: string;
  tokens_in: number;
  tokens_out: number;
  cached_tokens: number;
  cost_usd: number;
  metadata: Record<string, unknown>;
}

export interface CacheMetadata {
  cache_key: string;
  strategy: string;
  caching_enabled: boolean;
  cacheable_prefix_tokens: number;
  cached_tokens: number;
  cache_hit_rate: number;
  estimated_savings_usd: number;
}

export interface CorpusStats {
  documents: number;
  sections: number;
  chunks: number;
  total_tokens: number;
  total_characters: number;
}

export interface HealthResponse {
  status: "ok";
  mock_mode: boolean;
  mode_label: string;
  provider: string;
  model: string;
  corpus_documents: number;
  prompt_cache_enabled: boolean;
}

export interface AuditRunResponse {
  run_id: string;
  mode: "mock" | "live";
  mode_label: string;
  provider: string;
  findings: Finding[];
  trace: TraceEvent[];
  corpus_stats: CorpusStats;
  cache_metadata: CacheMetadata;
  latency_ms: number;
  started_at: string;
  completed_at: string;
}

export interface EvalResult {
  pipeline: "subq_full_context" | "rag_baseline";
  display_name: string;
  recall: number;
  precision: number;
  citation_grounding: number;
  latency_ms: number;
  total_tokens: number;
  cached_tokens: number;
  cache_hit_rate: number;
  estimated_cost_usd: number;
  true_positives: number;
  false_positives: number;
  false_negatives: number;
  findings_count: number;
  notes: string[];
}

export interface EvalRunResponse {
  run_id: string;
  mode: "mock" | "live";
  mode_label: string;
  results: EvalResult[];
  trace: TraceEvent[];
  findings: Finding[];
  golden_case_count: number;
  evaluated_at: string;
  notes: string[];
}

export interface Ticket {
  id: string;
  finding_id: string;
  title: string;
  severity: Severity;
  owner: string;
  status: "open" | "in_progress" | "closed";
  created_at: string;
  summary: string;
}

export interface TicketResponse {
  ticket: Ticket;
  trace_event: TraceEvent;
}

export interface ReviewResponse {
  finding: Finding;
  message: string;
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api").replace(/\/$/, "");

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...(init?.headers ?? {})
    }
  });
  const raw = await response.text();
  let payload: unknown = null;
  if (raw) {
    try {
      payload = JSON.parse(raw);
    } catch {
      payload = raw;
    }
  }
  if (!response.ok) {
    const detail =
      payload && typeof payload === "object" && "detail" in payload
        ? String((payload as { detail: unknown }).detail)
        : `Request failed with status ${response.status}`;
    throw new ApiError(detail, response.status);
  }
  return payload as T;
}

export const api = {
  baseUrl: API_BASE,

  health(): Promise<HealthResponse> {
    return request<HealthResponse>("/health");
  },

  runAudit(): Promise<AuditRunResponse> {
    return request<AuditRunResponse>("/audit/run", { method: "POST" });
  },

  runEval(): Promise<EvalRunResponse> {
    return request<EvalRunResponse>("/evals/run", { method: "POST" });
  },

  reviewFinding(findingId: string, action: "approve" | "reject"): Promise<ReviewResponse> {
    return request<ReviewResponse>(`/findings/${encodeURIComponent(findingId)}/review`, {
      method: "POST",
      body: JSON.stringify({ action, reviewer: "Board reviewer" })
    });
  },

  createTicket(findingId: string, owner = "GRC Remediation"): Promise<TicketResponse> {
    return request<TicketResponse>("/tickets", {
      method: "POST",
      body: JSON.stringify({ finding_id: findingId, owner })
    });
  }
};
