import { useMemo } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { MetricPoint } from "@/lib/types";

const axis = { stroke: "rgb(var(--ink-3))", fontSize: 11, tickLine: false, axisLine: false } as const;
const grid = { stroke: "rgb(var(--line))", strokeDasharray: "0", vertical: false } as const;

function ChartTooltip({
  active,
  payload,
  label,
  format,
}: {
  active?: boolean;
  payload?: { name: string; value: number | null; color: string }[];
  label?: string | number;
  format?: (v: number) => string;
}) {
  if (!active || !payload?.length) return null;
  const heading = typeof label === "number" ? new Date(label).toLocaleString("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" }) : label;
  return (
    <div className="rounded border border-line bg-surface px-2.5 py-1.5 text-xs shadow-pop">
      <div className="mb-1 font-mono text-ink-3">{heading}</div>
      {payload.map((p) => (
        <div key={p.name} className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-sm" style={{ background: p.color }} />
          <span className="text-ink-2">{p.name}</span>
          <span className="num ml-auto pl-4 font-mono">{p.value === null ? "—" : format ? format(p.value) : p.value}</span>
        </div>
      ))}
    </div>
  );
}

const fmtTime = (iso: string | number, hourly: boolean) => {
  const d = new Date(iso);
  return hourly
    ? d.toLocaleString("en-GB", { day: "2-digit", month: "short", hour: "2-digit" })
    : d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
};

export function ResourceChart({
  points,
  hourly,
  height = 200,
  marker,
}: {
  points: MetricPoint[];
  hourly: boolean;
  height?: number;
  marker?: string;
}) {
  // Numeric time axis so a marker can sit at an exact instant.
  const data = useMemo(() => points.map((p) => ({ ...p, ts: new Date(p.t).getTime() })), [points]);
  const markerTs = useMemo(() => marker ? new Date(marker).getTime() : undefined, [marker]);
  const inRange = markerTs !== undefined && data.length > 0 && markerTs >= data[0].ts && markerTs <= data[data.length - 1].ts;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
        <CartesianGrid {...grid} />
        <XAxis dataKey="ts" type="number" scale="time" domain={["dataMin", "dataMax"]} {...axis} minTickGap={40}
          tickFormatter={(v: number) => fmtTime(v, hourly)} />
        <YAxis {...axis} domain={[0, 100]} ticks={[0, 50, 100]} />
        <Tooltip content={<ChartTooltip format={(v) => `${v.toFixed(1)}%`} />} labelFormatter={(v: number) => fmtTime(v, hourly)} />
        <ReferenceLine y={90} stroke="rgb(var(--warn))" strokeDasharray="3 3" strokeOpacity={0.6} />
        {inRange && <ReferenceLine x={markerTs} stroke="rgb(var(--crit))" strokeWidth={1.5}
          label={{ value: "detected", position: "insideTopRight", fill: "rgb(var(--crit))", fontSize: 10 }} />}
        <Line type="monotone" dataKey="cpu" name="CPU" stroke="rgb(var(--accent))" strokeWidth={1.6} dot={false} isAnimationActive={false} connectNulls={false} />
        <Line type="monotone" dataKey="memory" name="Memory" stroke="rgb(var(--sev-high))" strokeWidth={1.6} dot={false} isAnimationActive={false} />
        <Line type="monotone" dataKey="disk" name="Disk" stroke="rgb(var(--ok))" strokeWidth={1.6} dot={false} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}

export function LatencyChart({ points, hourly, height = 140 }: { points: MetricPoint[]; hourly: boolean; height?: number }) {
  const data = useMemo(() => points.map((p) => ({ ...p, ts: new Date(p.t).getTime() })), [points]);
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -12 }}>
        <CartesianGrid {...grid} />
        <XAxis dataKey="ts" type="number" scale="time" domain={["dataMin", "dataMax"]} {...axis} minTickGap={40}
          tickFormatter={(v: number) => fmtTime(v, hourly)} />
        <YAxis {...axis} />
        <Tooltip content={<ChartTooltip format={(v) => `${v.toFixed(0)} ms`} />} labelFormatter={(v: number) => fmtTime(v, hourly)} />
        <Area type="monotone" dataKey="latency" name="Latency" stroke="rgb(var(--sev-low))" fill="rgb(var(--sev-low))" fillOpacity={0.12} strokeWidth={1.5} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function StackedBars({
  data,
  keys,
  height = 180,
}: {
  data: Record<string, string | number>[];
  keys: { key: string; label: string; color: string }[];
  height?: number;
}) {
  const rows = useMemo(
    () => data.map((d) => ({ ...d, label: new Date(String(d.day)).toLocaleDateString("en-GB", { day: "2-digit", month: "short" }) })),
    [data],
  );
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={rows} margin={{ top: 8, right: 4, bottom: 0, left: -24 }}>
        <CartesianGrid {...grid} />
        <XAxis dataKey="label" {...axis} />
        <YAxis {...axis} allowDecimals={false} />
        <Tooltip cursor={{ fill: "rgb(var(--surface-2))" }} content={<ChartTooltip />} />
        {keys.map((k, i) => (
          <Bar key={k.key} dataKey={k.key} name={k.label} stackId="a" fill={k.color} radius={i === keys.length - 1 ? [2, 2, 0, 0] : 0} maxBarSize={28} isAnimationActive={false} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

export function AvailabilityLine({ data, height = 180 }: { data: { day: string; availability: number | null }[]; height?: number }) {
  const rows = useMemo(
    () => data.map((d) => ({
      label: new Date(d.day).toLocaleDateString("en-GB", { day: "2-digit", month: "short" }),
      value: d.availability === null ? null : d.availability * 100,
    })),
    [data],
  );
  const values = rows.map((r) => r.value).filter((v): v is number => v !== null);
  const min = values.length ? Math.max(0, Math.floor(Math.min(...values) * 10) / 10 - 0.1) : 99;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: -6 }}>
        <CartesianGrid {...grid} />
        <XAxis dataKey="label" {...axis} />
        <YAxis {...axis} domain={[min, 100]} tickFormatter={(v: number) => `${v.toFixed(1)}`} />
        <Tooltip content={<ChartTooltip format={(v) => `${v.toFixed(3)}%`} />} />
        <Area type="monotone" dataKey="value" name="Availability" stroke="rgb(var(--ok))" fill="rgb(var(--ok))" fillOpacity={0.1} strokeWidth={1.6} connectNulls={false} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  );
}
