import { Fragment, useState } from "react";
import { Link } from "react-router-dom";
import { Check, ChevronRight, X } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useExecutions, useRunbooks } from "@/lib/queries";
import { useUrlState } from "@/lib/useUrlState";
import { CATEGORY_LABEL, cn, duration, percent, relativeTime } from "@/lib/format";
import type { Runbook } from "@/lib/types";
import { ExecutionBadge, Tag } from "@/components/ui/badges";
import { Button } from "@/components/ui/button";
import { Segmented, Select, Switch } from "@/components/ui/form";
import { EmptyState, ErrorState, Mono, Notice, PageHeader, SkeletonRows } from "@/components/ui/layout";
import { Pagination, Table, Td, Th, THead, Tr } from "@/components/ui/table";

const DEFAULTS = { tab: "executions", status: "", page: "1" };

export default function RecoveryPage() {
  const [f, set] = useUrlState(DEFAULTS);
  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Recovery operations"
        title={f.tab === "runbooks" ? "Runbooks" : "Execution history"}
        description="Runbooks are explicit, ordered steps executed through an adapter. Every execution ends with a verification probe; an action that ran is not treated as a recovery."
        actions={
          <Segmented ariaLabel="View" value={f.tab} onChange={(v) => set({ tab: v })}
            options={[{ value: "executions", label: "Executions" }, { value: "runbooks", label: "Runbooks" }]} />
        }
      />
      {f.tab === "runbooks" ? <Runbooks /> : <ExecutionList status={f.status} page={f.page} set={set} />}
    </div>
  );
}

function ExecutionList({ status, page, set }: { status: string; page: string; set: (p: Partial<typeof DEFAULTS>, r?: boolean) => void }) {
  const { can } = useAuth();
  const [open, setOpen] = useState<number | null>(null);
  const { data, isLoading, error, refetch } = useExecutions({ status, page, page_size: 20 });
  const cancel = useAction((id: number) => api.post(`/recovery/executions/${id}/cancel`), {
    success: "Execution cancelled",
    invalidate: ["executions", "incident"],
  });
  return (
    <>
      <Select value={status} onChange={(e) => set({ status: e.target.value })} className="w-44" aria-label="Status">
        <option value="">All outcomes</option>
        {["pending", "running", "succeeded", "failed", "timed_out", "cancelled"].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
      </Select>
      <div className="panel overflow-hidden">
        {error ? <ErrorState error={error} onRetry={() => refetch()} /> : isLoading ? <SkeletonRows /> : !data?.items.length ? (
          <EmptyState title="No executions" description="Run a runbook from an incident to see it here." />
        ) : (
          <>
            <Table>
              <THead>
                <tr><Th className="w-6" /><Th>Outcome</Th><Th>Runbook</Th><Th>Incident</Th><Th>Server</Th><Th>Attempt</Th><Th>Trigger</Th><Th className="text-right">Duration</Th><Th className="text-right">Queued</Th><Th /></tr>
              </THead>
              <tbody>
                {data.items.map((e) => (
                  <Fragment key={e.id}>
                    <Tr onClick={() => setOpen(open === e.id ? null : e.id)}>
                      <Td><ChevronRight className={cn("h-3.5 w-3.5 text-ink-3 transition-transform", open === e.id && "rotate-90")} /></Td>
                      <Td><ExecutionBadge status={e.status} /></Td>
                      <Td className="font-medium">{e.runbook_name}</Td>
                      <Td>
                        <Link to={`/incidents/${e.incident_reference}`} onClick={(ev) => ev.stopPropagation()} className="font-mono text-[12.5px] hover:text-accent">
                          {e.incident_reference}
                        </Link>
                      </Td>
                      <Td><Mono className="text-ink-2">{e.hostname}</Mono></Td>
                      <Td className="num font-mono text-xs">{e.attempt}</Td>
                      <Td className="text-ink-2">{e.trigger}</Td>
                      <Td className="num text-right font-mono text-xs">{duration(e.duration_seconds)}</Td>
                      <Td className="text-right text-xs text-ink-3">{relativeTime(e.queued_at)}</Td>
                      <Td className="text-right">
                        {e.status === "pending" && can("recovery:execute") && (
                          <Button size="sm" variant="ghost" onClick={(ev) => { ev.stopPropagation(); cancel.mutate(e.id); }}>Cancel</Button>
                        )}
                      </Td>
                    </Tr>
                    {open === e.id && (
                      <tr className="border-b border-line bg-surface-2/40">
                        <td colSpan={10} className="px-10 py-3">
                          <ol className="space-y-1">
                            {e.step_results.map((s) => (
                              <li key={s.index} className="flex items-start gap-2 text-xs">
                                {s.ok ? <Check className="mt-0.5 h-3 w-3 text-ok" /> : <X className="mt-0.5 h-3 w-3 text-crit" />}
                                <span>{s.label}</span><span className="text-ink-3">— {s.detail}</span>
                              </li>
                            ))}
                          </ol>
                          {e.verification?.passed !== undefined && (
                            <p className={cn("mt-2 text-xs", e.verification.passed ? "text-ok" : "text-crit")}>
                              Verification {e.verification.passed ? "passed" : "failed"}
                              {e.verification.rules_evaluated !== undefined && ` · ${e.verification.rules_evaluated} rules evaluated`}
                              {!!e.verification.breached_rules?.length && ` · breaching: ${e.verification.breached_rules.join(", ")}`}
                            </p>
                          )}
                          {e.error && <p className="mt-1 text-xs text-crit">{e.error}</p>}
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </Table>
            <Pagination meta={data.meta} onPage={(p) => set({ page: String(p) }, false)} />
          </>
        )}
      </div>
    </>
  );
}

function Runbooks() {
  const { can } = useAuth();
  const { data, isLoading, error, refetch } = useRunbooks();
  const update = useAction(({ id, body }: { id: number; body: Partial<Runbook> }) => api.patch(`/runbooks/${id}`, body), {
    success: "Runbook updated",
    invalidate: ["runbooks"],
  });
  const editable = can("runbooks:manage");
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (isLoading || !data) return <SkeletonRows />;
  return (
    <div className="space-y-4">
      <Notice>
        <strong>Auto-execute</strong> runs a runbook as soon as a matching incident opens, but only when the global setting
        <Mono className="mx-1">recovery.auto_execute_enabled</Mono> is on (Settings). Default is manual.
      </Notice>
      <div className="grid gap-4 lg:grid-cols-2">
        {data.map((rb) => (
          <article key={rb.id} className={cn("panel flex flex-col", !rb.enabled && "opacity-60")}>
            <header className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
              <div>
                <h3 className="text-sm font-semibold">{rb.name}</h3>
                <Mono className="text-2xs text-ink-3">{rb.key}</Mono>
              </div>
              <div className="flex items-center gap-3 text-xs text-ink-2">
                <label className="flex items-center gap-2">Enabled
                  <Switch label="Enabled" checked={rb.enabled} disabled={!editable} onCheckedChange={(v) => update.mutate({ id: rb.id, body: { enabled: v } })} />
                </label>
                <label className="flex items-center gap-2">Auto
                  <Switch label="Auto-execute" checked={rb.auto_execute} disabled={!editable} onCheckedChange={(v) => update.mutate({ id: rb.id, body: { auto_execute: v } })} />
                </label>
              </div>
            </header>
            <div className="flex-1 space-y-3 px-4 py-3">
              <p className="text-sm text-ink-2">{rb.description}</p>
              <div className="flex flex-wrap gap-1">{rb.categories.map((c) => <Tag key={c}>{CATEGORY_LABEL[c]}</Tag>)}</div>
              <ol className="space-y-1 border-l border-line pl-3">
                {rb.steps.map((s, i) => (
                  <li key={i} className="font-mono text-xs text-ink-2"><span className="text-ink-3">{i + 1}.</span> {s.label}</li>
                ))}
                <li className="font-mono text-xs text-ok">✓ verify against all enabled rules</li>
              </ol>
            </div>
            <footer className="grid grid-cols-4 divide-x divide-line border-t border-line text-center text-xs">
              <div className="p-2"><div className="label">Attempts</div><div className="num font-mono">{rb.max_attempts}</div></div>
              <div className="p-2"><div className="label">Step timeout</div><div className="num font-mono">{rb.step_timeout_seconds}s</div></div>
              <div className="p-2"><div className="label">Min role</div><div>{rb.min_role}</div></div>
              <div className="p-2"><div className="label">Success · 30d</div>
                <div className="num font-mono">{rb.success_rate_30d === null ? "no runs" : `${percent(rb.success_rate_30d, 0)} of ${rb.executions_30d}`}</div>
              </div>
            </footer>
          </article>
        ))}
      </div>
    </div>
  );
}
