import type { ReactNode } from "react";
import { AlertTriangle, Inbox, RefreshCw } from "lucide-react";
import { cn } from "@/lib/format";
import { errorMessage } from "@/lib/api";
import { Button } from "./button";

export function PageHeader({
  title,
  eyebrow,
  description,
  actions,
  meta,
}: {
  title: ReactNode;
  eyebrow?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  meta?: ReactNode;
}) {
  return (
    <header className="flex flex-col gap-3 border-b border-line pb-5 md:flex-row md:items-end md:justify-between">
      <div className="min-w-0 space-y-1.5">
        {eyebrow && <div className="label">{eyebrow}</div>}
        <h1 className="truncate text-xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="max-w-2xl text-sm text-ink-2">{description}</p>}
        {meta && <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1 text-xs text-ink-3">{meta}</div>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function Section({
  title,
  description,
  actions,
  children,
  className,
  bodyClassName,
  flush,
}: {
  title?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
  flush?: boolean;
}) {
  return (
    <section className={cn("panel overflow-hidden", className)}>
      {(title || actions) && (
        <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-2.5">
          <div className="min-w-0">
            {title && <h2 className="text-sm font-semibold">{title}</h2>}
            {description && <p className="text-xs text-ink-3">{description}</p>}
          </div>
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </div>
      )}
      <div className={cn(!flush && "p-4", bodyClassName)}>{children}</div>
    </section>
  );
}

/** Inline metric: label above, value below. Used in rows, not as identical cards. */
export function Stat({
  label,
  value,
  sub,
  tone,
  className,
}: {
  label: ReactNode;
  value: ReactNode;
  sub?: ReactNode;
  tone?: "ok" | "warn" | "crit";
  className?: string;
}) {
  return (
    <div className={cn("min-w-0", className)}>
      <div className="label truncate">{label}</div>
      <div
        className={cn(
          "num mt-1 text-[22px] font-semibold leading-7 tracking-tight",
          tone === "ok" && "text-ok",
          tone === "warn" && "text-warn",
          tone === "crit" && "text-crit",
        )}
      >
        {value}
      </div>
      {sub && <div className="mt-0.5 truncate text-xs text-ink-3">{sub}</div>}
    </div>
  );
}

export function KeyValue({ items, className }: { items: [ReactNode, ReactNode][]; className?: string }) {
  return (
    <dl className={cn("grid grid-cols-[minmax(110px,auto)_1fr] gap-x-4 gap-y-2 text-sm", className)}>
      {items.map(([k, v], i) => (
        <div key={i} className="contents">
          <dt className="text-ink-3">{k}</dt>
          <dd className="min-w-0 break-words text-ink">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded bg-surface-3/70", className)} aria-hidden />;
}

export function SkeletonRows({ rows = 6 }: { rows?: number }) {
  return (
    <div className="divide-y divide-line" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex items-center gap-4 px-4 py-3">
          <Skeleton className="h-3 w-3 rounded-full" />
          <Skeleton className="h-3 w-40" />
          <Skeleton className="h-3 w-24" />
          <Skeleton className="ml-auto h-3 w-16" />
        </div>
      ))}
    </div>
  );
}

export function EmptyState({ title, description, action, icon }: { title: string; description?: ReactNode; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-6 py-12 text-center">
      <div className="text-ink-3">{icon ?? <Inbox className="h-5 w-5" />}</div>
      <p className="text-sm font-medium">{title}</p>
      {description && <p className="max-w-sm text-sm text-ink-3">{description}</p>}
      {action && <div className="pt-2">{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center justify-center gap-2 px-6 py-12 text-center">
      <AlertTriangle className="h-5 w-5 text-crit" />
      <p className="text-sm font-medium">Could not load this data</p>
      <p className="max-w-sm text-sm text-ink-3">{errorMessage(error)}</p>
      {onRetry && (
        <Button size="sm" variant="outline" onClick={onRetry} className="mt-2">
          <RefreshCw className="h-3.5 w-3.5" /> Retry
        </Button>
      )}
    </div>
  );
}

export function Notice({ tone = "info", children, icon }: { tone?: "info" | "warn" | "crit" | "ok"; children: ReactNode; icon?: ReactNode }) {
  return (
    <div
      className={cn(
        "flex items-start gap-2.5 rounded-md border px-3 py-2.5 text-sm",
        tone === "info" && "border-accent/25 bg-accent-soft text-ink",
        tone === "warn" && "border-warn/30 bg-warn/10 text-ink",
        tone === "crit" && "border-crit/30 bg-crit/10 text-ink",
        tone === "ok" && "border-ok/30 bg-ok/10 text-ink",
      )}
    >
      {icon && <span className="mt-0.5 shrink-0">{icon}</span>}
      <div className="min-w-0">{children}</div>
    </div>
  );
}

/** Horizontal utilisation meter with threshold colouring. */
export function Meter({ value, warn = 85, crit = 95, className }: { value: number | null | undefined; warn?: number; crit?: number; className?: string }) {
  if (value === null || value === undefined) return <span className="text-xs text-ink-3">—</span>;
  const tone = value >= crit ? "bg-crit" : value >= warn ? "bg-warn" : "bg-ink-3/60";
  return (
    <div className={cn("flex items-center gap-2", className)}>
      <div className="h-1.5 w-14 overflow-hidden rounded-full bg-surface-3">
        <div className={cn("h-full rounded-full transition-[width] duration-500", tone)} style={{ width: `${Math.min(100, value)}%` }} />
      </div>
      <span className={cn("num w-9 text-right font-mono text-xs", value >= warn ? "text-ink" : "text-ink-2")}>{value.toFixed(0)}%</span>
    </div>
  );
}

/** Proportional status bar (healthy / degraded / unavailable). */
export function StatusBar({ healthy, degraded, unavailable, className }: { healthy: number; degraded: number; unavailable: number; className?: string }) {
  const total = healthy + degraded + unavailable || 1;
  return (
    <div className={cn("flex h-1.5 w-full overflow-hidden rounded-full bg-surface-3", className)} role="img"
      aria-label={`${healthy} healthy, ${degraded} degraded, ${unavailable} unavailable`}>
      <div className="bg-ok" style={{ width: `${(healthy / total) * 100}%` }} />
      <div className="bg-warn" style={{ width: `${(degraded / total) * 100}%` }} />
      <div className="bg-crit" style={{ width: `${(unavailable / total) * 100}%` }} />
    </div>
  );
}

export function Mono({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn("font-mono text-[12.5px]", className)}>{children}</span>;
}
