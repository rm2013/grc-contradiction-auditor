import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "./api";
import type {
  CacheMetadata,
  CorpusStats,
  EvalResult,
  Finding,
  HealthResponse,
  TraceEvent
} from "./api";
import EvalScorecard from "./components/EvalScorecard";
import FindingsPane from "./components/FindingsPane";
import TraceViewer from "./components/TraceViewer";

type RightTab = "scorecard" | "trace";
type Theme = "dark" | "light";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "An unexpected error occurred.";
}

function Spinner({ className = "" }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={`inline-block h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-r-transparent ${className}`}
    />
  );
}

function BrandMark() {
  return (
    <div className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-accent/30 bg-accent-soft text-accent shadow-panel">
      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" aria-hidden="true">
        <path
          d="M12 2.8 20 7v6.1c0 4-3.2 6.8-8 8.1-4.8-1.3-8-4.1-8-8.1V7l8-4.2Z"
          stroke="currentColor"
          strokeWidth="1.5"
        />
        <path
          d="m8.4 12.1 2.3 2.3 4.9-5"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span className="absolute -right-1 -top-1 h-2 w-2 rounded-full bg-teal ring-2 ring-surface" />
    </div>
  );
}

export default function App() {
  const [theme, setTheme] = useState<Theme>(() => {
    const saved = localStorage.getItem("grc-theme");
    return saved === "light" ? "light" : "dark";
  });
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [modeLabel, setModeLabel] = useState("CONNECTING");
  const [findings, setFindings] = useState<Finding[]>([]);
  const [trace, setTrace] = useState<TraceEvent[]>([]);
  const [cacheMetadata, setCacheMetadata] = useState<CacheMetadata | null>(null);
  const [evalResults, setEvalResults] = useState<EvalResult[]>([]);
  const [goldenCaseCount, setGoldenCaseCount] = useState(13);
  const [corpusStats, setCorpusStats] = useState<CorpusStats | null>(null);
  const [rightTab, setRightTab] = useState<RightTab>("trace");
  const [loadingAudit, setLoadingAudit] = useState(false);
  const [loadingEval, setLoadingEval] = useState(false);
  const [pendingAction, setPendingAction] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [lastRunId, setLastRunId] = useState<string | null>(null);
  const [busySince, setBusySince] = useState<number | null>(null);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const booted = useRef(false);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    localStorage.setItem("grc-theme", theme);
  }, [theme]);

  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(null), 5000);
    return () => window.clearTimeout(timer);
  }, [notice]);

  useEffect(() => {
    if (busySince === null) {
      setElapsedSeconds(0);
      return;
    }
    const tick = () => setElapsedSeconds(Math.floor((Date.now() - busySince) / 1000));
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [busySince]);

  const runAudit = useCallback(async () => {
    setLoadingAudit(true);
    setBusySince(Date.now());
    setError(null);
    try {
      const data = await api.runAudit();
      setFindings(data.findings);
      setTrace(data.trace);
      setCacheMetadata(data.cache_metadata);
      setCorpusStats(data.corpus_stats);
      setModeLabel(data.mode_label);
      setLastRunId(data.run_id);
      setRightTab("trace");
    } catch (runError) {
      setError(errorMessage(runError));
    } finally {
      setLoadingAudit(false);
      setBusySince(null);
    }
  }, []);

  const runEval = useCallback(async () => {
    setLoadingEval(true);
    setBusySince(Date.now());
    setError(null);
    try {
      const data = await api.runEval();
      setEvalResults(data.results);
      setGoldenCaseCount(data.golden_case_count);
      setFindings(data.findings);
      setTrace(data.trace);
      setCacheMetadata(null);
      setModeLabel(data.mode_label);
      setLastRunId(data.run_id);
      setRightTab("scorecard");
    } catch (runError) {
      setError(errorMessage(runError));
    } finally {
      setLoadingEval(false);
      setBusySince(null);
    }
  }, []);

  useEffect(() => {
    if (booted.current) return;
    booted.current = true;
    void (async () => {
      try {
        const status = await api.health();
        setHealth(status);
        setModeLabel(status.mode_label);
      } catch {
        // The audit call below surfaces a single actionable connection error.
      }
      await runAudit();
    })();
  }, [runAudit]);

  const handleReview = useCallback(async (findingId: string, action: "approve" | "reject") => {
    setPendingAction(`${findingId}:${action}`);
    setError(null);
    try {
      const response = await api.reviewFinding(findingId, action);
      setFindings((current) =>
        current.map((finding) => (finding.id === findingId ? response.finding : finding))
      );
      setNotice(response.message);
    } catch (reviewError) {
      setError(errorMessage(reviewError));
    } finally {
      setPendingAction(null);
    }
  }, []);

  const handleTicket = useCallback(async (findingId: string) => {
    setPendingAction(`${findingId}:ticket`);
    setError(null);
    try {
      const response = await api.createTicket(findingId);
      setFindings((current) =>
        current.map((finding) =>
          finding.id === findingId ? { ...finding, status: "ticket_created" } : finding
        )
      );
      setTrace((current) => [...current, response.trace_event]);
      setNotice(`Remediation ticket ${response.ticket.id} created and assigned to ${response.ticket.owner}.`);
    } catch (ticketError) {
      setError(errorMessage(ticketError));
    } finally {
      setPendingAction(null);
    }
  }, []);

  const busy = loadingAudit || loadingEval;
  const isMock = health?.mock_mode ?? !modeLabel.startsWith("LIVE");
  const provider = health?.provider ?? "SubQ Savant · OpenAI-compatible";

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-30 border-b border-line bg-canvas/85 backdrop-blur-xl">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center gap-x-4 gap-y-3 px-3 py-3 sm:px-5">
          <div className="flex min-w-0 items-center gap-3">
            <BrandMark />
            <div className="min-w-0">
              <h1 className="truncate text-[15px] font-semibold tracking-[-0.02em] sm:text-base">
                Board-Ready Compliance{" "}
                <span className="text-muted">&</span> Contradiction Auditor
              </h1>
              <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[10px] text-muted">
                <span className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-1.5 py-0.5 font-semibold uppercase tracking-[0.1em]">
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${isMock ? "bg-warning" : "bg-success"} ${
                      modeLabel === "CONNECTING" ? "animate-pulse-soft" : ""
                    }`}
                  />
                  {modeLabel}
                </span>
                <span className="hidden sm:inline">{provider}</span>
              </div>
            </div>
          </div>

          <div className="ml-auto flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-surface text-muted transition hover:border-accent/30 hover:text-ink"
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            >
              {theme === "dark" ? (
                <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
                  <circle cx="10" cy="10" r="3.2" stroke="currentColor" strokeWidth="1.5" />
                  <path
                    d="M10 2.5v1.6M10 15.9v1.6M2.5 10h1.6M15.9 10h1.6M4.7 4.7l1.1 1.1m8.4 8.4 1.1 1.1m0-10.6-1.1 1.1m-8.4 8.4-1.1 1.1"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeLinecap="round"
                  />
                </svg>
              ) : (
                <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
                  <path
                    d="M16.8 12.4A7.1 7.1 0 0 1 7.6 3.2a7.1 7.1 0 1 0 9.2 9.2Z"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeLinejoin="round"
                  />
                </svg>
              )}
            </button>

            <button
              type="button"
              onClick={() => void runAudit()}
              disabled={busy}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-accent px-3 text-[11px] font-semibold text-white shadow-panel transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loadingAudit ? <Spinner /> : <span aria-hidden="true">▶</span>}
              Run Full Audit
            </button>
            <button
              type="button"
              onClick={() => void runEval()}
              disabled={busy}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-accent/30 bg-accent-soft px-3 text-[11px] font-semibold text-accent transition hover:border-accent/60 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loadingEval ? <Spinner /> : <span aria-hidden="true">⇄</span>}
              Run A/B Eval vs RAG
            </button>
          </div>
        </div>

        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center gap-x-5 gap-y-1 border-t border-line/70 px-3 py-1.5 text-[9.5px] uppercase tracking-[0.1em] text-muted sm:px-5">
          <span>
            Corpus{" "}
            <span className="font-mono text-ink">
              {corpusStats?.documents ?? health?.corpus_documents ?? 10} docs
            </span>
          </span>
          <span>
            Context{" "}
            <span className="font-mono text-ink">
              {(corpusStats?.total_tokens ?? 0).toLocaleString("en-US")} tok
            </span>
          </span>
          <span>
            Golden set <span className="font-mono text-ink">{goldenCaseCount} controls</span>
          </span>
          <span className="hidden sm:inline">
            Model <span className="font-mono text-ink">{health?.model ?? "subq-savant-1.4"}</span>
          </span>
          <span className="ml-auto hidden font-mono text-[9px] normal-case tracking-normal md:inline">
            {lastRunId ?? "awaiting first run"}
          </span>
        </div>
      </header>

      <main className="mx-auto max-w-[1600px] px-3 pb-8 pt-4 sm:px-5">
        {busy && (
          <div
            aria-live="polite"
            className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-xl border border-accent/25 bg-accent-soft/60 px-3 py-2.5 text-[11.5px] text-accent"
          >
            <Spinner />
            <span className="font-semibold">
              {loadingAudit
                ? "SubQ is reconciling the full corpus"
                : "Scoring SubQ against the chunked-RAG baseline"}
            </span>
            <span className="text-muted">
              {loadingAudit
                ? `${corpusStats?.documents ?? health?.corpus_documents ?? 10} documents in one context window`
                : `${goldenCaseCount} Golden Dataset controls`}
            </span>
            <span className="ml-auto font-mono text-[11px] text-ink">
              {elapsedSeconds}s elapsed
            </span>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="mb-3 flex items-start gap-2 rounded-xl border border-danger/30 bg-danger/10 px-3 py-2.5 text-[11.5px] text-danger"
          >
            <span aria-hidden="true" className="mt-0.5 font-bold">
              !
            </span>
            <span className="flex-1 leading-relaxed">{error}</span>
            <button
              type="button"
              onClick={() => setError(null)}
              className="rounded px-1 text-danger/70 hover:text-danger"
              aria-label="Dismiss error"
            >
              ×
            </button>
          </div>
        )}

        {notice && (
          <div
            role="status"
            className="mb-3 flex items-start gap-2 rounded-xl border border-success/30 bg-success/10 px-3 py-2.5 text-[11.5px] text-success"
          >
            <span aria-hidden="true" className="mt-0.5">
              ✓
            </span>
            <span className="flex-1 leading-relaxed">{notice}</span>
            <button
              type="button"
              onClick={() => setNotice(null)}
              className="rounded px-1 text-success/70 hover:text-success"
              aria-label="Dismiss notification"
            >
              ×
            </button>
          </div>
        )}

        <div className="grid items-start gap-4 xl:grid-cols-2">
          <div className="xl:sticky xl:top-[92px] xl:h-[calc(100vh-112px)]">
            <FindingsPane
              findings={findings}
              loading={loadingAudit || loadingEval}
              pendingAction={pendingAction}
              onReview={(findingId, action) => void handleReview(findingId, action)}
              onCreateTicket={(findingId) => void handleTicket(findingId)}
            />
          </div>

          <div className="space-y-3 xl:h-[calc(100vh-112px)] xl:overflow-y-auto xl:pr-1">
            <div className="flex items-center gap-1 rounded-xl border border-line bg-surface p-1 shadow-panel">
              <button
                type="button"
                onClick={() => setRightTab("scorecard")}
                aria-pressed={rightTab === "scorecard"}
                className={`flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-2 text-[11px] font-semibold transition ${
                  rightTab === "scorecard"
                    ? "bg-elevated text-ink shadow-sm"
                    : "text-muted hover:text-ink"
                }`}
              >
                <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" fill="none" aria-hidden="true">
                  <path
                    d="M2.5 13.5V9m3.6 4.5V5m3.5 8.5V7.2m3.9 6.3V2.5"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeLinecap="round"
                  />
                </svg>
                A/B Scorecard
                <span className="rounded-full bg-teal/10 px-1.5 py-0.5 font-mono text-[9px] text-teal">
                  {evalResults.length || "–"}
                </span>
              </button>
              <button
                type="button"
                onClick={() => setRightTab("trace")}
                aria-pressed={rightTab === "trace"}
                className={`flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-2 text-[11px] font-semibold transition ${
                  rightTab === "trace"
                    ? "bg-elevated text-ink shadow-sm"
                    : "text-muted hover:text-ink"
                }`}
              >
                <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" fill="none" aria-hidden="true">
                  <path
                    d="M3 4h10M3 8h7m-7 4h9"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeLinecap="round"
                  />
                </svg>
                Trace & Cost
                <span className="rounded-full bg-warning/10 px-1.5 py-0.5 font-mono text-[9px] text-warning">
                  {trace.length || "–"}
                </span>
              </button>
            </div>

            {rightTab === "scorecard" ? (
              <EvalScorecard
                results={evalResults}
                loading={loadingEval}
                modeLabel={modeLabel}
                goldenCaseCount={goldenCaseCount}
              />
            ) : (
              <TraceViewer
                events={trace}
                cacheMetadata={cacheMetadata}
                modeLabel={modeLabel}
              />
            )}
          </div>
        </div>

        <footer className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line pt-3 text-[9.5px] uppercase tracking-[0.1em] text-muted">
          <span>SubQ Savant · ultra-long-context GRC audit</span>
          <span className="text-line">/</span>
          <span>Prompt-cached full corpus</span>
          <span className="text-line">/</span>
          <span>Confidence-gated HITL</span>
          <span className="text-line">/</span>
          <span>Golden Dataset A/B evaluation</span>
          <span className="ml-auto normal-case tracking-normal">API {api.baseUrl}</span>
        </footer>
      </main>
    </div>
  );
}
