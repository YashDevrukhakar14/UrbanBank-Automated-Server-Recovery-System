import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage } from "./api";
import type {
  AlertItem,
  AlertRule,
  AuditEvent,
  BranchDetail,
  BranchSummary,
  Execution,
  ExecutionBrief,
  Fault,
  IncidentDetail,
  IncidentListItem,
  MetricSeries,
  Overview,
  Page,
  Reliability,
  Runbook,
  Scenario,
  SearchResults,
  ServerDetail,
  ServerSummary,
  SettingsResponse,
  TimelineEvent,
  User,
  UserBrief,
} from "./types";

/** Operational pages poll; history pages refresh on focus only. */
export const LIVE = 5_000;

type Params = Record<string, string | number | boolean | undefined | null | (string | number)[]>;

export const useOverview = () =>
  useQuery({ queryKey: ["overview"], queryFn: () => api.get<Overview>("/dashboard/overview"), refetchInterval: LIVE });

export const useBranches = (params: Params = {}) =>
  useQuery({
    queryKey: ["branches", params],
    queryFn: () => api.get<BranchSummary[]>("/branches", params),
    refetchInterval: LIVE,
    placeholderData: keepPreviousData,
  });

export const useBranch = (id: number) =>
  useQuery({ queryKey: ["branch", id], queryFn: () => api.get<BranchDetail>(`/branches/${id}`), refetchInterval: LIVE });

export const useServers = (params: Params) =>
  useQuery({
    queryKey: ["servers", params],
    queryFn: () => api.get<Page<ServerSummary>>("/servers", params),
    refetchInterval: LIVE,
    placeholderData: keepPreviousData,
  });

export const useServer = (id: number) =>
  useQuery({
    queryKey: ["server", id],
    queryFn: () => api.get<ServerDetail>(`/servers/${id}`),
    refetchInterval: LIVE,
    enabled: id > 0,
  });

export const useServerMetrics = (id: number | undefined, window: string) =>
  useQuery({
    queryKey: ["server-metrics", id, window],
    queryFn: () => api.get<MetricSeries>(`/servers/${id}/metrics`, { window }),
    enabled: Boolean(id),
    refetchInterval: window === "1h" ? LIVE : 60_000,
    placeholderData: keepPreviousData,
  });

export const useIncidents = (params: Params) =>
  useQuery({
    queryKey: ["incidents", params],
    queryFn: () => api.get<Page<IncidentListItem>>("/incidents", params),
    refetchInterval: LIVE,
    placeholderData: keepPreviousData,
  });

export const useIncident = (ref: string, enabled = true) =>
  useQuery({
    queryKey: ["incident", ref],
    queryFn: () => api.get<IncidentDetail>(`/incidents/${ref}`),
    enabled: enabled && Boolean(ref),
    refetchInterval: (q) => (q.state.data?.status === "recovery_in_progress" ? 1_500 : LIVE),
  });

export const useTimeline = (ref: string, fast: boolean) =>
  useQuery({
    queryKey: ["timeline", ref],
    queryFn: () => api.get<TimelineEvent[]>(`/incidents/${ref}/timeline`),
    refetchInterval: fast ? 1_500 : LIVE,
  });

export const useAlerts = (params: Params) =>
  useQuery({
    queryKey: ["alerts", params],
    queryFn: () => api.get<Page<AlertItem>>("/alerts", params),
    refetchInterval: LIVE,
    placeholderData: keepPreviousData,
  });

export const useAlertRules = () =>
  useQuery({ queryKey: ["alert-rules"], queryFn: () => api.get<AlertRule[]>("/alert-rules") });

export const useRunbooks = () => useQuery({ queryKey: ["runbooks"], queryFn: () => api.get<Runbook[]>("/runbooks") });

export const useExecutions = (params: Params) =>
  useQuery({
    queryKey: ["executions", params],
    queryFn: () => api.get<Page<Execution>>("/recovery/executions", params),
    refetchInterval: 3_000,
    placeholderData: keepPreviousData,
  });

export const useScenarios = () =>
  useQuery({ queryKey: ["scenarios"], queryFn: () => api.get<Scenario[]>("/simulation/scenarios"), staleTime: Infinity });

export const useFaults = (params: Params) =>
  useQuery({
    queryKey: ["faults", params],
    queryFn: () => api.get<Page<Fault>>("/simulation/faults", params),
    refetchInterval: 2_000,
  });

export const useFault = (id: number | null) =>
  useQuery({
    queryKey: ["fault", id],
    queryFn: () => api.get<Fault>(`/simulation/faults/${id}`),
    enabled: id !== null,
    refetchInterval: 1_500,
  });

export const useReliability = (window: string) =>
  useQuery({
    queryKey: ["reliability", window],
    queryFn: () => api.get<Reliability>("/analytics/reliability", { window }),
    refetchInterval: 30_000,
    placeholderData: keepPreviousData,
  });

export const useAudit = (params: Params) =>
  useQuery({
    queryKey: ["audit", params],
    queryFn: () => api.get<Page<AuditEvent>>("/audit", params),
    refetchInterval: 10_000,
    placeholderData: keepPreviousData,
  });

export const useSettings = () => useQuery({ queryKey: ["settings"], queryFn: () => api.get<SettingsResponse>("/settings") });

export const useUsers = (enabled: boolean) =>
  useQuery({ queryKey: ["users"], queryFn: () => api.get<User[]>("/users"), enabled });

export const useDirectory = () =>
  useQuery({ queryKey: ["directory"], queryFn: () => api.get<UserBrief[]>("/users/directory"), staleTime: 60_000 });

export const useSearch = (q: string) =>
  useQuery({
    queryKey: ["search", q],
    queryFn: () => api.get<SearchResults>("/search", { q }),
    enabled: q.trim().length > 0,
    staleTime: 5_000,
  });

export const usePlatform = () =>
  useQuery({
    queryKey: ["platform"],
    queryFn: () => api.get<Record<string, unknown>>("/health/platform"),
    refetchInterval: 10_000,
  });

/** Mutation helper: toasts on success/failure and invalidates the given query roots. */
export function useAction<TVars, TResult = unknown>(
  fn: (vars: TVars) => Promise<TResult>,
  opts: { success?: string | ((r: TResult) => string); invalidate?: string[] } = {},
) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (result) => {
      if (opts.success) toast.success(typeof opts.success === "function" ? opts.success(result) : opts.success);
      for (const key of opts.invalidate ?? []) qc.invalidateQueries({ queryKey: [key] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
}

export type { ExecutionBrief };
