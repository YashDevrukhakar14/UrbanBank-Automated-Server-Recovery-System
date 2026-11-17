import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const rtf = new Intl.RelativeTimeFormat("en", { numeric: "auto", style: "short" });

export function relativeTime(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return "—";
  const diff = (new Date(iso).getTime() - now) / 1000;
  const abs = Math.abs(diff);
  if (abs < 5) return "just now";
  if (abs < 60) return rtf.format(Math.round(diff), "second");
  if (abs < 3600) return rtf.format(Math.round(diff / 60), "minute");
  if (abs < 86400) return rtf.format(Math.round(diff / 3600), "hour");
  return rtf.format(Math.round(diff / 86400), "day");
}

export function duration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds)) return "—";
  const s = Math.max(0, Math.round(seconds));
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m}m ${s % 60}s`;
  const h = Math.floor(m / 60);
  if (h < 48) return `${h}h ${m % 60}m`;
  return `${Math.floor(h / 24)}d ${h % 24}h`;
}

/** Availability ratio (0..1) as a percentage with enough precision to be meaningful. */
export function percent(ratio: number | null | undefined, digits?: number): string {
  if (ratio === null || ratio === undefined) return "—";
  const value = ratio * 100;
  const d = digits ?? (value >= 99.9 && value < 100 ? 3 : value === 100 ? 0 : 2);
  return `${value.toFixed(d)}%`;
}

export function pct(value: number | null | undefined, digits = 0): string {
  return value === null || value === undefined ? "—" : `${value.toFixed(digits)}%`;
}

export function dateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function timeOnly(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function humanize(value: string): string {
  const text = value.replace(/[_.-]+/g, " ").trim();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export const STATUS_LABEL: Record<string, string> = {
  detected: "Detected",
  acknowledged: "Acknowledged",
  investigating: "Investigating",
  recovery_in_progress: "Recovery in progress",
  resolved: "Resolved",
  closed: "Closed",
};

export const CATEGORY_LABEL: Record<string, string> = {
  server_crash: "Server crash",
  network_connectivity: "Network connectivity",
  service_unavailable: "Service unavailable",
  health_check_timeout: "Health-check timeout",
  disk_space: "Disk space",
  memory_exhaustion: "Memory exhaustion",
  cpu_saturation: "CPU saturation",
};
