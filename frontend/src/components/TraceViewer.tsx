import { useMemo, useState } from "react";
import type { CacheMetadata, TraceEvent } from "../api";

interface TraceViewerProps {
  events: TraceEvent[];
  cacheMetadata?: CacheMetadata | null;
  modeLabel: string;
}

function fmtDuration(value: number): string {
  if (value >= 1000) return `${(value / 1000).toFixed(2)} s`;
  return `${value} ms`;
}

function fmtNumber(value: number): string {
  return Math.round(value).toLocaleString("en-US");
}

function fmtCost(value: number): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 4,
    maximumFractionDigits: 6
  }).format(value);
}

function clock(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return "--:--:--";
  return parsed.toLocaleTimeString("en-US", {
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit"
  });
}

function toolGlyph(tool: string): string {
  if (tool.includes("subq") || tool.includes("full_corpus")) return "SQ";
  if (tool.includes("policy")) return "PL";
  if (tool.includes("ticket")) return "TK";
  if (tool.includes("confidence")) return "CG";
  if (tool.includes("rag")) return "RG";
  if (tool.includes("load")) return "LC";
  return "MCP";
}

export default function TraceViewer({ events, cacheMetadata, modeLabel }: TraceViewerProps) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  const totals = useMemo(
    () =>
      events.reduce(
        (acc, event) => ({
          duration: acc.duration + event.duration_ms,
          tokensIn: acc.tokensIn + event.tokens_in,
          tokensOut: acc.tokensOut + event.tokens_out,
          cached: acc.cached + event.cached_tokens,
          cost: acc.cost + event.cost_usd
        }),
        { duration: 0, tokensIn: 0, tokensOut: 0, cached: 0, cost: 0 }
      ),
    [events]
  );

  const cacheHitRate = totals.tokensIn > 0 ? totals.cached / totals.tokensIn : 0;

  function toggle(id: string) {
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  return (
    <section className="panel overflow-hidden">
      <header className="border-b border-line px-4 py-4 sm:px-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-warning/10 text-warning">
                <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
                  <path
                    d="M4 5h12M4 10h8m-8 5h10M15 8.5 17 10l-2 1.5"
                    stroke="currentColor"
                    strokeWidth="1.6"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </span>
              <h2 className="text-[15px] font-semibold tracking-[-0.01em]">Agent & MCP Trace</h2>
            </div>
            <p className="mt-1 text-[11.5px] text-muted">
              Chronological tool calls, context reuse, and cost attribution.
            </p>
          </div>
          <span className="rounded-md border border-line bg-elevated px-2 py-1 text-[10px] font-semibold text-muted">
            {modeLabel}
          </span>
        </div>
      </header>

      {events.length === 0 ? (
        <div className="flex min-h-[24rem] flex-col items-center justify-center px-6 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-full border border-line bg-elevated text-warning">
            <span className="font-mono text-xs font-bold">MCP</span>
          </div>
          <h3 className="mt-3 text-sm font-semibold">No trace captured</h3>
          <p className="mt-1 max-w-sm text-[11.5px] leading-relaxed text-muted">
            Run an audit or evaluation to inspect tool latency, token usage, cache hits, and
            estimated cost.
          </p>
        </div>
      ) : (
        <div className="p-4 sm:p-5">
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <div className="rounded-lg border border-line bg-elevated/60 px-3 py-2.5">
              <div className="text-[9px] font-bold uppercase tracking-[0.12em] text-muted">Events</div>
              <div className="mt-1 font-mono text-base font-semibold">{events.length}</div>
            </div>
            <div className="rounded-lg border border-line bg-elevated/60 px-3 py-2.5">
              <div className="text-[9px] font-bold uppercase tracking-[0.12em] text-muted">Span</div>
              <div className="mt-1 font-mono text-base font-semibold">
                {fmtDuration(totals.duration)}
              </div>
            </div>
            <div className="rounded-lg border border-line bg-elevated/60 px-3 py-2.5">
              <div className="text-[9px] font-bold uppercase tracking-[0.12em] text-muted">
                Tokens
              </div>
              <div className="mt-1 font-mono text-base font-semibold">
                {fmtNumber(totals.tokensIn + totals.tokensOut)}
              </div>
            </div>
            <div className="rounded-lg border border-line bg-elevated/60 px-3 py-2.5">
              <div className="text-[9px] font-bold uppercase tracking-[0.12em] text-muted">
                Est. cost
              </div>
              <div className="mt-1 font-mono text-base font-semibold text-accent">
                {fmtCost(totals.cost)}
              </div>
            </div>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 rounded-lg border border-line px-3 py-2 text-[10px] text-muted">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-success" />
              cache hit <span className="font-mono text-ink">{(cacheHitRate * 100).toFixed(1)}%</span>
            </span>
            <span>
              cached <span className="font-mono text-ink">{fmtNumber(totals.cached)}</span> tokens
            </span>
            <span>
              prompt <span className="font-mono text-ink">{fmtNumber(totals.tokensIn)}</span> · output{" "}
              <span className="font-mono text-ink">{fmtNumber(totals.tokensOut)}</span>
            </span>
            {cacheMetadata?.cache_key && (
              <span className="ml-auto font-mono text-[9px]">cache:{cacheMetadata.cache_key}</span>
            )}
          </div>

          {cacheMetadata && (
            <div className="mt-2 rounded-lg border border-accent/20 bg-accent-soft/40 px-3 py-2 text-[10px] leading-relaxed text-muted">
              <span className="font-semibold text-accent">Cache strategy:</span>{" "}
              {cacheMetadata.strategy}
              {cacheMetadata.estimated_savings_usd > 0 && (
                <>
                  {" "}
                  Estimated cache savings{" "}
                  <span className="font-mono text-ink">
                    {fmtCost(cacheMetadata.estimated_savings_usd)}
                  </span>
                  .
                </>
              )}
            </div>
          )}

          <ol className="relative mt-5 space-y-3 before:absolute before:bottom-3 before:left-[15px] before:top-3 before:w-px before:bg-line">
            {events.map((event, index) => {
              const isOpen = expanded.has(event.id);
              const hasDetails =
                Object.keys(event.metadata).length > 0 ||
                event.tokens_in > 0 ||
                event.tokens_out > 0;
              const statusTone =
                event.status === "ok"
                  ? "border-success/30 bg-success/10 text-success"
                  : event.status === "error"
                    ? "border-danger/30 bg-danger/10 text-danger"
                    : "border-line bg-elevated text-muted";
              return (
                <li key={event.id} className="relative flex gap-3">
                  <div
                    className={`relative z-10 flex h-[31px] w-[31px] shrink-0 items-center justify-center rounded-full border bg-surface font-mono text-[8.5px] font-bold ${statusTone}`}
                  >
                    {toolGlyph(event.tool)}
                  </div>
                  <div className="min-w-0 flex-1 rounded-lg border border-line bg-surface px-3 py-2.5 transition hover:border-accent/25">
                    <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                      <span className="font-mono text-[9px] text-muted">
                        {String(index + 1).padStart(2, "0")}
                      </span>
                      <span className="text-[11.5px] font-semibold">{event.step}</span>
                      <span className="rounded border border-line bg-elevated px-1.5 py-0.5 font-mono text-[8.5px] text-muted">
                        {event.tool}
                      </span>
                      {event.status !== "ok" && (
                        <span
                          className={`rounded px-1.5 py-0.5 text-[8.5px] font-bold uppercase ${
                            event.status === "error"
                              ? "bg-danger/10 text-danger"
                              : "bg-elevated text-muted"
                          }`}
                        >
                          {event.status}
                        </span>
                      )}
                      <span className="ml-auto font-mono text-[9.5px] text-muted">
                        {clock(event.timestamp)}
                      </span>
                      <span className="font-mono text-[9.5px] font-semibold text-ink">
                        {fmtDuration(event.duration_ms)}
                      </span>
                    </div>

                    <p className="mt-1.5 break-words text-[10.5px] leading-relaxed text-muted">
                      {event.payload_preview}
                    </p>

                    <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[9px] text-muted">
                      {event.tokens_in > 0 && (
                        <span>
                          in <span className="font-mono text-ink">{fmtNumber(event.tokens_in)}</span>
                        </span>
                      )}
                      {event.tokens_out > 0 && (
                        <span>
                          out <span className="font-mono text-ink">{fmtNumber(event.tokens_out)}</span>
                        </span>
                      )}
                      {event.cached_tokens > 0 && (
                        <span>
                          cached{" "}
                          <span className="font-mono text-success">
                            {fmtNumber(event.cached_tokens)}
                          </span>
                        </span>
                      )}
                      {event.cost_usd > 0 && (
                        <span>
                          cost <span className="font-mono text-accent">{fmtCost(event.cost_usd)}</span>
                        </span>
                      )}
                      {hasDetails && (
                        <button
                          type="button"
                          aria-expanded={isOpen}
                          onClick={() => toggle(event.id)}
                          className="ml-auto text-[9px] font-semibold uppercase tracking-[0.1em] text-accent hover:underline"
                        >
                          {isOpen ? "Hide details" : "Details"}
                        </button>
                      )}
                    </div>

                    {isOpen && (
                      <pre className="mt-2 max-h-52 overflow-auto rounded-md border border-line bg-elevated p-2.5 font-mono text-[9.5px] leading-relaxed text-muted">
                        {JSON.stringify(
                          {
                            tokens_in: event.tokens_in,
                            tokens_out: event.tokens_out,
                            cached_tokens: event.cached_tokens,
                            cost_usd: event.cost_usd,
                            metadata: event.metadata
                          },
                          null,
                          2
                        )}
                      </pre>
                    )}
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      )}
    </section>
  );
}
