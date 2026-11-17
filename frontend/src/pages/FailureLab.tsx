import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Check, CircleDashed, FlaskConical, ShieldAlert } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useBranch, useBranches, useFault, useFaults, useIncident, useScenarios, useServer } from "@/lib/queries";
import { CATEGORY_LABEL, cn, duration, humanize, relativeTime } from "@/lib/format";
import type { Fault, Scenario } from "@/lib/types";
import { IncidentStatusBadge, SimulatedTag, StatusDot } from "@/components/ui/badges";
import { Button, ButtonLink } from "@/components/ui/button";
import { Field, Input, Segmented, Select } from "@/components/ui/form";
import { ConfirmDialog } from "@/components/ui/overlay";
import { EmptyState, Mono, Notice, PageHeader, Section, SkeletonRows } from "@/components/ui/layout";
import { Table, Td, Th, THead, Tr } from "@/components/ui/table";

type Behavior = "recoverable" | "unrecoverable" | "timeout";
const BEHAVIORS: { value: Behavior; label: string; hint: string }[] = [
  { value: "recoverable", label: "Recoverable", hint: "The matching runbook action clears the fault; verification passes." },
  { value: "unrecoverable", label: "Unrecoverable", hint: "Actions are acknowledged but the fault persists; verification fails, retries, then escalates." },
  { value: "timeout", label: "Agent timeout", hint: "Remediation steps never answer and hit the step timeout." },
];

export default function FailureLabPage() {
  const { can } = useAuth();
  const [params] = useSearchParams();
  const { data: scenarios } = useScenarios();
  const { data: branches } = useBranches();
  const preselected = params.get("server");
  const [branchId, setBranchId] = useState<number | null>(null);
  const [serverId, setServerId] = useState<number | null>(preselected ? Number(preselected) : null);
  const [scenario, setScenario] = useState<string>("cpu_saturation");
  const [severity, setSeverity] = useState("high");
  const [behavior, setBehavior] = useState<Behavior>("recoverable");
  const [note, setNote] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [runId, setRunId] = useState<number | null>(null);

  const { data: preServer } = useServer(preselected ? Number(preselected) : 0);
  const effectiveBranch = branchId ?? preServer?.branch_id ?? branches?.[0]?.id ?? 0;
  const { data: branch } = useBranch(effectiveBranch);
  const selectedScenario = scenarios?.find((s) => s.key === scenario);
  const server = branch?.servers.find((s) => s.id === serverId);

  const inject = useAction(
    () => api.post<Fault>("/simulation/faults", { server_id: serverId, scenario, severity, recovery_behavior: behavior, note: note || undefined }),
    { success: (f) => `Fault injected on ${f.hostname}`, invalidate: ["faults", "overview"] },
  );

  if (!can("simulation:run")) {
    return (
      <div className="space-y-5">
        <PageHeader eyebrow="Failure Lab" title="Failure simulation" />
        <Notice tone="warn" icon={<ShieldAlert className="h-4 w-4 text-warn" />}>Running simulations requires the Infrastructure Engineer or Administrator role.</Notice>
        <ActiveFaults />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Failure Lab"
        title="Simulate an infrastructure failure"
        description="Inject a deterministic fault into a simulated branch agent, then watch the platform detect it, open an incident and verify recovery."
        meta={<><SimulatedTag /><span>Affects simulated agents only. No host, container or network is touched.</span></>}
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_400px]">
        <div className="space-y-6">
          <Section title="1 · Target">
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Branch" htmlFor="branch">
                <Select id="branch" value={effectiveBranch} onChange={(e) => { setBranchId(Number(e.target.value)); setServerId(null); }}>
                  {branches?.map((b) => <option key={b.id} value={b.id}>{b.code} · {b.name}</option>)}
                </Select>
              </Field>
              <Field label="Server" htmlFor="server">
                <Select id="server" value={serverId ?? ""} onChange={(e) => setServerId(Number(e.target.value) || null)}>
                  <option value="">Select a server…</option>
                  {branch?.servers.map((s) => <option key={s.id} value={s.id}>{s.hostname} · {s.role}</option>)}
                </Select>
              </Field>
            </div>
            {server && (
              <p className="mt-3 flex items-center gap-2 text-xs text-ink-3">
                <StatusDot status={server.status} /> currently {server.status} · <Mono>{server.ip_address}</Mono>
              </p>
            )}
          </Section>

          <Section title="2 · Scenario">
            <div className="grid gap-2 sm:grid-cols-2" role="radiogroup" aria-label="Failure scenario">
              {scenarios?.map((s) => <ScenarioCard key={s.key} s={s} selected={scenario === s.key} onSelect={() => setScenario(s.key)} />)}
            </div>
          </Section>

          <Section title="3 · Parameters">
            <div className="space-y-5">
              <Field label="Severity" hint={selectedScenario && !selectedScenario.severity_sensitive ? "This scenario is binary: it always produces critical alerts." : "Controls magnitude: low–high cross the 'high' threshold, critical crosses the 'critical' threshold."}>
                <Segmented ariaLabel="Severity" value={severity} onChange={setSeverity}
                  options={["low", "medium", "high", "critical"].map((v) => ({ value: v, label: humanize(v) }))} />
              </Field>
              <Field label="Recovery behaviour" hint={BEHAVIORS.find((b) => b.value === behavior)?.hint}>
                <Segmented ariaLabel="Recovery behaviour" value={behavior} onChange={setBehavior}
                  options={BEHAVIORS.map((b) => ({ value: b.value, label: b.label }))} />
              </Field>
              <Field label="Note (optional)" htmlFor="note">
                <Input id="note" maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Interview demo — CPU runaway on payments switch" />
              </Field>
            </div>
          </Section>

          <div className="flex items-center justify-end gap-3">
            <span className="text-xs text-ink-3">{server ? <>Target <Mono>{server.hostname}</Mono></> : "Choose a server to continue"}</span>
            <Button variant="primary" disabled={!serverId} onClick={() => setConfirm(true)}>
              <FlaskConical className="h-3.5 w-3.5" /> Inject fault
            </Button>
          </div>
        </div>

        <div className="space-y-6">
          <LiveRun faultId={runId} />
          <ActiveFaults />
        </div>
      </div>

      <ConfirmDialog
        open={confirm}
        onOpenChange={setConfirm}
        title="Inject simulated fault?"
        description={<>This marks <Mono>{server?.hostname}</Mono> as experiencing <strong>{selectedScenario?.name}</strong> ({severity}, {behavior}). Real infrastructure is not affected. The action is audited.</>}
        confirmLabel="Inject fault"
        danger
        loading={inject.isPending}
        onConfirm={() => inject.mutate(undefined, { onSuccess: (f) => { setRunId(f.id); setConfirm(false); } })}
      />
    </div>
  );
}

function ScenarioCard({ s, selected, onSelect }: { s: Scenario; selected: boolean; onSelect: () => void }) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      onClick={onSelect}
      className={cn("rounded-md border p-3 text-left transition-colors", selected ? "border-accent bg-accent-soft" : "border-line hover:border-line-strong")}
    >
      <div className="text-sm font-medium">{s.name}</div>
      <p className="mt-0.5 text-xs text-ink-2">{s.description}</p>
      <p className="mt-2 font-mono text-2xs text-ink-3">signals: {s.signals.join(", ")}</p>
    </button>
  );
}

function LiveRun({ faultId }: { faultId: number | null }) {
  const { data: fault } = useFault(faultId);
  const ref = fault?.incident_reference ?? "";
  const { data: inc } = useIncident(ref, Boolean(ref));
  const incident = ref ? inc : undefined;

  const steps = useMemo(() => {
    const detected = Boolean(fault?.incident_id);
    const recovering = incident && ["recovery_in_progress", "resolved", "closed"].includes(incident.status);
    const verified = incident?.status === "resolved" && incident.resolved_by_recovery;
    return [
      { label: "Fault injected into simulated agent", done: Boolean(fault), at: fault?.started_at },
      { label: "Detected by monitoring · incident opened", done: detected, at: incident?.detected_at, extra: incident ? `TTD ${duration(incident.time_to_detect_seconds)}` : undefined },
      { label: "Recovery runbook executing", done: Boolean(recovering), at: incident?.executions.at(-1)?.started_at ?? undefined },
      { label: incident?.escalated ? "Recovery failed — escalated" : "Recovery verified healthy", done: Boolean(verified), failed: incident?.escalated, at: incident?.resolved_at },
    ];
  }, [fault, incident]);

  return (
    <Section title="Live run" description={faultId ? undefined : "Inject a fault to follow it through the workflow."}>
      {!faultId ? (
        <EmptyState icon={<FlaskConical className="h-5 w-5" />} title="No run in progress" />
      ) : (
        <div className="space-y-4">
          <ol className="space-y-3">
            {steps.map((s, i) => {
              const active = !s.done && (i === 0 || steps[i - 1].done);
              return (
                <li key={i} className="flex gap-3">
                  <span className={cn("mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border",
                    s.done ? "border-ok bg-ok text-white" : s.failed ? "border-crit text-crit" : active ? "border-accent text-accent" : "border-line-strong text-ink-3")}>
                    {s.done ? <Check className="h-3 w-3" /> : active ? <CircleDashed className="h-3 w-3 animate-spin" /> : null}
                  </span>
                  <div className="text-sm">
                    <div className={cn(s.done ? "text-ink" : active ? "text-ink" : "text-ink-3", s.failed && "text-crit")}>{s.label}</div>
                    <div className="text-xs text-ink-3">{s.at ? relativeTime(s.at) : active ? "waiting…" : ""}{s.extra ? ` · ${s.extra}` : ""}</div>
                  </div>
                </li>
              );
            })}
          </ol>
          {incident && (
            <div className="rounded-md border border-line p-3">
              <div className="flex items-center gap-2 text-sm">
                <Mono className="font-medium">{incident.reference}</Mono>
                <IncidentStatusBadge status={incident.status} />
              </div>
              <p className="mt-1 text-xs text-ink-2">{incident.title} · {CATEGORY_LABEL[incident.category]}</p>
              <ButtonLink to={`/incidents/${incident.reference}`} size="sm" variant="primary" className="mt-3">
                Investigate &amp; recover →
              </ButtonLink>
            </div>
          )}
        </div>
      )}
    </Section>
  );
}

function ActiveFaults() {
  const { can } = useAuth();
  const { data, isLoading } = useFaults({ status: "active", page_size: 50 });
  const clear = useAction((id: number) => api.post(`/simulation/faults/${id}/clear`), { success: "Fault cleared", invalidate: ["faults"] });
  return (
    <Section title="Active simulated faults" flush>
      {isLoading ? <SkeletonRows rows={2} /> : !data?.items.length ? (
        <EmptyState title="No active faults" description="The simulated fleet is running clean." />
      ) : (
        <Table>
          <THead><tr><Th>Server</Th><Th>Scenario</Th><Th>Incident</Th><Th /></tr></THead>
          <tbody>
            {data.items.map((f) => (
              <Tr key={f.id}>
                <Td><Mono>{f.hostname}</Mono><div className="text-2xs text-ink-3">{relativeTime(f.started_at)}</div></Td>
                <Td className="text-xs">{humanize(f.scenario)}<div className="text-2xs text-ink-3">{f.severity} · {f.recovery_behavior}</div></Td>
                <Td>{f.incident_reference ? <Link className="font-mono text-xs hover:text-accent" to={`/incidents/${f.incident_reference}`}>{f.incident_reference}</Link> : <span className="text-xs text-ink-3">pending</span>}</Td>
                <Td className="text-right">
                  {can("simulation:run") && <Button size="sm" variant="ghost" onClick={() => clear.mutate(f.id)}>Clear</Button>}
                </Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      )}
    </Section>
  );
}
