import { Link, useNavigate } from "react-router-dom";
import { ArrowUpRight, FlaskConical } from "lucide-react";
import { useOverview } from "@/lib/queries";
import { cn, percent, relativeTime, timeOnly } from "@/lib/format";
import type { BranchSummary, Overview } from "@/lib/types";
import { ExecutionBadge, IncidentStatusBadge, SeverityBadge, SeverityRail, StatusDot } from "@/components/ui/badges";
import { EmptyState, ErrorState, Meter, Mono, Section, Skeleton, Stat, StatusBar } from "@/components/ui/layout";
import { StackedBars } from "@/components/charts";
import { ButtonLink } from "@/components/ui/button";

const HEADLINE: Record<Overview["overall_status"], string> = {
  operational: "All branch infrastructure is operational",
  degraded: "Infrastructure degraded",
  outage: "Active outage",
};

function headline(o: Overview): string {
  if (o.overall_status === "operational") return HEADLINE.operational;
  const parts = [];
  if (o.servers.unavailable) parts.push(`${o.servers.unavailable} server${o.servers.unavailable > 1 ? "s" : ""} unavailable`);
  if (o.servers.degraded) parts.push(`${o.servers.degraded} degraded`);
  const crit = o.incidents.open_by_severity.critical ?? 0;
  if (crit) parts.push(`${crit} critical incident${crit > 1 ? "s" : ""} open`);
  return parts.join(" · ") || HEADLINE[o.overall_status];
}

export default function OverviewPage() {
  const { data, isLoading, error, refetch } = useOverview();

  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (isLoading || !data) return <OverviewSkeleton />;

  const tone = data.overall_status === "operational" ? "ok" : data.overall_status === "degraded" ? "warn" : "crit";

  return (
    <div className="space-y-6">
      {/* Status band */}
      <section className="panel overflow-hidden">
        <div className="flex flex-col gap-4 p-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-start gap-3">
            <StatusDot status={data.overall_status} className="mt-2" />
            <div>
              <div className="label">Network status · {new Date(data.generated_at).toLocaleTimeString("en-GB")}</div>
              <h1 className={cn("mt-1 text-xl font-semibold tracking-tight", tone === "crit" && "text-crit", tone === "warn" && "text-warn")}>
                {headline(data)}
              </h1>
              <p className="mt-1 text-sm text-ink-3">
                {data.branches.total} branches · {data.servers.total} monitored servers · monitor{" "}
                <span className={data.worker.status === "running" ? "text-ok" : "text-warn"}>{data.worker.status}</span>
                {data.worker.last_cycle_at && <> · last cycle {relativeTime(data.worker.last_cycle_at)}</>}
              </p>
            </div>
          </div>
          <ButtonLink to="/simulation" variant="outline" size="sm">
              <FlaskConical className="h-3.5 w-3.5" /> Simulate a failure
            </ButtonLink>
        </div>
        <div className="grid grid-cols-2 divide-line border-t border-line sm:grid-cols-3 lg:grid-cols-5 lg:divide-x">
          <div className="p-4">
            <Stat label="Servers" value={`${data.servers.healthy}/${data.servers.total}`} sub="healthy" />
            <StatusBar className="mt-2" healthy={data.servers.healthy} degraded={data.servers.degraded} unavailable={data.servers.unavailable} />
          </div>
          <div className="p-4">
            <Stat
              label="Open incidents"
              value={data.incidents.open}
              tone={data.incidents.open_by_severity.critical ? "crit" : data.incidents.open ? "warn" : undefined}
              sub={`${data.incidents.open_by_severity.critical ?? 0} critical · ${data.incidents.open_by_severity.high ?? 0} high`}
            />
          </div>
          <div className="p-4">
            <Stat label="Alerts firing" value={data.alerts_firing} sub="deduplicated" />
          </div>
          <div className="p-4">
            <Stat label="Availability · 24h" value={percent(data.availability_24h)} sub="sample-weighted, all servers" />
          </div>
          <div className="p-4">
            <Stat
              label="Branches impacted"
              value={data.branches.degraded + data.branches.unavailable}
              sub={`of ${data.branches.total} branches`}
              tone={data.branches.unavailable ? "crit" : data.branches.degraded ? "warn" : undefined}
            />
          </div>
        </div>
      </section>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="min-w-0 space-y-6">
          <Section
            title="Branch health"
            description="Worst server status per branch. Select a branch for detail."
            actions={<Link to="/branches" className="text-xs text-ink-3 hover:text-ink">All branches</Link>}
          >
            <BranchGrid branches={data.branches.items} />
          </Section>

          <div className="grid gap-6 lg:grid-cols-2">
            <Section title="Incidents · last 7 days" description="By detection date">
              <StackedBars
                data={data.incidents.trend_7d}
                keys={[
                  { key: "critical", label: "Critical", color: "rgb(var(--sev-critical))" },
                  { key: "high", label: "High", color: "rgb(var(--sev-high))" },
                  { key: "other", label: "Other", color: "rgb(var(--sev-info))" },
                ]}
              />
            </Section>
            <Section title="Fleet utilisation" description="Mean of latest samples, simulated agents">
              <div className="space-y-3">
                {(["cpu", "memory", "disk"] as const).map((k) => (
                  <div key={k} className="flex items-center justify-between">
                    <span className="text-sm capitalize text-ink-2">{k}</span>
                    <Meter value={data.utilization[k]} className="[&>div:first-child]:w-40" />
                  </div>
                ))}
              </div>
              <div className="label mt-5 pb-2">Highest utilisation</div>
              <ul className="divide-y divide-line text-sm">
                {data.utilization.hottest.map((s) => (
                  <li key={s.server_id} className="flex items-center justify-between py-1.5">
                    <Link to={`/infrastructure/${s.server_id}`} className="font-mono text-[12.5px] hover:text-accent">
                      {s.hostname}
                    </Link>
                    <span className="num font-mono text-xs text-ink-3">
                      {s.cpu.toFixed(0)} / {s.memory.toFixed(0)} / {s.disk.toFixed(0)}
                    </span>
                  </li>
                ))}
              </ul>
            </Section>
          </div>
        </div>

        <div className="min-w-0 space-y-6">
          <Section
            title="Active incidents"
            flush
            actions={<Link to="/incidents?open_only=true" className="text-xs text-ink-3 hover:text-ink">View all</Link>}
          >
            {data.incidents.items.length === 0 ? (
              <EmptyState title="No open incidents" description="Monitoring is watching every server." />
            ) : (
              <ul className="divide-y divide-line">
                {data.incidents.items.map((i) => (
                  <li key={i.id}>
                    <Link to={`/incidents/${i.reference}`} className="flex gap-3 px-4 py-3 hover:bg-surface-2/70">
                      <div className="w-[3px] self-stretch"><SeverityRail severity={i.severity} /></div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2 text-xs">
                          <Mono className="text-ink-2">{i.reference}</Mono>
                          <SeverityBadge severity={i.severity} compact />
                          {i.escalated && <span className="text-2xs font-medium text-crit">ESCALATED</span>}
                          <span className="ml-auto text-ink-3">{relativeTime(i.detected_at)}</span>
                        </div>
                        <div className="mt-1 truncate text-sm font-medium">{i.title}</div>
                        <div className="mt-0.5 flex items-center gap-2 text-xs text-ink-3">
                          <span className="font-mono">{i.branch_code}</span>
                          <IncidentStatusBadge status={i.status} />
                        </div>
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Section>

          <Section title="Recovery activity" flush actions={<Link to="/recovery" className="text-xs text-ink-3 hover:text-ink">Runbooks</Link>}>
            {data.recovery.length === 0 ? (
              <EmptyState title="No recovery executions yet" />
            ) : (
              <ul className="divide-y divide-line text-sm">
                {data.recovery.map((r) => (
                  <li key={r.id} className="flex items-center gap-3 px-4 py-2.5">
                    <ExecutionBadge status={r.status} />
                    <div className="min-w-0 flex-1">
                      <div className="truncate">{r.runbook}</div>
                      <div className="truncate font-mono text-2xs text-ink-3">
                        {r.hostname} · attempt {r.attempt}
                      </div>
                    </div>
                    <Link to={`/incidents/${r.incident_id}`} className="text-ink-3 hover:text-ink" aria-label="Open incident">
                      <ArrowUpRight className="h-3.5 w-3.5" />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Section>

          <Section title="Event stream" flush>
            {data.events.length === 0 ? (
              <EmptyState title="Quiet so far" description="Detections and recoveries will appear here." />
            ) : (
              <ol className="relative space-y-0 px-4 py-3">
                {data.events.map((e) => (
                  <li key={e.id} className="relative flex gap-3 pb-3 last:pb-0">
                    <span className="num w-14 shrink-0 pt-0.5 font-mono text-2xs text-ink-3">{timeOnly(e.created_at)}</span>
                    <div className="min-w-0 border-l border-line pl-3">
                      <Link to={`/incidents/${e.reference}`} className="font-mono text-2xs text-ink-3 hover:text-accent">
                        {e.reference}
                      </Link>
                      <p className="text-sm leading-snug">{e.message}</p>
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </Section>
        </div>
      </div>
    </div>
  );
}

function BranchGrid({ branches }: { branches: BranchSummary[] }) {
  const navigate = useNavigate();
  return (
    <div className="grid grid-cols-1 gap-px overflow-hidden rounded-md border border-line bg-line sm:grid-cols-2 lg:grid-cols-3">
      {branches.map((b) => (
        <button
          key={b.id}
          onClick={() => navigate(`/branches/${b.id}`)}
          className="group flex flex-col gap-2 bg-surface p-3 text-left transition-colors hover:bg-surface-2"
        >
          <div className="flex items-center gap-2">
            <StatusDot status={b.status} />
            <Mono className="text-ink-2">{b.code}</Mono>
            {b.open_incidents > 0 && (
              <span className="ml-auto rounded-sm bg-crit/10 px-1.5 text-2xs font-medium text-crit">
                {b.open_incidents} open
              </span>
            )}
          </div>
          <div className="truncate text-sm font-medium">
            {b.name} <span className="font-normal text-ink-3">· {b.city}</span>
          </div>
          <div className="flex items-center gap-1" aria-label={`${b.servers_total} servers`}>
            {Array.from({ length: b.servers_total }).map((_, i) => (
              <span
                key={i}
                className={cn(
                  "h-1.5 flex-1 rounded-sm",
                  i < b.servers_unavailable ? "bg-crit" : i < b.servers_unavailable + b.servers_degraded ? "bg-warn" : "bg-ok/70",
                )}
              />
            ))}
          </div>
          <div className="num flex justify-between text-2xs text-ink-3">
            <span>{b.servers_total} servers</span>
            <span>{percent(b.availability_24h)} · 24h</span>
          </div>
        </button>
      ))}
    </div>
  );
}

function OverviewSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true">
      <div className="panel space-y-4 p-5">
        <Skeleton className="h-3 w-40" />
        <Skeleton className="h-6 w-96" />
        <div className="grid grid-cols-5 gap-6 pt-4">
          {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-12" />)}
        </div>
      </div>
      <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
        <Skeleton className="h-80" />
        <Skeleton className="h-80" />
      </div>
    </div>
  );
}
