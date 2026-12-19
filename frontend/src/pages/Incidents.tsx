import { useNavigate } from "react-router-dom";
import { useBranches, useIncidents } from "@/lib/queries";
import { useUrlState } from "@/lib/useUrlState";
import { CATEGORY_LABEL, duration, relativeTime } from "@/lib/format";
import { IncidentStatusBadge, SeverityBadge, SeverityRail, Tag } from "@/components/ui/badges";
import { DebouncedSearchInput, Segmented, Select } from "@/components/ui/form";
import { EmptyState, ErrorState, Mono, PageHeader, SkeletonRows } from "@/components/ui/layout";
import { Pagination, Table, Td, Th, THead, Tr } from "@/components/ui/table";
import type { IncidentStatus } from "@/lib/types";

const DEFAULTS = { q: "", scope: "open", severity: "", category: "", branch: "", assignee: "", sort: "-detected_at", page: "1" };
const STATUSES: IncidentStatus[] = ["detected", "acknowledged", "investigating", "recovery_in_progress", "resolved", "closed"];

export default function IncidentsPage() {
  const [f, set] = useUrlState(DEFAULTS);
  const navigate = useNavigate();
  const { data: branches } = useBranches();
  const isStatus = STATUSES.includes(f.scope as IncidentStatus);
  const { data, isLoading, error, refetch } = useIncidents({
    q: f.q,
    open_only: f.scope === "open",
    status: isStatus ? [f.scope] : undefined,
    severity: f.severity ? [f.severity] : undefined,
    category: f.category,
    branch_id: f.branch,
    assignee: f.assignee,
    sort: f.sort,
    page: f.page,
    page_size: 25,
  });

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Incidents"
        title="Investigation workspace"
        description="Incidents are opened automatically when alerts at or above the configured severity fire. Related alerts on the same server are grouped."
      />
      <div className="flex flex-wrap items-center gap-2">
        <DebouncedSearchInput placeholder="INC-00012, hostname, title" className="w-full sm:w-64" value={f.q}
          onDebouncedChange={(q) => set({ q })} aria-label="Search incidents" />
        <Segmented ariaLabel="Scope" value={isStatus ? "status" : f.scope}
          onChange={(v) => set({ scope: v === "status" ? "detected" : v })}
          options={[{ value: "open", label: "Open" }, { value: "all", label: "All" }, { value: "status", label: "By status" }]} />
        {isStatus && (
          <Select value={f.scope} onChange={(e) => set({ scope: e.target.value })} className="w-48" aria-label="Status">
            {STATUSES.map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
          </Select>
        )}
        <Select value={f.severity} onChange={(e) => set({ severity: e.target.value })} className="w-36" aria-label="Severity">
          <option value="">Any severity</option>
          {["critical", "high", "medium", "low"].map((s) => <option key={s} value={s}>{s}</option>)}
        </Select>
        <Select value={f.category} onChange={(e) => set({ category: e.target.value })} className="w-48" aria-label="Category">
          <option value="">Any category</option>
          {Object.entries(CATEGORY_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </Select>
        <Select value={f.branch} onChange={(e) => set({ branch: e.target.value })} className="w-40" aria-label="Branch">
          <option value="">Any branch</option>
          {branches?.map((b) => <option key={b.id} value={b.id}>{b.code}</option>)}
        </Select>
        <Select value={f.assignee} onChange={(e) => set({ assignee: e.target.value })} className="w-36" aria-label="Assignee">
          <option value="">Anyone</option>
          <option value="me">Assigned to me</option>
          <option value="unassigned">Unassigned</option>
        </Select>
        <Select value={f.sort} onChange={(e) => set({ sort: e.target.value })} className="ml-auto w-44" aria-label="Sort">
          <option value="-detected_at">Newest first</option>
          <option value="detected_at">Oldest first</option>
          <option value="-severity">Severity</option>
          <option value="-updated_at">Recently updated</option>
        </Select>
      </div>

      <div className="panel overflow-hidden">
        {error ? <ErrorState error={error} onRetry={() => refetch()} /> : isLoading ? <SkeletonRows rows={10} /> : !data?.items.length ? (
          <EmptyState
            title={f.scope === "open" ? "No open incidents" : "No incidents match these filters"}
            description={f.scope === "open" ? "Use the Failure Lab to simulate a failure and watch detection work." : undefined}
          />
        ) : (
          <>
            <Table>
              <THead>
                <tr>
                  <Th className="w-1 pr-0" />
                  <Th>Reference</Th><Th>Severity</Th><Th>Incident</Th><Th>Branch</Th><Th>Status</Th>
                  <Th className="text-right">Detected</Th><Th className="text-right">Duration</Th>
                </tr>
              </THead>
              <tbody>
                {data.items.map((i) => (
                  <Tr key={i.id} onClick={() => navigate(`/incidents/${i.reference}`)}>
                    <Td className="h-12 py-2 pr-0"><SeverityRail severity={i.severity} /></Td>
                    <Td><Mono className="font-medium">{i.reference}</Mono></Td>
                    <Td><SeverityBadge severity={i.severity} /></Td>
                    <Td className="max-w-[420px]">
                      <div className="truncate font-medium">{i.title}</div>
                      <div className="flex items-center gap-2 text-xs text-ink-3">
                        {CATEGORY_LABEL[i.category]}
                        {i.escalated && <span className="font-medium text-crit">· escalated</span>}
                        {i.origin === "seed" && <Tag className="text-[10px] leading-4">seed data</Tag>}
                      </div>
                    </Td>
                    <Td><Mono className="text-ink-2">{i.branch_code}</Mono></Td>
                    <Td><IncidentStatusBadge status={i.status} /></Td>
                    <Td className="text-right text-xs text-ink-3">{relativeTime(i.detected_at)}</Td>
                    <Td className="num text-right font-mono text-xs">{duration(i.age_seconds)}</Td>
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
