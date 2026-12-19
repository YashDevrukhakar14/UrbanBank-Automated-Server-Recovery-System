import { useNavigate } from "react-router-dom";
import { useBranches, useServers } from "@/lib/queries";
import { useUrlState } from "@/lib/useUrlState";
import { duration, relativeTime } from "@/lib/format";
import { ServerStatusLabel, SimulatedTag } from "@/components/ui/badges";
import { DebouncedSearchInput, Segmented, Select } from "@/components/ui/form";
import { EmptyState, ErrorState, Meter, Mono, PageHeader, SkeletonRows } from "@/components/ui/layout";
import { Pagination, Table, Td, Th, THead, Tr } from "@/components/ui/table";

const DEFAULTS = { q: "", status: "", role: "", branch: "", page: "1" };
const ROLES = ["core-banking", "database", "atm-gateway", "network-edge", "payments-switch", "identity"];

export default function InfrastructurePage() {
  const [f, set] = useUrlState(DEFAULTS);
  const navigate = useNavigate();
  const { data: branches } = useBranches();
  const { data, isLoading, error, refetch } = useServers({
    q: f.q,
    status: f.status,
    role: f.role,
    branch_id: f.branch,
    page: f.page,
    page_size: 25,
  });

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Infrastructure"
        title="Server inventory"
        description="Every monitored server, its health and latest utilisation. Values refresh every 5 seconds."
        meta={<><SimulatedTag /> <span>Metrics come from simulated branch agents, not real hosts.</span></>}
      />

      <div className="flex flex-wrap items-center gap-2">
        <DebouncedSearchInput
          placeholder="Hostname, IP or branch"
          className="w-full sm:w-64"
          value={f.q}
          onDebouncedChange={(q) => set({ q })}
          aria-label="Search servers"
        />
        <Segmented
          ariaLabel="Status filter"
          value={f.status}
          onChange={(v) => set({ status: v })}
          options={[
            { value: "", label: "All" },
            { value: "unavailable", label: "Unavailable" },
            { value: "degraded", label: "Degraded" },
            { value: "healthy", label: "Healthy" },
          ]}
        />
        <Select value={f.role} onChange={(e) => set({ role: e.target.value })} className="w-44" aria-label="Role">
          <option value="">All roles</option>
          {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
        </Select>
        <Select value={f.branch} onChange={(e) => set({ branch: e.target.value })} className="w-52" aria-label="Branch">
          <option value="">All branches</option>
          {branches?.map((b) => <option key={b.id} value={b.id}>{b.code} · {b.name}</option>)}
        </Select>
      </div>

      <div className="panel overflow-hidden">
        {error ? (
          <ErrorState error={error} onRetry={() => refetch()} />
        ) : isLoading ? (
          <SkeletonRows rows={10} />
        ) : !data?.items.length ? (
          <EmptyState title="No servers match these filters" />
        ) : (
          <>
            <Table>
              <THead>
                <tr>
                  <Th>Status</Th>
                  <Th>Hostname</Th>
                  <Th>Role</Th>
                  <Th>Branch</Th>
                  <Th>IP</Th>
                  <Th>CPU</Th>
                  <Th>Memory</Th>
                  <Th>Disk</Th>
                  <Th className="text-right">Latency</Th>
                  <Th className="text-right">Uptime</Th>
                  <Th className="text-right">Heartbeat</Th>
                </tr>
              </THead>
              <tbody>
                {data.items.map((s) => (
                  <Tr key={s.id} onClick={() => navigate(`/infrastructure/${s.id}`)}>
                    <Td><ServerStatusLabel status={s.status} /></Td>
                    <Td><Mono className="font-medium">{s.hostname}</Mono></Td>
                    <Td className="text-ink-2">{s.role}</Td>
                    <Td><Mono className="text-ink-2">{s.branch_code}</Mono></Td>
                    <Td><Mono className="text-ink-3">{s.ip_address}</Mono></Td>
                    <Td><Meter value={s.latest?.cpu_percent} warn={90} crit={97} /></Td>
                    <Td><Meter value={s.latest?.memory_percent} warn={92} crit={98} /></Td>
                    <Td><Meter value={s.latest?.disk_percent} warn={90} crit={97} /></Td>
                    <Td className="num text-right font-mono text-xs">
                      {s.latest?.latency_ms != null ? `${s.latest.latency_ms.toFixed(0)} ms` : "—"}
                    </Td>
                    <Td className="num text-right font-mono text-xs text-ink-2">{duration(s.uptime_seconds)}</Td>
                    <Td className="text-right text-xs text-ink-3">{relativeTime(s.last_heartbeat_at)}</Td>
                  </Tr>
                ))}
              </tbody>
            </Table>
            <Pagination meta={data.meta} onPage={(p) => set({ page: String(p) }, false)} />
          </>
        )}
      </div>
    </div>
  );
}
