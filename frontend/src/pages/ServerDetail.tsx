import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { FlaskConical, Siren } from "lucide-react";
import { useAlerts, useServer, useServerMetrics } from "@/lib/queries";
import { CATEGORY_LABEL, dateTime, duration, humanize, percent, relativeTime } from "@/lib/format";
import { IncidentStatusBadge, ServerStatusLabel, SeverityBadge, SimulatedTag, StatusDot } from "@/components/ui/badges";
import { Segmented } from "@/components/ui/form";
import { EmptyState, ErrorState, KeyValue, Mono, Notice, PageHeader, Section, Skeleton, Stat } from "@/components/ui/layout";
import { LatencyChart, ResourceChart } from "@/components/charts";
import { ButtonLink } from "@/components/ui/button";

export default function ServerDetailPage() {
  const id = Number(useParams().serverId);
  const [window, setWindow] = useState<"1h" | "24h" | "7d">("1h");
  const { data: s, error, refetch } = useServer(id);
  const { data: series, isLoading: seriesLoading } = useServerMetrics(id, window);
  const { data: alerts } = useAlerts({ server_id: id, page_size: 8 });

  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (!s) return <Skeleton className="h-96" />;

  const l = s.latest;
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={<Link to="/infrastructure" className="hover:text-ink">Infrastructure</Link>}
        title={<span className="font-mono">{s.hostname}</span>}
        description={`${s.role} · ${s.os}`}
        meta={
          <>
            <ServerStatusLabel status={s.status} />
            <Link to={`/branches/${s.branch_id}`} className="hover:text-ink">
              <Mono>{s.branch_code}</Mono> · {s.branch_name}
            </Link>
            <Mono>{s.ip_address}</Mono>
            {s.agent_type === "simulated" && <SimulatedTag />}
          </>
        }
        actions={
          <ButtonLink to={`/simulation?server=${s.id}`} variant="outline" size="sm">
            <FlaskConical className="h-3.5 w-3.5" /> Inject fault
          </ButtonLink>
        }
      />

      {s.open_incident && (
        <Notice tone="crit" icon={<Siren className="h-4 w-4 text-crit" />}>
          <Link to={`/incidents/${s.open_incident.reference}`} className="font-medium hover:underline">
            {s.open_incident.reference} · {s.open_incident.title}
          </Link>{" "}
          <span className="text-ink-2">— detected {relativeTime(s.open_incident.detected_at)}, </span>
          <IncidentStatusBadge status={s.open_incident.status} />
        </Notice>
      )}
      {s.active_fault && (
        <Notice tone="warn" icon={<FlaskConical className="h-4 w-4 text-warn" />}>
          Simulated <strong>{CATEGORY_LABEL[s.active_fault.scenario] ?? humanize(s.active_fault.scenario)}</strong> ({s.active_fault.severity},{" "}
          {s.active_fault.recovery_behavior}) injected {relativeTime(s.active_fault.started_at)}. This is a test condition, not a real failure.
        </Notice>
      )}

      <section className="panel grid grid-cols-2 divide-line sm:grid-cols-3 lg:grid-cols-6 lg:divide-x">
        <Stat className="p-4" label="CPU" value={l?.cpu_percent != null ? `${l.cpu_percent.toFixed(1)}%` : "—"} tone={(l?.cpu_percent ?? 0) >= 90 ? "crit" : undefined} />
        <Stat className="p-4" label="Memory" value={l?.memory_percent != null ? `${l.memory_percent.toFixed(1)}%` : "—"} tone={(l?.memory_percent ?? 0) >= 92 ? "crit" : undefined} />
        <Stat className="p-4" label="Disk" value={l?.disk_percent != null ? `${l.disk_percent.toFixed(1)}%` : "—"} tone={(l?.disk_percent ?? 0) >= 90 ? "crit" : undefined} />
        <Stat className="p-4" label="Latency" value={l?.latency_ms != null ? `${l.latency_ms.toFixed(0)} ms` : "—"} sub={l?.packet_loss_percent != null ? `${l.packet_loss_percent.toFixed(1)}% loss` : undefined} />
        <Stat className="p-4" label="Uptime" value={duration(s.uptime_seconds)} sub={`booted ${dateTime(s.booted_at)}`} />
        <Stat className="p-4" label="Availability · 24h" value={percent(s.availability_24h)} />
      </section>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_340px]">
        <Section
          title="Resource utilisation"
          description={series ? `${series.source} · ${series.resolution === "raw" ? "raw samples" : "hourly averages (disk: hourly max)"}` : undefined}
          actions={
            <Segmented size="sm" ariaLabel="Time window" value={window} onChange={setWindow}
              options={[{ value: "1h", label: "1h" }, { value: "24h", label: "24h" }, { value: "7d", label: "7d" }]} />
          }
        >
          {seriesLoading && !series ? (
            <Skeleton className="h-[200px]" />
          ) : series && series.points.length ? (
            <>
              <ResourceChart points={series.points} hourly={series.resolution === "hourly"} />
              <div className="label mb-1 mt-4">Network latency</div>
              <LatencyChart points={series.points} hourly={series.resolution === "hourly"} />
            </>
          ) : (
            <EmptyState title="No samples in this window" description="The monitoring worker may not be running." />
          )}
        </Section>

        <div className="space-y-6">
          <Section title="Health signals">
            <KeyValue
              items={[
                ["Heartbeat", <Signal ok={l?.heartbeat} label={relativeTime(s.last_heartbeat_at)} />],
                ["Health check", <Signal ok={l?.health_check_ok} label={relativeTime(s.last_health_check_at)} />],
                ["Primary service", <Signal ok={l?.service_up} label={l?.service_up ? "up" : "down"} />],
                ["Agent", s.agent_type === "simulated" ? "Simulated agent" : s.agent_type],
              ]}
            />
          </Section>
          <Section title="Services" flush>
            <ul className="divide-y divide-line">
              {s.services.map((svc) => (
                <li key={svc.name} className="flex items-center gap-2 px-4 py-2 text-sm">
                  <StatusDot status={svc.status === "up" ? "healthy" : svc.status === "down" ? "unavailable" : "unknown"} pulse={false} />
                  <Mono>{svc.name}</Mono>
                  {svc.critical && <span className="text-2xs text-ink-3">primary</span>}
                  <span className="ml-auto font-mono text-xs text-ink-3">:{svc.port}</span>
                </li>
              ))}
            </ul>
          </Section>
          <Section title="Recent alerts" flush actions={<Link className="text-xs text-ink-3 hover:text-ink" to={`/alerts?server=${s.id}`}>All</Link>}>
            {!alerts?.items.length ? (
              <EmptyState title="No alerts for this server" />
            ) : (
              <ul className="divide-y divide-line">
                {alerts.items.map((a) => (
                  <li key={a.id} className="px-4 py-2 text-sm">
                    <div className="flex items-center gap-2">
                      <SeverityBadge severity={a.severity} compact />
                      <span className="truncate">{a.rule_name}</span>
                      <span className={a.status === "firing" ? "ml-auto text-2xs text-crit" : "ml-auto text-2xs text-ink-3"}>{a.status}</span>
                    </div>
                    <div className="mt-0.5 text-2xs text-ink-3">{relativeTime(a.started_at)}</div>
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </div>
      </div>
    </div>
  );
}

function Signal({ ok, label }: { ok: boolean | undefined; label: string }) {
  return (
    <span className="inline-flex items-center gap-2">
      <StatusDot status={ok === undefined ? "unknown" : ok ? "healthy" : "unavailable"} pulse={false} />
      <span className={ok === false ? "text-crit" : "text-ink-2"}>{ok === undefined ? "no data" : ok ? "OK" : "failing"}</span>
      <span className="text-xs text-ink-3">{label}</span>
    </span>
  );
}
