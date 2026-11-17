import { cn, STATUS_LABEL, humanize } from "@/lib/format";
import type { ExecutionStatus, IncidentStatus, ServerStatus, Severity } from "@/lib/types";

const STATUS_DOT: Record<string, string> = {
  healthy: "bg-ok",
  operational: "bg-ok",
  running: "bg-ok",
  degraded: "bg-warn",
  stale: "bg-warn",
  paused: "bg-ink-3",
  unavailable: "bg-crit",
  outage: "bg-crit",
  unknown: "bg-ink-3",
};

export function StatusDot({ status, pulse, className }: { status: string; pulse?: boolean; className?: string }) {
  const color = STATUS_DOT[status] ?? "bg-ink-3";
  const live = pulse ?? (status === "unavailable" || status === "outage");
  return (
    <span className={cn("relative inline-flex h-2 w-2 shrink-0", className)} aria-hidden>
      {live && <span className={cn("absolute inset-0 rounded-full opacity-60 animate-ping", color)} />}
      <span className={cn("relative inline-flex h-2 w-2 rounded-full", color)} />
    </span>
  );
}

export function ServerStatusLabel({ status }: { status: ServerStatus }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-sm">
      <StatusDot status={status} />
      <span className={cn(status === "healthy" ? "text-ink-2" : status === "degraded" ? "text-warn" : "text-crit")}>
        {humanize(status)}
      </span>
    </span>
  );
}

const SEV: Record<Severity, string> = {
  critical: "text-sev-critical bg-sev-critical/10 border-sev-critical/30",
  high: "text-sev-high bg-sev-high/10 border-sev-high/30",
  medium: "text-sev-medium bg-sev-medium/10 border-sev-medium/30",
  low: "text-sev-low bg-sev-low/10 border-sev-low/30",
  info: "text-sev-info bg-sev-info/10 border-sev-info/30",
};
const SEV_BAR: Record<Severity, string> = {
  critical: "bg-sev-critical",
  high: "bg-sev-high",
  medium: "bg-sev-medium",
  low: "bg-sev-low",
  info: "bg-sev-info",
};

export function SeverityBadge({ severity, compact }: { severity: Severity; compact?: boolean }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-sm border font-mono font-medium uppercase",
        compact ? "px-1 text-[10px] leading-4" : "px-1.5 text-2xs leading-5",
        SEV[severity],
      )}
    >
      {compact ? severity.slice(0, 4) : severity}
    </span>
  );
}

/** Vertical severity rail for list rows. */
export function SeverityRail({ severity }: { severity: Severity }) {
  return <span className={cn("block h-full w-[3px] rounded-full", SEV_BAR[severity])} aria-hidden />;
}

export const severityColor = (s: Severity) => SEV_BAR[s];

const INCIDENT: Record<IncidentStatus, string> = {
  detected: "text-crit",
  acknowledged: "text-warn",
  investigating: "text-warn",
  recovery_in_progress: "text-accent",
  resolved: "text-ok",
  closed: "text-ink-3",
};

export function IncidentStatusBadge({ status }: { status: IncidentStatus }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 text-sm", INCIDENT[status])}>
      <span
        className={cn(
          "h-1.5 w-1.5 rounded-full bg-current",
          status === "recovery_in_progress" && "animate-pulse-dot",
        )}
        aria-hidden
      />
      {STATUS_LABEL[status]}
    </span>
  );
}

const EXEC: Record<ExecutionStatus, string> = {
  pending: "text-ink-2 border-line-strong",
  running: "text-accent border-accent/40",
  succeeded: "text-ok border-ok/40",
  failed: "text-crit border-crit/40",
  timed_out: "text-crit border-crit/40",
  cancelled: "text-ink-3 border-line",
};

export function ExecutionBadge({ status }: { status: ExecutionStatus }) {
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-sm border px-1.5 font-mono text-2xs leading-5", EXEC[status])}>
      {status === "running" && <span className="h-1.5 w-1.5 animate-pulse-dot rounded-full bg-current" />}
      {humanize(status)}
    </span>
  );
}

export function Tag({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex items-center rounded-sm border border-line bg-surface-2 px-1.5 text-2xs leading-5 text-ink-2", className)}>
      {children}
    </span>
  );
}

export function SimulatedTag() {
  return (
    <Tag className="border-dashed font-mono" >
      SIMULATED
    </Tag>
  );
}
