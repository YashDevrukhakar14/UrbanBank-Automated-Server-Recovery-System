import { useState } from "react";
import { Link } from "react-router-dom";
import { Pencil } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useAlertRules, useAlerts } from "@/lib/queries";
import { useUrlState } from "@/lib/useUrlState";
import { CATEGORY_LABEL, duration, relativeTime } from "@/lib/format";
import type { AlertRule, Severity } from "@/lib/types";
import { SeverityBadge } from "@/components/ui/badges";
import { Button } from "@/components/ui/button";
import { DebouncedSearchInput, Field, Input, Segmented, Select, Switch } from "@/components/ui/form";
import { Dialog } from "@/components/ui/overlay";
import { EmptyState, ErrorState, Mono, PageHeader, SkeletonRows } from "@/components/ui/layout";
import { Pagination, Table, Td, Th, THead, Tr } from "@/components/ui/table";

const DEFAULTS = { tab: "firing", q: "", severity: "", server: "", page: "1" };

export default function AlertsPage() {
  const [f, set] = useUrlState(DEFAULTS);
  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Alerts"
        title="Alert management"
        description="One firing alert per rule and server: repeated breaches increment the occurrence count instead of creating duplicates. Alerts resolve automatically when the condition clears."
        actions={
          <Segmented ariaLabel="View" value={f.tab} onChange={(v) => set({ tab: v })}
            options={[{ value: "firing", label: "Firing" }, { value: "resolved", label: "History" }, { value: "rules", label: "Rules" }]} />
        }
      />
      {f.tab === "rules" ? <Rules /> : <AlertList f={f} set={set} />}
    </div>
  );
}

function AlertList({ f, set }: { f: typeof DEFAULTS; set: (p: Partial<typeof DEFAULTS>, resetPage?: boolean) => void }) {
  const { can } = useAuth();
  const { data, isLoading, error, refetch } = useAlerts({
    status: f.tab,
    q: f.q,
    severity: f.severity ? [f.severity] : undefined,
    server_id: f.server,
    page: f.page,
    page_size: 25,
  });
  const ack = useAction((id: number) => api.post(`/alerts/${id}/acknowledge`), { success: "Alert acknowledged", invalidate: ["alerts"] });
  const firing = f.tab === "firing";

  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
        <DebouncedSearchInput placeholder="Message or hostname" className="w-full sm:w-64" value={f.q}
          onDebouncedChange={(q) => set({ q })} aria-label="Search alerts" />
        <Select value={f.severity} onChange={(e) => set({ severity: e.target.value })} className="w-40" aria-label="Severity">
          <option value="">Any severity</option>
          {["critical", "high", "medium", "low", "info"].map((s) => <option key={s} value={s}>{s}</option>)}
        </Select>
        {f.server && <Button size="sm" variant="ghost" onClick={() => set({ server: "" })}>Clear server filter ×</Button>}
      </div>
      <div className="panel overflow-hidden">
        {error ? <ErrorState error={error} onRetry={() => refetch()} /> : isLoading ? <SkeletonRows /> : !data?.items.length ? (
          <EmptyState title={firing ? "Nothing is firing" : "No resolved alerts"} description={firing ? "All rule conditions are within thresholds." : undefined} />
        ) : (
          <>
            <Table>
              <THead>
                <tr>
                  <Th>Severity</Th><Th>Alert</Th><Th>Server</Th><Th>Incident</Th>
                  <Th className="text-right">{firing ? "Firing for" : "Duration"}</Th>
                  <Th className="text-right">Samples</Th>
                  {firing && <Th className="text-right">Acknowledge</Th>}
                </tr>
              </THead>
              <tbody>
                {data.items.map((a) => (
                  <Tr key={a.id}>
                    <Td><SeverityBadge severity={a.severity} /></Td>
                    <Td className="max-w-[440px]">
                      <div className="truncate font-medium">{a.rule_name}</div>
                      <div className="truncate text-xs text-ink-3">{a.message}</div>
                    </Td>
                    <Td>
                      <Link to={`/infrastructure/${a.server_id}`} className="font-mono text-[12.5px] hover:text-accent">{a.hostname}</Link>
                      <div className="font-mono text-2xs text-ink-3">{a.branch_code}</div>
                    </Td>
                    <Td>
                      {a.incident_reference ? (
                        <Link to={`/incidents/${a.incident_reference}`} className="font-mono text-[12.5px] hover:text-accent">{a.incident_reference}</Link>
                      ) : <span className="text-xs text-ink-3">notify only</span>}
                    </Td>
                    <Td className="num text-right font-mono text-xs">
                      {duration(((a.resolved_at ? new Date(a.resolved_at).getTime() : Date.now()) - new Date(a.started_at).getTime()) / 1000)}
                    </Td>
                    <Td className="num text-right font-mono text-xs text-ink-2">{a.occurrences}</Td>
                    {firing && (
                      <Td className="text-right">
                        {a.acknowledged_at ? (
                          <span className="text-xs text-ink-3">ack {relativeTime(a.acknowledged_at)}</span>
                        ) : (
                          <Button size="sm" variant="ghost" disabled={!can("incidents:manage")} onClick={() => ack.mutate(a.id)}>Acknowledge</Button>
                        )}
                      </Td>
                    )}
                  </Tr>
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

function Rules() {
  const { can } = useAuth();
  const { data, isLoading, error, refetch } = useAlertRules();
  const [editing, setEditing] = useState<AlertRule | null>(null);
  const toggle = useAction((r: AlertRule) => api.patch(`/alert-rules/${r.id}`, { enabled: !r.enabled }), {
    success: "Rule updated",
    invalidate: ["alert-rules"],
  });
  const editable = can("alert_rules:manage");

  return (
    <div className="panel overflow-hidden">
      {error ? <ErrorState error={error} onRetry={() => refetch()} /> : isLoading || !data ? <SkeletonRows /> : (
        <Table>
          <THead>
            <tr><Th>Rule</Th><Th>Condition</Th><Th>Severity</Th><Th>Opens incident as</Th><Th className="text-right">Firing</Th><Th className="text-right">Enabled</Th><Th /></tr>
          </THead>
          <tbody>
            {data.map((r) => (
              <Tr key={r.id}>
                <Td>
                  <div className="font-medium">{r.name}</div>
                  <Mono className="text-2xs text-ink-3">{r.key}</Mono>
                </Td>
                <Td><Mono className="text-xs">{r.metric} {r.operator} {r.threshold} × {r.consecutive_samples}</Mono></Td>
                <Td><SeverityBadge severity={r.severity} /></Td>
                <Td className="text-ink-2">{CATEGORY_LABEL[r.category]}</Td>
                <Td className={r.firing ? "num text-right font-medium text-crit" : "num text-right text-ink-3"}>{r.firing}</Td>
                <Td className="text-right">
                  <Switch label={`Enable ${r.name}`} checked={r.enabled} disabled={!editable} onCheckedChange={() => toggle.mutate(r)} />
                </Td>
                <Td className="w-10 text-right">
                  {editable && (
                    <Button size="icon" variant="ghost" aria-label={`Edit ${r.name}`} onClick={() => setEditing(r)}>
                      <Pencil className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      )}
      {editing && <RuleEditor rule={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

function RuleEditor({ rule, onClose }: { rule: AlertRule; onClose: () => void }) {
  const boolean = ["heartbeat", "health_check_ok", "service_up"].includes(rule.metric);
  const [threshold, setThreshold] = useState(String(rule.threshold));
  const [consecutive, setConsecutive] = useState(String(rule.consecutive_samples));
  const [severity, setSeverity] = useState<Severity>(rule.severity);
  const save = useAction(
    () =>
      api.patch(`/alert-rules/${rule.id}`, {
        ...(boolean ? {} : { threshold: Number(threshold) }),
        consecutive_samples: Number(consecutive),
        severity,
      }),
    { success: "Rule saved", invalidate: ["alert-rules"] },
  );
  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={`Edit rule · ${rule.name}`}
      description="Changes apply from the next monitoring cycle and are recorded in the audit trail."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button variant="primary" loading={save.isPending} onClick={() => save.mutate(undefined, { onSuccess: onClose })}>Save rule</Button>
        </>
      }
    >
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label={`Threshold (${rule.operator})`} htmlFor="thr" hint={boolean ? "Fixed for health signals" : undefined}>
          <Input id="thr" type="number" step="0.1" value={threshold} disabled={boolean} onChange={(e) => setThreshold(e.target.value)} />
        </Field>
        <Field label="Consecutive samples" htmlFor="cons">
          <Input id="cons" type="number" min={1} max={20} value={consecutive} onChange={(e) => setConsecutive(e.target.value)} />
        </Field>
        <Field label="Severity" htmlFor="sev">
          <Select id="sev" value={severity} onChange={(e) => setSeverity(e.target.value as Severity)}>
            {["critical", "high", "medium", "low", "info"].map((s) => <option key={s}>{s}</option>)}
          </Select>
        </Field>
      </div>
    </Dialog>
  );
}
