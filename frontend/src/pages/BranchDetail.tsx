import { Link, useNavigate, useParams } from "react-router-dom";
import { useBranch } from "@/lib/queries";
import { duration, humanize, percent, relativeTime } from "@/lib/format";
import { IncidentStatusBadge, ServerStatusLabel, SeverityBadge } from "@/components/ui/badges";
import { EmptyState, ErrorState, Meter, Mono, PageHeader, Section, Skeleton, Stat, StatusBar } from "@/components/ui/layout";
import { Table, Td, Th, THead, Tr } from "@/components/ui/table";

export default function BranchDetailPage() {
  const id = Number(useParams().branchId);
  const navigate = useNavigate();
  const { data: b, error, refetch } = useBranch(id);
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (!b) return <Skeleton className="h-96" />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={<Link to="/branches" className="hover:text-ink">Branches</Link>}
        title={<><span className="font-mono text-ink-2">{b.code}</span> · {b.name}</>}
        description={`${b.city}, ${b.state} · ${b.region} region · ${humanize(b.tier)}`}
        meta={<ServerStatusLabel status={b.status} />}
      />
      <section className="panel grid grid-cols-2 divide-line sm:grid-cols-4 sm:divide-x">
        <div className="p-4">
          <Stat label="Servers healthy" value={`${b.servers_healthy}/${b.servers_total}`} />
          <StatusBar className="mt-2" healthy={b.servers_healthy} degraded={b.servers_degraded} unavailable={b.servers_unavailable} />
        </div>
        <Stat className="p-4" label="Open incidents" value={b.open_incidents} tone={b.open_incidents ? "crit" : undefined} />
        <Stat className="p-4" label="Availability · 24h" value={percent(b.availability_24h)} />
        <Stat className="p-4" label="Availability · 7d" value={percent(b.availability_7d)} />
      </section>

      <Section title="Servers" flush>
        <Table>
          <THead>
            <tr><Th>Status</Th><Th>Hostname</Th><Th>Role</Th><Th>IP</Th><Th>CPU</Th><Th>Memory</Th><Th>Disk</Th><Th className="text-right">Uptime</Th></tr>
          </THead>
          <tbody>
            {b.servers.map((s) => (
              <Tr key={s.id} onClick={() => navigate(`/infrastructure/${s.id}`)}>
                <Td><ServerStatusLabel status={s.status} /></Td>
                <Td><Mono className="font-medium">{s.hostname}</Mono></Td>
                <Td className="text-ink-2">{s.role}</Td>
                <Td><Mono className="text-ink-3">{s.ip_address}</Mono></Td>
                <Td><Meter value={s.latest?.cpu_percent} warn={90} crit={97} /></Td>
                <Td><Meter value={s.latest?.memory_percent} warn={92} crit={98} /></Td>
                <Td><Meter value={s.latest?.disk_percent} warn={90} crit={97} /></Td>
                <Td className="num text-right font-mono text-xs text-ink-2">{duration(s.uptime_seconds)}</Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      </Section>

      <Section title="Incident history" description="Most recent 20 incidents at this branch" flush>
        {b.incidents.length === 0 ? (
          <EmptyState title="No incidents recorded for this branch" />
        ) : (
          <Table>
            <THead><tr><Th>Reference</Th><Th>Severity</Th><Th>Title</Th><Th>Status</Th><Th className="text-right">Detected</Th></tr></THead>
            <tbody>
              {b.incidents.map((i) => (
                <Tr key={i.id} onClick={() => navigate(`/incidents/${i.reference}`)}>
                  <Td><Mono>{i.reference}</Mono></Td>
                  <Td><SeverityBadge severity={i.severity} /></Td>
                  <Td className="max-w-md truncate">{i.title}</Td>
                  <Td><IncidentStatusBadge status={i.status} /></Td>
                  <Td className="text-right text-xs text-ink-3">{relativeTime(i.detected_at)}</Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Section>
    </div>
  );
}
