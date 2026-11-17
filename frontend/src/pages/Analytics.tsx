import { Link } from "react-router-dom";
import { Info } from "lucide-react";
import { useReliability } from "@/lib/queries";
import { useUrlState } from "@/lib/useUrlState";
import { CATEGORY_LABEL, cn, dateTime, duration, percent } from "@/lib/format";
import { Segmented } from "@/components/ui/form";
import { Tooltip } from "@/components/ui/overlay";
import { EmptyState, ErrorState, Mono, Notice, PageHeader, Section, Skeleton } from "@/components/ui/layout";
import { AvailabilityLine, StackedBars } from "@/components/charts";
import { Table, Td, Th, THead, Tr } from "@/components/ui/table";

export default function AnalyticsPage() {
  const [f, set] = useUrlState({ window: "7d" });
  const { data, error, refetch, isFetching } = useReliability(f.window);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Reliability analytics"
        title="Availability, detection and recovery"
        description="Every figure states its window and denominator. Values without data are shown as “—”, never as 100%."
        actions={
          <Segmented ariaLabel="Window" value={f.window} onChange={(v) => set({ window: v })}
            options={[{ value: "24h", label: "24 hours" }, { value: "7d", label: "7 days" }, { value: "30d", label: "30 days" }]} />
        }
        meta={data && <span className={cn(isFetching && "opacity-60")}>Window {dateTime(data.from)} → {dateTime(data.to)}</span>}
      />

      {error ? <ErrorState error={error} onRetry={() => refetch()} /> : !data ? <Skeleton className="h-96" /> : (
        <>
          <ProvenanceNotice origin={data.incidents.origin} />

          <section className="panel grid grid-cols-2 divide-line md:grid-cols-5 md:divide-x">
            <Metric label="Availability" value={percent(data.availability.overall)} definition={data.definitions.availability}
              sub={`${data.availability.available_samples.toLocaleString()} / ${data.availability.total_samples.toLocaleString()} samples`} />
            <Metric label="MTTD" value={duration(data.mttd_seconds)} definition={data.definitions.mttd} sub={`${data.incidents.detected} incidents detected`} />
            <Metric label="MTTR" value={duration(data.mttr_seconds)} definition={data.definitions.mttr} sub={`${data.incidents.resolved} incidents resolved`} />
            <Metric label="Recovery success" value={percent(data.recovery.success_rate, 1)} definition={data.definitions.recovery_success_rate}
              sub={`${data.recovery.succeeded} of ${data.recovery.attempts} executions`} />
            <Metric label="First-attempt success" value={percent(data.recovery.first_attempt_success_rate, 1)}
              definition="Share of first attempts (attempt = 1) that passed verification." sub={`MTTR via recovery ${duration(data.mttr_recovery_seconds)}`} />
          </section>

          <div className="grid gap-6 lg:grid-cols-2">
            <Section title="Daily availability" description="Sample-weighted across all servers">
              {data.availability.total_samples ? <AvailabilityLine data={data.availability.daily} /> : <EmptyState title="No samples in this window" />}
            </Section>
            <Section title="Incidents by detection day">
              <StackedBars
                data={data.incidents.trend}
                keys={[
                  { key: "critical", label: "Critical", color: "rgb(var(--sev-critical))" },
                  { key: "high", label: "High", color: "rgb(var(--sev-high))" },
                  { key: "medium", label: "Medium", color: "rgb(var(--sev-medium))" },
                  { key: "low", label: "Low", color: "rgb(var(--sev-low))" },
                ]}
              />
            </Section>
          </div>

          <div className="grid gap-6 lg:grid-cols-[1fr_1fr_1fr]">
            <Section title="Incidents by category">
              <CategoryBars counts={data.incidents.by_category} />
            </Section>
            <Section title="Least available branches" flush>
              <Table>
                <THead><tr><Th>Branch</Th><Th className="text-right">Availability</Th></tr></THead>
                <tbody>
                  {data.availability.by_branch.slice(0, 8).map((b) => (
                    <Tr key={b.branch_id}>
                      <Td><Link to={`/branches/${b.branch_id}`} className="hover:text-accent"><Mono className="text-ink-2">{b.code}</Mono> {b.name}</Link></Td>
                      <Td className="num text-right font-mono text-xs">{percent(b.availability)}</Td>
                    </Tr>
                  ))}
                </tbody>
              </Table>
            </Section>
            <Section title="Least available servers" flush>
              <Table>
                <THead><tr><Th>Server</Th><Th className="text-right">Availability</Th></tr></THead>
                <tbody>
                  {data.availability.worst_servers.map((s) => (
                    <Tr key={s.server_id}>
                      <Td><Link to={`/infrastructure/${s.server_id}`} className="font-mono text-[12.5px] hover:text-accent">{s.hostname}</Link></Td>
                      <Td className="num text-right font-mono text-xs">{percent(s.availability)}</Td>
                    </Tr>
                  ))}
                </tbody>
              </Table>
            </Section>
          </div>
        </>
      )}
    </div>
  );
}

function Metric({ label, value, sub, definition }: { label: string; value: string; sub: string; definition: string }) {
  return (
    <div className="p-4">
      <div className="flex items-center gap-1">
        <span className="label">{label}</span>
        <Tooltip content={definition}>
          <button className="text-ink-3 hover:text-ink" aria-label={`How ${label} is calculated`}><Info className="h-3 w-3" /></button>
        </Tooltip>
      </div>
      <div className="num mt-1 text-[22px] font-semibold tracking-tight">{value}</div>
      <div className="mt-0.5 text-xs text-ink-3">{sub}</div>
    </div>
  );
}

function CategoryBars({ counts }: { counts: Record<string, number> }) {
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  if (entries.every(([, v]) => v === 0)) return <EmptyState title="No incidents in this window" />;
  return (
    <ul className="space-y-2.5">
      {entries.map(([k, v]) => (
        <li key={k} className="text-sm">
          <div className="flex justify-between"><span className="text-ink-2">{CATEGORY_LABEL[k]}</span><span className="num font-mono text-xs">{v}</span></div>
          <div className="mt-1 h-1.5 rounded-full bg-surface-3"><div className="h-full rounded-full bg-accent" style={{ width: `${(v / max) * 100}%` }} /></div>
        </li>
      ))}
    </ul>
  );
}

function ProvenanceNotice({ origin }: { origin: Record<string, number> }) {
  const seed = origin.seed ?? 0;
  const runtime = origin.runtime ?? 0;
  if (!seed && !runtime) return null;
  return (
    <Notice icon={<Info className="h-4 w-4 text-accent" />}>
      <strong>Data provenance:</strong> {runtime} incident{runtime === 1 ? "" : "s"} produced by live monitoring of the simulated fleet
      {seed > 0 && <>, {seed} from generated seed history (installed with the demo so trends are visible on day one)</>}. Availability
      is computed from hourly rollups of simulated agent samples.
    </Notice>
  );
}
