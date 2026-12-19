import { useMemo, useState } from "react";
import type { Finding, Severity } from "../api";

type FilterTab = "all" | "board" | "hitl";

interface FindingsPaneProps {
  findings: Finding[];
  loading: boolean;
  pendingAction: string | null;
  onReview: (findingId: string, action: "approve" | "reject") => void;
  onCreateTicket: (findingId: string) => void;
}

const severityStyle: Record<Severity, string> = {
  critical: "border-danger/30 bg-danger/10 text-danger",
  high: "border-warning/30 bg-warning/10 text-warning",
  medium: "border-info/30 bg-info/10 text-info",
  low: "border-line bg-elevated text-muted"
};

const statusStyle: Record<Finding["status"], string> = {
  pending: "border-line bg-elevated text-muted",
  approved: "border-success/30 bg-success/10 text-success",
  rejected: "border-danger/30 bg-danger/10 text-danger",
  ticket_created: "border-accent/30 bg-accent/10 text-accent"
};

function shortDocName(name: string): string {
  return name
    .replace(/\.md$/i, "")
    .replace(/^\d+_/, "")
    .replace(/_/g, " ");
}

function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

function Spinner() {
  return (
    <span
      aria-hidden="true"
      className="inline-block h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-r-transparent"
    />
  );
}

function QuoteIcon() {
  return (
    <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" fill="none" aria-hidden="true">
      <path
        d="M5.4 3.4c-1.8.8-3 2.4-3 4.5v4.7h4.8V7.8H4.7c0-1.4.5-2.3 1.8-3L5.4 3.4Zm7.2 0c-1.8.8-3 2.4-3 4.5v4.7h4.8V7.8h-2.5c0-1.4.5-2.3 1.8-3l-1.1-1.4Z"
        fill="currentColor"
      />
    </svg>
  );
}

function FindingCard({
  finding,
  expanded,
  onToggleCitation,
  onReview,
  onCreateTicket,
  pendingAction
}: {
  finding: Finding;
  expanded: Set<string>;
  onToggleCitation: (key: string) => void;
  onReview: (findingId: string, action: "approve" | "reject") => void;
  onCreateTicket: (findingId: string) => void;
  pendingAction: string | null;
}) {
  const isHitl = finding.route === "hitl_queue";
  const approveBusy = pendingAction === `${finding.id}:approve`;
  const rejectBusy = pendingAction === `${finding.id}:reject`;
  const ticketBusy = pendingAction === `${finding.id}:ticket`;
  const canReview = finding.status === "pending";
  const canTicket = finding.status === "pending" || finding.status === "approved";
  const confidenceTone =
    finding.confidence_score >= 0.8
      ? "bg-teal"
      : finding.confidence_score >= 0.65
        ? "bg-warning"
        : "bg-danger";

  return (
    <article className="animate-fade-up rounded-xl border border-line bg-surface p-4 transition hover:border-accent/30 hover:shadow-panel">
      <div className="flex flex-wrap items-center gap-2">
        <span
          className={`rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-[0.12em] ${severityStyle[finding.severity]}`}
        >
          {finding.severity}
        </span>
        <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">
          {finding.category === "risk_gap" ? "Risk gap" : "Contradiction"}
        </span>
        <span className="ml-auto text-[10px] font-mono text-muted">{finding.id}</span>
        <span
          className={`rounded-md border px-2 py-0.5 text-[10px] font-semibold capitalize ${statusStyle[finding.status]}`}
        >
          {finding.status.replace("_", " ")}
        </span>
      </div>

      <h3 className="mt-3 text-[15px] font-semibold leading-snug tracking-[-0.01em]">
        {finding.title}
      </h3>
      <p className="mt-1.5 text-[12.5px] leading-relaxed text-muted">{finding.summary}</p>

      <div className="mt-3.5 grid grid-cols-[1fr_auto] items-center gap-3">
        <div>
          <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
            <span>Confidence</span>
            <span className="font-mono text-[11px] text-ink">{percent(finding.confidence_score)}</span>
          </div>
          <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-elevated">
            <div
              className={`h-full rounded-full transition-all duration-700 ${confidenceTone}`}
              style={{ width: `${Math.max(4, finding.confidence_score * 100)}%` }}
            />
          </div>
        </div>
        <span
          className={`rounded-md border px-2 py-1 text-[10px] font-semibold ${
            isHitl
              ? "border-warning/30 bg-warning/10 text-warning"
              : "border-success/30 bg-success/10 text-success"
          }`}
        >
          {isHitl ? "HITL Review" : "Board Summary"}
        </span>
      </div>

      <div className="mt-3.5 flex flex-wrap gap-1.5">
        {finding.citations.map((citation, index) => {
          const key = `${finding.id}:${index}`;
          const isOpen = expanded.has(key);
          return (
            <button
              key={key}
              type="button"
              aria-expanded={isOpen}
              onClick={() => onToggleCitation(key)}
              className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-[10.5px] font-medium transition ${
                isOpen
                  ? "border-accent/40 bg-accent-soft text-accent"
                  : "border-line bg-elevated text-muted hover:border-accent/30 hover:text-ink"
              }`}
            >
              <QuoteIcon />
              <span className="max-w-[16rem] truncate">{shortDocName(citation.doc_name)}</span>
              <span aria-hidden="true" className="text-[9px]">
                {isOpen ? "−" : "+"}
              </span>
            </button>
          );
        })}
      </div>

      {finding.citations.map((citation, index) => {
        const key = `${finding.id}:${index}`;
        if (!expanded.has(key)) return null;
        return (
          <div
            key={`${key}:quote`}
            className="mt-2 animate-fade-up rounded-lg border border-accent/20 bg-accent-soft/50 p-3"
          >
            <div className="flex flex-wrap items-center gap-2 text-[10px] uppercase tracking-[0.1em] text-muted">
              <span className="font-mono normal-case text-accent">{citation.doc_name}</span>
              <span aria-hidden="true">/</span>
              <span>{citation.section}</span>
            </div>
            <blockquote className="mt-2 border-l-2 border-accent/50 pl-3 text-[12px] leading-relaxed text-ink">
              “{citation.exact_quote}”
            </blockquote>
          </div>
        );
      })}

      {isHitl && (
        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-3">
          <button
            type="button"
            disabled={!canReview || approveBusy || rejectBusy || ticketBusy}
            onClick={() => onReview(finding.id, "approve")}
            className="inline-flex items-center gap-1.5 rounded-md bg-success px-2.5 py-1.5 text-[11px] font-semibold text-white transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {approveBusy ? <Spinner /> : <span aria-hidden="true">✓</span>}
            Approve
          </button>
          <button
            type="button"
            disabled={!canReview || approveBusy || rejectBusy || ticketBusy}
            onClick={() => onReview(finding.id, "reject")}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-2.5 py-1.5 text-[11px] font-semibold text-muted transition hover:border-danger/40 hover:text-danger disabled:cursor-not-allowed disabled:opacity-40"
          >
            {rejectBusy ? <Spinner /> : <span aria-hidden="true">×</span>}
            Reject
          </button>
          <button
            type="button"
            disabled={!canTicket || approveBusy || rejectBusy || ticketBusy}
            onClick={() => onCreateTicket(finding.id)}
            className="ml-auto inline-flex items-center gap-1.5 rounded-md border border-accent/30 bg-accent-soft px-2.5 py-1.5 text-[11px] font-semibold text-accent transition hover:border-accent/60 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {ticketBusy ? <Spinner /> : <span aria-hidden="true">↗</span>}
            Create Remediation Ticket
          </button>
        </div>
      )}
    </article>
  );
}

export default function FindingsPane({
  findings,
  loading,
  pendingAction,
  onReview,
  onCreateTicket
}: FindingsPaneProps) {
  const [tab, setTab] = useState<FilterTab>("all");
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  const counts = useMemo(
    () => ({
      all: findings.length,
      board: findings.filter((finding) => finding.route === "board_summary").length,
      hitl: findings.filter((finding) => finding.route === "hitl_queue").length,
      critical: findings.filter((finding) => finding.severity === "critical").length
    }),
    [findings]
  );

  const visible = useMemo(() => {
    if (tab === "board") return findings.filter((finding) => finding.route === "board_summary");
    if (tab === "hitl") return findings.filter((finding) => finding.route === "hitl_queue");
    return findings;
  }, [findings, tab]);

  function toggleCitation(key: string) {
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  const tabs: Array<{ id: FilterTab; label: string; count: number; tone?: string }> = [
    { id: "all", label: "All Findings", count: counts.all },
    { id: "board", label: "Board Summary", count: counts.board },
    { id: "hitl", label: "HITL Review Queue", count: counts.hitl, tone: "warning" }
  ];

  return (
    <section className="panel flex h-full min-h-[32rem] flex-col overflow-hidden">
      <header className="border-b border-line px-4 pb-0 pt-4 sm:px-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-accent-soft text-accent">
                <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
                  <path
                    d="M4 3.5h9.5A2.5 2.5 0 0 1 16 6v10.5H6.5A2.5 2.5 0 0 1 4 14V3.5Zm3 3h6m-6 3h6m-6 3h3.5"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeLinecap="round"
                  />
                </svg>
              </span>
              <h2 className="text-[15px] font-semibold tracking-[-0.01em]">
                Findings & Human Review
              </h2>
            </div>
            <p className="mt-1 text-[11.5px] text-muted">
              Confidence gate at <span className="font-mono text-ink">0.80</span> routes findings to
              Board Summary or HITL.
            </p>
          </div>
          <div className="flex gap-2 text-center">
            <div className="rounded-lg border border-line bg-elevated px-2.5 py-1.5">
              <div className="font-mono text-sm font-semibold text-danger">{counts.critical}</div>
              <div className="text-[9px] uppercase tracking-[0.12em] text-muted">Critical</div>
            </div>
            <div className="rounded-lg border border-line bg-elevated px-2.5 py-1.5">
              <div className="font-mono text-sm font-semibold text-warning">{counts.hitl}</div>
              <div className="text-[9px] uppercase tracking-[0.12em] text-muted">HITL</div>
            </div>
          </div>
        </div>

        <nav className="mt-4 flex gap-1 overflow-x-auto" aria-label="Finding filters">
          {tabs.map((item) => {
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-pressed={active}
                onClick={() => setTab(item.id)}
                className={`relative inline-flex shrink-0 items-center gap-1.5 rounded-t-lg px-3 py-2 text-[11px] font-semibold transition ${
                  active
                    ? "bg-elevated text-ink"
                    : "text-muted hover:bg-elevated/60 hover:text-ink"
                }`}
              >
                {item.label}
                <span
                  className={`rounded-full px-1.5 py-0.5 font-mono text-[9px] ${
                    item.tone === "warning" && item.count > 0
                      ? "bg-warning/15 text-warning"
                      : active
                        ? "bg-accent-soft text-accent"
                        : "bg-elevated text-muted"
                  }`}
                >
                  {item.count}
                </span>
                {active && (
                  <span className="absolute inset-x-2 -bottom-px h-px bg-accent" aria-hidden="true" />
                )}
              </button>
            );
          })}
        </nav>
      </header>

      <div className="flex-1 space-y-3 overflow-y-auto p-3 sm:p-4">
        {loading && findings.length === 0 && (
          <div className="space-y-3" aria-label="Loading findings">
            {[0, 1, 2].map((index) => (
              <div
                key={index}
                className="rounded-xl border border-line bg-surface p-4"
                style={{ animationDelay: `${index * 80}ms` }}
              >
                <div className="h-3 w-24 animate-pulse rounded bg-elevated" />
                <div className="mt-3 h-4 w-4/5 animate-pulse rounded bg-elevated" />
                <div className="mt-2 h-3 w-full animate-pulse rounded bg-elevated" />
                <div className="mt-2 h-3 w-2/3 animate-pulse rounded bg-elevated" />
              </div>
            ))}
          </div>
        )}

        {!loading && visible.length === 0 && (
          <div className="flex min-h-[20rem] flex-col items-center justify-center rounded-xl border border-dashed border-line bg-elevated/40 px-6 text-center">
            <div className="flex h-11 w-11 items-center justify-center rounded-full border border-line bg-surface text-muted">
              <svg viewBox="0 0 20 20" className="h-5 w-5" fill="none" aria-hidden="true">
                <path
                  d="M10 2.5 17 6v5.2c0 3.4-2.9 5.7-7 6.8-4.1-1.1-7-3.4-7-6.8V6l7-3.5Zm0 5v4m0 2.8v.2"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                />
              </svg>
            </div>
            <h3 className="mt-3 text-sm font-semibold">No findings in this lane</h3>
            <p className="mt-1 max-w-xs text-[11.5px] leading-relaxed text-muted">
              Run the full audit to populate the Board Summary and Human-in-the-Loop review
              queue.
            </p>
          </div>
        )}

        {visible.map((finding) => (
          <FindingCard
            key={finding.id}
            finding={finding}
            expanded={expanded}
            onToggleCitation={toggleCitation}
            onReview={onReview}
            onCreateTicket={onCreateTicket}
            pendingAction={pendingAction}
          />
        ))}
      </div>

      <footer className="border-t border-line px-4 py-2.5 text-[10px] uppercase tracking-[0.12em] text-muted sm:px-5">
        Human decisions are retained in the audit run · every citation opens the verbatim source
      </footer>
    </section>
  );
}
