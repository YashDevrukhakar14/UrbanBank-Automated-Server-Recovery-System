import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertOctagon, Check, CheckCircle2, ChevronDown, CircleDashed, Play, X } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useDirectory, useIncident, useServerMetrics, useTimeline } from "@/lib/queries";
import { CATEGORY_LABEL, cn, dateTime, duration, humanize, STATUS_LABEL, timeOnly } from "@/lib/format";
import type { ExecutionBrief, IncidentDetail, IncidentStatus, RunbookOption, TimelineEvent } from "@/lib/types";
import { ExecutionBadge, IncidentStatusBadge, SeverityBadge, SimulatedTag, Tag } from "@/components/ui/badges";
import { Button } from "@/components/ui/button";
import { Field, Textarea } from "@/components/ui/form";
import { ConfirmDialog, Dialog, Menu, MenuContent, MenuItem, MenuLabel, MenuTrigger } from "@/components/ui/overlay";
import { EmptyState, ErrorState, KeyValue, Mono, Notice, PageHeader, Section, Skeleton } from "@/components/ui/layout";
import { ResourceChart } from "@/components/charts";

const FLOW: IncidentStatus[] = ["detected", "acknowledged", "investigating", "recovery_in_progress", "resolved", "closed"];

export default function IncidentDetailPage() {
  const ref = useParams().ref!;
  const { data: inc, error, refetch } = useIncident(ref);
  const busy = inc?.status === "recovery_in_progress";
  const { data: timeline } = useTimeline(ref, busy);

  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (!inc) return <Skeleton className="h-[500px]" />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={<Link to="/incidents" className="hover:text-ink">Incidents</Link>}
        title={inc.title}
        meta={
          <>
            <Mono className="text-ink-2">{inc.reference}</Mono>
            <SeverityBadge severity={inc.severity} />
            <IncidentStatusBadge status={inc.status} />
            <span>{CATEGORY_LABEL[inc.category]}</span>
            {inc.origin === "seed" && <Tag>seed data</Tag>}
          </>
        }
        actions={<IncidentActions inc={inc} />}
      />

      <Stepper status={inc.status} escalated={inc.escalated} timeline={timeline} />

      {inc.escalated && (
        <Notice tone="crit" icon={<AlertOctagon className="h-4 w-4 text-crit" />}>
          <strong>Escalated.</strong> Automated recovery exhausted its retries and verification never passed. The incident stays open
          until an engineer intervenes or a different runbook succeeds.
        </Notice>
      )}
      {inc.status === "resolved" && inc.resolution_summary && (
        <Notice tone="ok" icon={<CheckCircle2 className="h-4 w-4 text-ok" />}>
          {inc.resolution_summary}
        </Notice>
      )}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
        <div className="min-w-0 space-y-6">
          <Evidence inc={inc} />
          <Executions executions={inc.executions} />
          <Section title="Timeline" description="Every state change, alert, recovery step and note, in order." flush>
            <Timeline events={timeline} />
            <NoteComposer inc={inc} />
          </Section>
        </div>

        <aside className="space-y-6">
          <Section title="Facts">
            <KeyValue
              items={[
                ["Server", <Link to={`/infrastructure/${inc.server.id}`} className="font-mono hover:text-accent">{inc.server.hostname}</Link>],
                ["Branch", <Link to={`/branches/${inc.branch.id}`} className="hover:text-accent"><Mono>{inc.branch.code}</Mono> · {inc.branch.name}</Link>],
                ["Role", inc.server.role],
                ["Onset", dateTime(inc.onset_at)],
                ["Detected", dateTime(inc.detected_at)],
                ["Time to detect", <span className="font-mono">{duration(inc.time_to_detect_seconds)}</span>],
                ["Acknowledged", dateTime(inc.acknowledged_at)],
                ["Resolved", dateTime(inc.resolved_at)],
                ["Time to resolve", <span className="font-mono">{duration(inc.time_to_resolve_seconds)}</span>],
                ["Assignee", inc.assignee ? inc.assignee.full_name : <span className="text-ink-3">Unassigned</span>],
              ]}
            />
          </Section>
          {inc.fault && (
            <Section title="Simulation source" actions={<SimulatedTag />}>
              <p className="mb-3 text-sm text-ink-2">
                This incident was caused by an injected test fault, not a real failure.
              </p>
              <KeyValue
                items={[
                  ["Scenario", humanize(inc.fault.scenario)],
                  ["Severity", inc.fault.severity],
                  ["Recovery behaviour", inc.fault.recovery_behavior],
                  ["Fault state", inc.fault.status === "active" ? <span className="text-crit">active</span> : `cleared ${timeOnly(inc.fault.cleared_at)}`],
                ]}
              />
            </Section>
          )}
          <Section title="Linked alerts" flush description={`${inc.alerts.length} grouped into this incident`}>
            <ul className="divide-y divide-line">
              {inc.alerts.map((a) => (
                <li key={a.id} className="px-4 py-2.5 text-sm">
                  <div className="flex items-center gap-2">
                    <SeverityBadge severity={a.severity} compact />
                    <span className="truncate font-medium">{a.rule_name}</span>
                    <span className={cn("ml-auto text-2xs", a.status === "firing" ? "text-crit" : "text-ok")}>{a.status}</span>
                  </div>
                  <p className="mt-0.5 text-xs text-ink-3">{a.message}</p>
                </li>
              ))}
            </ul>
          </Section>
        </aside>
      </div>
    </div>
  );
}

function Stepper({ status, escalated, timeline }: { status: IncidentStatus; escalated: boolean; timeline?: TimelineEvent[] }) {
  const current = FLOW.indexOf(status);
  // Stages are optional (e.g. recovery straight from detection); show only those actually passed through.
  const visited = new Set<string>(["detected", status]);
  timeline?.forEach((e) => {
    if (e.kind === "status_changed" && typeof e.data.to === "string") visited.add(e.data.to);
  });
  return (
    <ol className="panel grid grid-cols-3 gap-px overflow-hidden bg-line sm:grid-cols-6" aria-label="Incident lifecycle">
      {FLOW.map((s, i) => {
        const active = i === current;
        const done = i < current && visited.has(s);
        const skipped = i < current && !visited.has(s);
        return (
          <li key={s} className={cn("flex items-center gap-2 bg-surface px-3 py-2.5 text-xs", active && "bg-accent-soft")}>
            <span
              className={cn(
                "flex h-4 w-4 shrink-0 items-center justify-center rounded-full border",
                done && "border-ok bg-ok text-white",
                active && !escalated && "border-accent text-accent",
                active && escalated && "border-crit text-crit",
                !done && !active && "border-line-strong text-ink-3",
              )}
            >
              {done ? <Check className="h-2.5 w-2.5" /> : active ? <span className="h-1.5 w-1.5 rounded-full bg-current" /> : null}
            </span>
            <span className={cn("truncate", active ? "font-medium text-ink" : done ? "text-ink-2" : "text-ink-3", skipped && "line-through decoration-ink-3/50")}>
              {STATUS_LABEL[s]}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function IncidentActions({ inc }: { inc: IncidentDetail }) {
  const { can } = useAuth();
  const { data: directory } = useDirectory();
  const [resolveOpen, setResolveOpen] = useState(false);
  const [recoveryOpen, setRecoveryOpen] = useState(false);
  const [closeOpen, setCloseOpen] = useState(false);
  const [summary, setSummary] = useState("");
  const invalidate = ["incident", "timeline", "incidents", "overview"];
  const path = `/incidents/${inc.id}`;

  const ack = useAction(() => api.post(`${path}/acknowledge`), { success: "Incident acknowledged", invalidate });
  const move = useAction((status: IncidentStatus) => api.post(`${path}/transition`, { status }), { success: "Status updated", invalidate });
  const assign = useAction((assignee_id: number | null) => api.post(`${path}/assign`, { assignee_id }), { success: "Assignment updated", invalidate });
  const resolve = useAction(() => api.post(`${path}/resolve`, { summary }), { success: "Incident resolved", invalidate });
  const close = useAction(() => api.post(`${path}/close`), { success: "Incident closed", invalidate });

  if (!can("incidents:manage") && !can("recovery:execute")) {
    return <span className="text-xs text-ink-3">Read-only access</span>;
  }
  const open = !["resolved", "closed"].includes(inc.status);
  const canRecover = can("recovery:execute") && open && inc.status !== "recovery_in_progress" && inc.runbooks.length > 0;

  return (
    <>
      {inc.status === "detected" && can("incidents:manage") && (
        <Button variant="outline" size="sm" loading={ack.isPending} onClick={() => ack.mutate(undefined)}>Acknowledge</Button>
      )}
      {canRecover && (
        <Button variant="primary" size="sm" onClick={() => setRecoveryOpen(true)}>
          <Play className="h-3.5 w-3.5" /> Run recovery
        </Button>
      )}
      {can("incidents:manage") && inc.status !== "closed" && (
        <Menu>
          <MenuTrigger asChild>
            <Button variant="outline" size="sm">More <ChevronDown className="h-3.5 w-3.5" /></Button>
          </MenuTrigger>
          <MenuContent>
            {inc.allowed_transitions.includes("investigating") && (
              <MenuItem onSelect={() => move.mutate("investigating")}>Mark investigating</MenuItem>
            )}
            {open && <MenuItem disabled={inc.status === "recovery_in_progress"} onSelect={() => setResolveOpen(true)}>Resolve manually…</MenuItem>}
            {inc.status === "resolved" && <MenuItem onSelect={() => setCloseOpen(true)}>Close incident</MenuItem>}
            {open && (
              <>
                <MenuLabel>Assign to</MenuLabel>
                {directory?.filter((u) => u.role !== "observer").map((u) => (
                  <MenuItem key={u.id} onSelect={() => assign.mutate(u.id)}>
                    {u.full_name}
                    {inc.assignee?.id === u.id && <Check className="ml-auto h-3.5 w-3.5 text-accent" />}
                  </MenuItem>
                ))}
                {inc.assignee && <MenuItem onSelect={() => assign.mutate(null)}>Unassign</MenuItem>}
              </>
            )}
          </MenuContent>
        </Menu>
      )}

      <RecoveryDialog inc={inc} open={recoveryOpen} onOpenChange={setRecoveryOpen} />
      <ConfirmDialog
        open={resolveOpen}
        onOpenChange={setResolveOpen}
        title={`Resolve ${inc.reference} manually`}
        description="Manual resolution bypasses automated verification. Record what was done so the timeline stays auditable."
        confirmLabel="Resolve incident"
        loading={resolve.isPending}
        onConfirm={() => resolve.mutate(undefined, { onSuccess: () => { setResolveOpen(false); setSummary(""); } })}
      >
        <Field label="Resolution summary" hint="At least 5 characters." htmlFor="summary">
          <Textarea id="summary" value={summary} onChange={(e) => setSummary(e.target.value)} placeholder="e.g. Vendor replaced the failed NIC on site" />
        </Field>
      </ConfirmDialog>
      <ConfirmDialog
        open={closeOpen}
        onOpenChange={setCloseOpen}
        title={`Close ${inc.reference}?`}
        description="Closed incidents are read-only. Close only after the post-incident review is complete."
        confirmLabel="Close incident"
        loading={close.isPending}
        onConfirm={() => close.mutate(undefined, { onSuccess: () => setCloseOpen(false) })}
      />
    </>
  );
}

function RecoveryDialog({ inc, open, onOpenChange }: { inc: IncidentDetail; open: boolean; onOpenChange: (o: boolean) => void }) {
  const [selected, setSelected] = useState<RunbookOption | null>(null);
  const run = useAction(
    (runbook_id: number) => api.post<ExecutionBrief>(`/incidents/${inc.id}/recovery`, { runbook_id }),
    { success: (e) => `Runbook queued (execution #${e.id})`, invalidate: ["incident", "timeline", "executions", "overview"] },
  );
  const choice = selected ?? inc.runbooks.find((r) => r.allowed) ?? null;
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Run recovery runbook"
      description={<>Target <span className="font-mono">{inc.server.hostname}</span>. Success is reported only after a fresh health probe passes every enabled alert rule.</>}
      width="max-w-xl"
      footer={
        <>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button
            variant="primary"
            disabled={!choice?.allowed}
            loading={run.isPending}
            onClick={() => choice && run.mutate(choice.id, { onSuccess: () => onOpenChange(false) })}
          >
            <Play className="h-3.5 w-3.5" /> Execute
          </Button>
        </>
      }
    >
      <div className="space-y-2" role="radiogroup" aria-label="Runbook">
        {inc.runbooks.map((rb) => (
          <button
            key={rb.id}
            role="radio"
            aria-checked={choice?.id === rb.id}
            disabled={!rb.allowed}
            onClick={() => setSelected(rb)}
            className={cn(
              "w-full rounded-md border p-3 text-left transition-colors disabled:opacity-50",
              choice?.id === rb.id ? "border-accent bg-accent-soft" : "border-line hover:border-line-strong",
            )}
          >
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium">{rb.name}</span>
              <span className="ml-auto text-2xs text-ink-3">up to {rb.max_attempts} attempts</span>
            </div>
            <p className="mt-1 text-xs text-ink-2">{rb.description}</p>
            <ol className="mt-2 space-y-0.5">
              {rb.steps.map((s, i) => (
                <li key={i} className="flex gap-2 font-mono text-2xs text-ink-3">
                  <span>{i + 1}.</span> {s.label}
                </li>
              ))}
              <li className="flex gap-2 font-mono text-2xs text-ink-3"><span>✓</span> Verify: fresh probe against all enabled rules</li>
            </ol>
            {!rb.allowed && <p className="mt-2 text-xs text-crit">Requires {rb.min_role} role or higher.</p>}
          </button>
        ))}
      </div>
    </Dialog>
  );
}

function Evidence({ inc }: { inc: IncidentDetail }) {
  const { data } = useServerMetrics(inc.server.id, "1h");
  const triggers = inc.trigger_snapshot.alerts ?? [];
  return (
    <Section title="Evidence" description="Server metrics over the last hour; the red line marks detection.">
      {triggers.length > 0 && (
        <div className="mb-4 grid gap-2 sm:grid-cols-2">
          {triggers.map((t, i) => (
            <div key={i} className="rounded border border-line bg-surface-2/60 px-3 py-2">
              <div className="flex items-center gap-2"><SeverityBadge severity={t.severity} compact /><span className="text-xs text-ink-3">trigger at detection</span></div>
              <p className="mt-1 text-sm">{t.message}</p>
            </div>
          ))}
        </div>
      )}
      {data?.points.length ? (
        <ResourceChart points={data.points} hourly={false} marker={inc.detected_at} height={220} />
      ) : (
        <EmptyState title={inc.origin === "seed" ? "Raw samples for historical seed incidents are not retained" : "No samples in the last hour"} />
      )}
    </Section>
  );
}

function Executions({ executions }: { executions: ExecutionBrief[] }) {
  if (executions.length === 0) return null;
  return (
    <Section title="Recovery executions" description="Each attempt with step results and post-recovery verification." flush>
      <ul className="divide-y divide-line">
        {executions.map((e) => (
          <li key={e.id} className="px-4 py-3">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <ExecutionBadge status={e.status} />
              <span className="font-medium">{e.runbook_name}</span>
              <span className="text-xs text-ink-3">attempt {e.attempt} · {e.trigger} · #{e.id}</span>
              <span className="ml-auto font-mono text-xs text-ink-3">{timeOnly(e.started_at ?? e.queued_at)}</span>
            </div>
            {e.step_results.length > 0 && (
              <ol className="mt-2 space-y-1 border-l border-line pl-3">
                {e.step_results.map((s) => (
                  <li key={s.index} className="flex items-start gap-2 text-xs">
                    {s.ok ? <Check className="mt-0.5 h-3 w-3 text-ok" /> : <X className="mt-0.5 h-3 w-3 text-crit" />}
                    <span className="text-ink-2">{s.label}</span>
                    <span className="text-ink-3">— {s.detail}</span>
                  </li>
                ))}
                {(e.status === "pending" || e.status === "running") && (
                  <li className="flex items-center gap-2 text-xs text-ink-3"><CircleDashed className="h-3 w-3 animate-spin" /> in progress…</li>
                )}
              </ol>
            )}
            {e.verification?.passed !== undefined && !e.verification.seeded && (
              <div className={cn("mt-2 rounded border px-3 py-2 text-xs", e.verification.passed ? "border-ok/30 bg-ok/5" : "border-crit/30 bg-crit/5")}>
                <span className="font-medium">{e.verification.passed ? "Verification passed" : "Verification failed"}</span>
                <span className="text-ink-3"> · {e.verification.rules_evaluated} rules evaluated at {timeOnly(e.verification.checked_at)}</span>
                {!!e.verification.breached_rules?.length && (
                  <span className="text-crit"> · still breaching: {e.verification.breached_rules.join(", ")}</span>
                )}
              </div>
            )}
            {e.error && e.status !== "succeeded" && <p className="mt-1 text-xs text-crit">{e.error}</p>}
          </li>
        ))}
      </ul>
    </Section>
  );
}

const KIND_ICON: Record<string, string> = {
  detected: "bg-crit",
  recovery_succeeded: "bg-ok",
  recovery_failed: "bg-crit",
  escalated: "bg-crit",
  conditions_cleared: "bg-ok",
  note: "bg-accent",
};

function Timeline({ events }: { events?: TimelineEvent[] }) {
  if (!events) return <div className="p-4"><Skeleton className="h-40" /></div>;
  return (
    <ol className="px-4 py-4">
      {events.map((e, i) => (
        <li key={e.id} className="relative flex gap-3 pb-4 last:pb-0">
          {i < events.length - 1 && <span className="absolute left-[67px] top-3 h-full w-px bg-line" aria-hidden />}
          <span className="num w-14 shrink-0 pt-0.5 text-right font-mono text-2xs text-ink-3">{timeOnly(e.created_at)}</span>
          <span className={cn("relative z-10 mt-1.5 h-2 w-2 shrink-0 rounded-full ring-4 ring-surface", KIND_ICON[e.kind] ?? "bg-ink-3")} />
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-baseline gap-x-2 text-xs text-ink-3">
              <span className="font-medium uppercase tracking-wide">{humanize(e.kind)}</span>
              <span>{e.actor ? e.actor.full_name : "system"}</span>
            </div>
            <p className={cn("mt-0.5 text-sm leading-snug", e.kind === "note" && "rounded bg-surface-2 px-2.5 py-1.5")}>{e.message}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}

function NoteComposer({ inc }: { inc: IncidentDetail }) {
  const { can } = useAuth();
  const [body, setBody] = useState("");
  const add = useAction(() => api.post(`/incidents/${inc.id}/notes`, { body }), { success: "Note added", invalidate: ["timeline"] });
  if (!can("incidents:manage") || inc.status === "closed") return null;
  return (
    <form
      className="flex items-end gap-2 border-t border-line bg-surface-2/40 p-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (body.trim()) add.mutate(undefined, { onSuccess: () => setBody("") });
      }}
    >
      <Textarea aria-label="Investigation note" value={body} onChange={(e) => setBody(e.target.value)} placeholder="Add an investigation note…" className="min-h-[38px]" rows={1} />
      <Button type="submit" size="md" variant="outline" disabled={!body.trim()} loading={add.isPending}>Add note</Button>
    </form>
  );
}

