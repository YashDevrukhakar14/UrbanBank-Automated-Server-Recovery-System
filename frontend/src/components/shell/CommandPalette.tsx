import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Command } from "cmdk";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import { ArrowRight, Building2, Server, Siren } from "lucide-react";
import { useSearch } from "@/lib/queries";
import { StatusDot, SeverityBadge } from "@/components/ui/badges";

const PAGES = [
  ["Overview", "/"],
  ["Infrastructure", "/infrastructure"],
  ["Branches", "/branches"],
  ["Incidents — open", "/incidents?open_only=true"],
  ["Alerts — firing", "/alerts"],
  ["Recovery operations", "/recovery"],
  ["Failure Lab — simulate a failure", "/simulation"],
  ["Reliability analytics", "/analytics"],
  ["System activity", "/activity"],
  ["Settings", "/settings"],
] as const;

function useDebounced(value: string, ms = 160) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const [query, setQuery] = useState("");
  const debounced = useDebounced(query);
  const { data, isFetching } = useSearch(debounced);
  const navigate = useNavigate();

  useEffect(() => {
    if (!open) setQuery("");
  }, [open]);

  const go = (path: string) => {
    onOpenChange(false);
    navigate(path);
  };

  const item = "flex cursor-pointer items-center gap-3 rounded px-3 py-2 text-sm aria-selected:bg-surface-2";

  return (
    <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="fixed inset-0 z-50 bg-black/30" />
        <DialogPrimitive.Content className="fixed left-1/2 top-[14vh] z-50 w-[calc(100vw-32px)] max-w-xl -translate-x-1/2 overflow-hidden rounded-lg border border-line bg-surface shadow-pop">
          <DialogPrimitive.Title className="sr-only">Search</DialogPrimitive.Title>
          <Command shouldFilter={false} label="Global search">
            <Command.Input
              value={query}
              onValueChange={setQuery}
              placeholder="Search hostnames, IPs, branches, INC-00012…"
              className="h-12 w-full border-b border-line bg-transparent px-4 text-sm outline-none placeholder:text-ink-3"
            />
            <Command.List className="scrollbar-thin max-h-[380px] overflow-y-auto p-2">
              <Command.Empty className="px-3 py-6 text-center text-sm text-ink-3">
                {isFetching ? "Searching…" : "No matches"}
              </Command.Empty>
              {!debounced && (
                <Command.Group heading="Go to" className="[&_[cmdk-group-heading]]:label [&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:py-1.5">
                  {PAGES.map(([label, path]) => (
                    <Command.Item key={path} value={path} onSelect={() => go(path)} className={item}>
                      <ArrowRight className="h-3.5 w-3.5 text-ink-3" /> {label}
                    </Command.Item>
                  ))}
                </Command.Group>
              )}
              {data && data.incidents.length > 0 && (
                <Command.Group heading="Incidents" className="[&_[cmdk-group-heading]]:label [&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:py-1.5">
                  {data.incidents.map((i) => (
                    <Command.Item key={`i${i.id}`} value={`i${i.id}`} onSelect={() => go(`/incidents/${i.reference}`)} className={item}>
                      <Siren className="h-3.5 w-3.5 text-ink-3" />
                      <span className="font-mono text-xs text-ink-2">{i.reference}</span>
                      <span className="truncate">{i.title}</span>
                      <span className="ml-auto"><SeverityBadge severity={i.severity} compact /></span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}
              {data && data.servers.length > 0 && (
                <Command.Group heading="Servers" className="[&_[cmdk-group-heading]]:label [&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:py-1.5">
                  {data.servers.map((s) => (
                    <Command.Item key={`s${s.id}`} value={`s${s.id}`} onSelect={() => go(`/infrastructure/${s.id}`)} className={item}>
                      <Server className="h-3.5 w-3.5 text-ink-3" />
                      <span className="font-mono">{s.hostname}</span>
                      <span className="font-mono text-xs text-ink-3">{s.ip_address}</span>
                      <span className="ml-auto"><StatusDot status={s.status} /></span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}
              {data && data.branches.length > 0 && (
                <Command.Group heading="Branches" className="[&_[cmdk-group-heading]]:label [&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:py-1.5">
                  {data.branches.map((b) => (
                    <Command.Item key={`b${b.id}`} value={`b${b.id}`} onSelect={() => go(`/branches/${b.id}`)} className={item}>
                      <Building2 className="h-3.5 w-3.5 text-ink-3" />
                      <span className="font-mono text-xs text-ink-2">{b.code}</span>
                      <span>{b.name}</span>
                      <span className="ml-auto text-xs text-ink-3">{b.city}</span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}
            </Command.List>
          </Command>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}
