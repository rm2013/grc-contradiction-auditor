import type { EvalResult } from "../api";

interface EvalScorecardProps {
  results: EvalResult[];
  loading: boolean;
  modeLabel: string;
  goldenCaseCount: number;
}

type MetricKey =
  | "recall"
  | "precision"
  | "citation_grounding"
  | "latency_ms"
  | "total_tokens"
  | "cache_hit_rate"
  | "estimated_cost_usd";

interface MetricDefinition {
  key: MetricKey;
  label: string;
  hint: string;
  lowerIsBetter?: boolean;
  format: (value: number) => string;
}

function pct(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

function ms(value: number): string {
  return `${Math.round(value).toLocaleString("en-US")} ms`;
}

function tokens(value: number): string {
  return Math.round(value).toLocaleString("en-US");
}

function usd(value: number): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 4,
    maximumFractionDigits: 6
  }).format(value);
}

const METRICS: MetricDefinition[] = [
  { key: "recall", label: "Recall", hint: "Planted issues recovered", format: pct },
  { key: "precision", label: "Precision", hint: "Of raised findings, share correct", format: pct },
  {
    key: "citation_grounding",
    label: "Citation Grounding",
    hint: "Verbatim, resolvable citations",
    format: pct
  },
  {
    key: "latency_ms",
    label: "Latency",
    hint: "End-to-end audit time",
    lowerIsBetter: true,
    format: ms
  },
  {
    key: "total_tokens",
    label: "Total Tokens",
    hint: "Input + output",
    lowerIsBetter: true,
    format: tokens
  },
  {
    key: "cache_hit_rate",
    label: "Cache Hit Rate",
    hint: "Cached prompt share",
    format: pct
  },
  {
    key: "estimated_cost_usd",
    label: "Cost per Audit",
    hint: "Estimated provider charge",
    lowerIsBetter: true,
    format: usd
  }
];

function valueFor(result: EvalResult | undefined, key: MetricKey): number {
  if (!result) return 0;
  return result[key];
}

function winnerIsSubq(subq: EvalResult | undefined, rag: EvalResult | undefined, metric: MetricDefinition): boolean {
  if (!subq || !rag) return false;
  const subqValue = valueFor(subq, metric.key);
  const ragValue = valueFor(rag, metric.key);
  if (metric.lowerIsBetter) return subqValue < ragValue;
  return subqValue > ragValue;
}

function MetricBar({
  label,
  value,
  max,
  tone
}: {
  label: string;
  value: number;
  max: number;
  tone: "accent" | "teal";
}) {
  const width = max <= 0 ? 0 : Math.max(3, (value / max) * 100);
  const fill = tone === "accent" ? "bg-accent" : "bg-teal";
  return (
    <div className="flex items-center gap-2">
      <span className="w-9 shrink-0 text-[9px] font-bold uppercase tracking-[0.1em] text-muted">
        {label}
      </span>
      <div className="h-2 flex-1 overflow-hidden rounded-full bg-elevated">
        <div
          className={`h-full origin-left animate-bar-grow rounded-full ${fill}`}
          style={{ width: `${width}%` }}
        />
      </div>
    </div>
  );
}

export default function EvalScorecard({
  results,
  loading,
  modeLabel,
  goldenCaseCount
}: EvalScorecardProps) {
  const subq = results.find((result) => result.pipeline === "subq_full_context");
  const rag = results.find((result) => result.pipeline === "rag_baseline");
  const hasResults = Boolean(subq && rag);

  return (
    <section className="panel overflow-hidden">
      <header className="border-b border-line px-4 py-4 sm:px-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-teal/10 text-teal">
                <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
                  <path
                    d="M3 16V9m4.5 7V4.5M12 16v-5m4.5 5V7"
                    stroke="currentColor"
                    strokeWidth="1.7"
                    strokeLinecap="round"
                  />
                </svg>
              </span>
              <h2 className="text-[15px] font-semibold tracking-[-0.01em]">A/B Evaluation</h2>
            </div>
            <p className="mt-1 text-[11.5px] text-muted">
              SubQ full-context vs chunked RAG on the Golden Dataset.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="rounded-md border border-line bg-elevated px-2 py-1 text-[10px] font-semibold text-muted">
              {goldenCaseCount || 13} controls
            </span>
            <span className="rounded-md border border-accent/25 bg-accent-soft px-2 py-1 text-[10px] font-semibold text-accent">
              {modeLabel}
            </span>
          </div>
        </div>
      </header>

      {loading && !hasResults && (
        <div className="space-y-4 p-5" aria-label="Running evaluation">
          <div className="grid grid-cols-2 gap-3">
            <div className="h-20 animate-pulse rounded-xl bg-elevated" />
            <div className="h-20 animate-pulse rounded-xl bg-elevated" />
          </div>
          {[0, 1, 2, 3].map((index) => (
            <div key={index} className="h-9 animate-pulse rounded-lg bg-elevated" />
          ))}
        </div>
      )}

      {!loading && !hasResults && (
        <div className="flex min-h-[24rem] flex-col items-center justify-center px-6 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-full border border-line bg-elevated text-teal">
            <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" aria-hidden="true">
              <path
                d="M5 19V11m4.7 8V5m4.6 14v-6m4.7 6V8"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
              />
            </svg>
          </div>
          <h3 className="mt-3 text-sm font-semibold">No evaluation in this session</h3>
          <p className="mt-1 max-w-sm text-[11.5px] leading-relaxed text-muted">
            Run <span className="font-medium text-ink">A/B Eval vs RAG</span> to score both
            pipelines for recall, precision, grounding, latency, tokens, cache hits, and cost.
          </p>
        </div>
      )}

      {hasResults && (
        <div className="space-y-5 p-4 sm:p-5">
          <div className="grid grid-cols-3 gap-2">
            <div className="rounded-xl border border-line bg-elevated/70 p-3">
              <div className="text-[9px] font-bold uppercase tracking-[0.13em] text-muted">
                Recall delta
              </div>
              <div className="mt-1 font-mono text-xl font-semibold text-accent">
                +{Math.round(((subq?.recall ?? 0) - (rag?.recall ?? 0)) * 100)} pts
              </div>
              <div className="mt-0.5 text-[10px] text-muted">cross-doc recovery</div>
            </div>
            <div className="rounded-xl border border-line bg-elevated/70 p-3">
              <div className="text-[9px] font-bold uppercase tracking-[0.13em] text-muted">
                Grounding
              </div>
              <div className="mt-1 font-mono text-xl font-semibold text-teal">
                {pct(subq?.citation_grounding ?? 0)}
              </div>
              <div className="mt-0.5 text-[10px] text-muted">verbatim citations</div>
            </div>
            <div className="rounded-xl border border-line bg-elevated/70 p-3">
              <div className="text-[9px] font-bold uppercase tracking-[0.13em] text-muted">
                Cache hit
              </div>
              <div className="mt-1 font-mono text-xl font-semibold text-success">
                {pct(subq?.cache_hit_rate ?? 0)}
              </div>
              <div className="mt-0.5 text-[10px] text-muted">long-context reuse</div>
            </div>
          </div>

          <div className="overflow-hidden rounded-xl border border-line">
            <table className="w-full border-collapse text-left">
              <thead>
                <tr className="border-b border-line bg-elevated/70 text-[9px] uppercase tracking-[0.12em] text-muted">
                  <th className="px-3 py-2.5 font-bold">Metric</th>
                  <th className="px-2 py-2.5 text-right font-bold text-accent">
                    <span className="inline-flex items-center gap-1.5">
                      <span className="h-1.5 w-1.5 rounded-full bg-accent" />
                      SubQ
                    </span>
                  </th>
                  <th className="px-2 py-2.5 text-right font-bold text-muted">
                    <span className="inline-flex items-center gap-1.5">
                      <span className="h-1.5 w-1.5 rounded-full bg-teal" />
                      RAG
                    </span>
                  </th>
                  <th className="px-3 py-2.5 text-right font-bold">Edge</th>
                </tr>
              </thead>
              <tbody>
                {METRICS.map((metric) => {
                  const subqValue = valueFor(subq, metric.key);
                  const ragValue = valueFor(rag, metric.key);
                  const subqWins = winnerIsSubq(subq, rag, metric);
                  return (
                    <tr key={metric.key} className="border-b border-line/70 last:border-0">
                      <td className="px-3 py-2.5">
                        <div className="text-[11.5px] font-semibold text-ink">{metric.label}</div>
                        <div className="text-[9.5px] text-muted">{metric.hint}</div>
                      </td>
                      <td
                        className={`px-2 py-2.5 text-right font-mono text-[11.5px] ${
                          subqWins ? "font-bold text-accent" : "text-ink"
                        }`}
                      >
                        {metric.format(subqValue)}
                      </td>
                      <td
                        className={`px-2 py-2.5 text-right font-mono text-[11.5px] ${
                          !subqWins && subqValue !== ragValue ? "font-bold text-teal" : "text-muted"
                        }`}
                      >
                        {metric.format(ragValue)}
                      </td>
                      <td className="px-3 py-2.5 text-right text-[9px] font-semibold uppercase tracking-[0.08em]">
                        {subqValue === ragValue ? (
                          <span className="text-muted">tie</span>
                        ) : subqWins ? (
                          <span className="text-accent">SubQ</span>
                        ) : (
                          <span className="text-teal">RAG</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="rounded-xl border border-line bg-elevated/40 p-3.5">
            <div className="flex items-center justify-between">
              <h3 className="text-[10px] font-bold uppercase tracking-[0.14em] text-muted">
                Normalized comparison
              </h3>
              <div className="flex items-center gap-3 text-[9px] font-semibold uppercase tracking-[0.1em] text-muted">
                <span className="inline-flex items-center gap-1">
                  <span className="h-1.5 w-1.5 rounded-full bg-accent" /> SubQ
                </span>
                <span className="inline-flex items-center gap-1">
                  <span className="h-1.5 w-1.5 rounded-full bg-teal" /> RAG
                </span>
              </div>
            </div>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              {METRICS.map((metric) => {
                const subqValue = valueFor(subq, metric.key);
                const ragValue = valueFor(rag, metric.key);
                const max = Math.max(subqValue, ragValue);
                return (
                  <div key={metric.key} className="space-y-1.5">
                    <div className="flex items-center justify-between text-[9.5px] text-muted">
                      <span>{metric.label}</span>
                      <span>{metric.lowerIsBetter ? "lower is better" : "higher is better"}</span>
                    </div>
                    <MetricBar label="SubQ" value={subqValue} max={max} tone="accent" />
                    <MetricBar label="RAG" value={ragValue} max={max} tone="teal" />
                  </div>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 text-[10px]">
            <div className="rounded-lg border border-line px-3 py-2.5">
              <div className="font-bold uppercase tracking-[0.12em] text-accent">SubQ matches</div>
              <div className="mt-1 font-mono text-[11px] text-muted">
                TP {subq?.true_positives} · FP {subq?.false_positives} · FN {subq?.false_negatives}
              </div>
            </div>
            <div className="rounded-lg border border-line px-3 py-2.5">
              <div className="font-bold uppercase tracking-[0.12em] text-teal">RAG matches</div>
              <div className="mt-1 font-mono text-[11px] text-muted">
                TP {rag?.true_positives} · FP {rag?.false_positives} · FN {rag?.false_negatives}
              </div>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
