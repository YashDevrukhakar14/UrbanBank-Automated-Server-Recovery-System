import { useNavigate } from "react-router-dom";
import { useBranches } from "@/lib/queries";
import { useUrlState } from "@/lib/useUrlState";
import { humanize, percent } from "@/lib/format";
import { ServerStatusLabel } from "@/components/ui/badges";
import { DebouncedSearchInput, Segmented, Select } from "@/components/ui/form";
import { EmptyState, ErrorState, Mono, PageHeader, SkeletonRows, StatusBar } from "@/components/ui/layout";
import { Table, Td, Th, THead, Tr } from "@/components/ui/table";

const DEFAULTS = { q: "", region: "", status: "" };

export default function BranchesPage() {
  const [f, set] = useUrlState(DEFAULTS);
  const navigate = useNavigate();
  const { data, isLoading, error, refetch } = useBranches({ q: f.q, region: f.region, status: f.status });

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Branches"
        title="Branch directory"
        description="Operational status of every branch, derived from the worst status among its servers."
      />
      <div className="flex flex-wrap items-center gap-2">
        <DebouncedSearchInput placeholder="Code, name or city" className="w-full sm:w-64" value={f.q}
          onDebouncedChange={(q) => set({ q })} aria-label="Search branches" />
        <Segmented ariaLabel="Status filter" value={f.status} onChange={(v) => set({ status: v })}
          options={[{ value: "", label: "All" }, { value: "unavailable", label: "Unavailable" },
            { value: "degraded", label: "Degraded" }, { value: "healthy", label: "Healthy" }]} />
        <Select value={f.region} onChange={(e) => set({ region: e.target.value })} className="w-40" aria-label="Region">
          <option value="">All regions</option>
          {["West", "North", "South", "Central", "East"].map((r) => <option key={r}>{r}</option>)}
        </Select>
      </div>
      <div className="panel overflow-hidden">
        {error ? <ErrorState error={error} onRetry={() => refetch()} /> : isLoading ? <SkeletonRows /> : !data?.length ? (
          <EmptyState title="No branches match" />
        ) : (
          <Table>
            <THead>
              <tr>
                <Th>Status</Th><Th>Code</Th><Th>Branch</Th><Th>Region</Th><Th>Tier</Th>
                <Th className="w-48">Servers</Th><Th className="text-right">Open incidents</Th>
                <Th className="text-right">Availability · 24h</Th>
              </tr>
            </THead>
            <tbody>
              {data.map((b) => (
                <Tr key={b.id} onClick={() => navigate(`/branches/${b.id}`)}>
                  <Td><ServerStatusLabel status={b.status} /></Td>
                  <Td><Mono className="font-medium">{b.code}</Mono></Td>
                  <Td>{b.name} <span className="text-ink-3">· {b.city}, {b.state}</span></Td>
                  <Td className="text-ink-2">{b.region}</Td>
                  <Td className="text-ink-2">{humanize(b.tier)}</Td>
                  <Td>
                    <div className="flex items-center gap-2">
                      <StatusBar healthy={b.servers_healthy} degraded={b.servers_degraded} unavailable={b.servers_unavailable} />
                      <span className="num w-10 text-right font-mono text-xs text-ink-2">{b.servers_healthy}/{b.servers_total}</span>
                    </div>
                  </Td>
                  <Td className={b.open_incidents ? "num text-right font-medium text-crit" : "num text-right text-ink-3"}>{b.open_incidents}</Td>
                  <Td className="num text-right font-mono text-xs">{percent(b.availability_24h)}</Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </div>
    </div>
  );
}
