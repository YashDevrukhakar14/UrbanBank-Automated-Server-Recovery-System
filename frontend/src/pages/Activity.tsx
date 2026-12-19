import { Fragment, useState } from "react";
import { Link } from "react-router-dom";
import { Bot, ChevronRight, User } from "lucide-react";
import { useAudit } from "@/lib/queries";
import { useUrlState } from "@/lib/useUrlState";
import { cn, dateTime, relativeTime } from "@/lib/format";
import { DebouncedSearchInput, Segmented, Select } from "@/components/ui/form";
import { EmptyState, ErrorState, Mono, PageHeader, SkeletonRows } from "@/components/ui/layout";
import { Pagination, Table, Td, Th, THead, Tr } from "@/components/ui/table";

const DEFAULTS = { q: "", actor: "", entity: "", page: "1" };
const ENTITIES = ["incident", "server", "alert", "alert_rule", "runbook", "recovery_execution", "setting", "user", "system"];

function entityLink(type: string, id: string | null) {
  if (!id) return null;
  if (type === "incident") return `/incidents/${id}`;
  if (type === "server") return `/infrastructure/${id}`;
  return null;
}

export default function ActivityPage() {
  const [f, set] = useUrlState(DEFAULTS);
  const [open, setOpen] = useState<number | null>(null);
  const { data, isLoading, error, refetch } = useAudit({ q: f.q, actor: f.actor, entity_type: f.entity, page: f.page, page_size: 30 });

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="System activity"
        title="Operational audit trail"
        description="Append-only record of operator actions and automated decisions, with actor, source IP and request ID for correlation with logs."
      />
      <div className="flex flex-wrap items-center gap-2">
        <DebouncedSearchInput placeholder="Summary or actor" className="w-full sm:w-64" value={f.q} onDebouncedChange={(q) => set({ q })} aria-label="Search audit trail" />
        <Segmented ariaLabel="Actor" value={f.actor} onChange={(v) => set({ actor: v })}
          options={[{ value: "", label: "Everyone" }, { value: "users", label: "Operators" }, { value: "system", label: "Automation" }]} />
        <Select value={f.entity} onChange={(e) => set({ entity: e.target.value })} className="w-48" aria-label="Entity type">
          <option value="">All entities</option>
          {ENTITIES.map((e) => <option key={e} value={e}>{e.replace("_", " ")}</option>)}
        </Select>
      </div>
      <div className="panel overflow-hidden">
        {error ? <ErrorState error={error} onRetry={() => refetch()} /> : isLoading ? <SkeletonRows rows={12} /> : !data?.items.length ? (
          <EmptyState title="No matching activity" />
        ) : (
          <>
            <Table>
              <THead><tr><Th className="w-6" /><Th>When</Th><Th>Actor</Th><Th>Action</Th><Th>Summary</Th><Th>Entity</Th></tr></THead>
              <tbody>
                {data.items.map((e) => {
                  const href = entityLink(e.entity_type, e.entity_id);
                  return (
                    <Fragment key={e.id}>
                      <Tr onClick={() => setOpen(open === e.id ? null : e.id)}>
                        <Td><ChevronRight className={cn("h-3.5 w-3.5 text-ink-3 transition-transform", open === e.id && "rotate-90")} /></Td>
                        <Td className="whitespace-nowrap text-xs text-ink-2" title={dateTime(e.created_at)}>{relativeTime(e.created_at)}</Td>
                        <Td className="whitespace-nowrap">
                          <span className="inline-flex items-center gap-1.5 text-sm">
                            {e.actor_id ? <User className="h-3.5 w-3.5 text-ink-3" /> : <Bot className="h-3.5 w-3.5 text-accent" />}
                            {e.actor_label}
                          </span>
                        </Td>
                        <Td><Mono className="text-xs text-ink-2">{e.action}</Mono></Td>
                        <Td className="max-w-[480px] truncate">{e.summary}</Td>
                        <Td>
                          {href ? (
                            <Link to={href} onClick={(ev) => ev.stopPropagation()} className="font-mono text-xs hover:text-accent">{e.entity_type}:{e.entity_id}</Link>
                          ) : <Mono className="text-xs text-ink-3">{e.entity_type}{e.entity_id ? `:${e.entity_id}` : ""}</Mono>}
                        </Td>
                      </Tr>
                      {open === e.id && (
                        <tr className="border-b border-line bg-surface-2/40">
                          <td colSpan={6} className="px-10 py-3">
                            <dl className="grid grid-cols-[120px_1fr] gap-y-1 text-xs">
                              <dt className="text-ink-3">Timestamp</dt><dd className="font-mono">{e.created_at}</dd>
                              <dt className="text-ink-3">Request ID</dt><dd className="font-mono">{e.request_id ?? "— (worker)"}</dd>
                              <dt className="text-ink-3">Source IP</dt><dd className="font-mono">{e.ip_address ?? "—"}</dd>
                              <dt className="text-ink-3">Detail</dt>
                              <dd><pre className="whitespace-pre-wrap break-all font-mono text-2xs text-ink-2">{JSON.stringify(e.detail, null, 2)}</pre></dd>
                            </dl>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </Table>
            <Pagination meta={data.meta} onPage={(p) => set({ page: String(p) }, false)} />
          </>
        )}
      </div>
    </div>
  );
}
