// API contracts mirrored from backend/app/modules/*/schemas.py.

export type Role = "admin" | "engineer" | "responder" | "observer";
export type ServerStatus = "healthy" | "degraded" | "unavailable";
export type Severity = "critical" | "high" | "medium" | "low" | "info";
export type IncidentStatus =
  | "detected"
  | "acknowledged"
  | "investigating"
  | "recovery_in_progress"
  | "resolved"
  | "closed";
export type ExecutionStatus = "pending" | "running" | "succeeded" | "failed" | "timed_out" | "cancelled";

export interface PageMeta {
  page: number;
  page_size: number;
  total: number;
  pages: number;
}
export interface Page<T> {
  items: T[];
  meta: PageMeta;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  role_label: string;
  permissions: string[];
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}
export interface UserBrief {
  id: number;
  email: string;
  full_name: string;
  role: Role;
}

export interface Sample {
  recorded_at: string;
  heartbeat: boolean;
  health_check_ok: boolean;
  service_up: boolean;
  available: boolean;
  cpu_percent: number | null;
  memory_percent: number | null;
  disk_percent: number | null;
  latency_ms: number | null;
  packet_loss_percent: number | null;
}

export interface ServerSummary {
  id: number;
  hostname: string;
  role: string;
  ip_address: string;
  os: string;
  agent_type: string;
  status: ServerStatus;
  branch_id: number;
  branch_code: string;
  branch_name: string;
  last_heartbeat_at: string | null;
  last_health_check_at: string | null;
  uptime_seconds: number | null;
  latest: Sample | null;
}

export interface IncidentBrief {
  id: number;
  reference: string;
  title: string;
  severity: Severity;
  status: IncidentStatus;
  category: string;
  detected_at: string;
  server_id: number;
  hostname: string;
}

export interface ServerDetail extends ServerSummary {
  services: { name: string; port: number; critical: boolean; status: "up" | "down" | "unknown" }[];
  booted_at: string;
  created_at: string;
  active_fault: { id: number; scenario: string; severity: string; recovery_behavior: string; started_at: string } | null;
  open_incident: IncidentBrief | null;
  availability_24h: number | null;
}

export interface BranchSummary {
  id: number;
  code: string;
  name: string;
  city: string;
  state: string;
  region: string;
  tier: string;
  status: ServerStatus;
  servers_total: number;
  servers_healthy: number;
  servers_degraded: number;
  servers_unavailable: number;
  open_incidents: number;
  availability_24h: number | null;
}

export interface BranchDetail extends BranchSummary {
  latitude: number | null;
  longitude: number | null;
  availability_7d: number | null;
  servers: ServerSummary[];
  incidents: IncidentBrief[];
}

export interface MetricPoint {
  t: string;
  cpu: number | null;
  memory: number | null;
  disk: number | null;
  latency: number | null;
  available: number | null;
}
export interface MetricSeries {
  server_id: number;
  window: string;
  resolution: "raw" | "hourly";
  source: string;
  points: MetricPoint[];
}

export interface IncidentListItem {
  id: number;
  reference: string;
  title: string;
  category: string;
  severity: Severity;
  status: IncidentStatus;
  server_id: number;
  hostname: string;
  branch_id: number;
  branch_code: string;
  branch_name: string;
  detected_at: string;
  resolved_at: string | null;
  assignee_id: number | null;
  escalated: boolean;
  origin: "runtime" | "seed";
  age_seconds: number;
}

export interface StepResult {
  index: number;
  action: string;
  label: string;
  ok: boolean;
  detail: string;
  started_at?: string;
  finished_at?: string;
}

export interface Verification {
  checked_at?: string;
  passed?: boolean;
  rules_evaluated?: number;
  breached_rules?: string[];
  probe?: Record<string, number | boolean | null>;
  seeded?: boolean;
}

export interface ExecutionBrief {
  id: number;
  runbook_id: number;
  runbook_name: string;
  status: ExecutionStatus;
  attempt: number;
  trigger: "manual" | "automatic" | "retry";
  queued_at: string;
  started_at: string | null;
  finished_at: string | null;
  step_results: StepResult[];
  verification: Verification;
  error: string | null;
}

export interface RunbookOption {
  id: number;
  key: string;
  name: string;
  description: string;
  steps: { action: string; label: string }[];
  max_attempts: number;
  min_role: Role;
  allowed: boolean;
}

export interface IncidentDetail {
  id: number;
  reference: string;
  title: string;
  description: string;
  category: string;
  severity: Severity;
  status: IncidentStatus;
  origin: "runtime" | "seed";
  server: { id: number; hostname: string; role: string; ip_address: string; status: ServerStatus; agent_type: string };
  branch: { id: number; code: string; name: string; city: string };
  onset_at: string;
  detected_at: string;
  acknowledged_at: string | null;
  resolved_at: string | null;
  closed_at: string | null;
  conditions_cleared_at: string | null;
  time_to_detect_seconds: number;
  time_to_resolve_seconds: number | null;
  assignee: UserBrief | null;
  escalated: boolean;
  resolved_by_recovery: boolean;
  resolution_summary: string | null;
  trigger_snapshot: { alerts?: { rule_id: number; severity: Severity; message: string; value: number | null }[] };
  fault: {
    id: number;
    scenario: string;
    severity: string;
    recovery_behavior: string;
    status: string;
    started_at: string;
    cleared_at: string | null;
  } | null;
  alerts: {
    id: number;
    rule_name: string;
    severity: Severity;
    status: "firing" | "resolved";
    message: string;
    current_value: number | null;
    started_at: string;
    resolved_at: string | null;
  }[];
  executions: ExecutionBrief[];
  runbooks: RunbookOption[];
  allowed_transitions: IncidentStatus[];
}

export interface TimelineEvent {
  id: number;
  kind: string;
  message: string;
  actor: UserBrief | null;
  data: Record<string, unknown>;
  created_at: string;
}

export interface AlertItem {
  id: number;
  rule_id: number;
  rule_key: string;
  rule_name: string;
  category: string;
  server_id: number;
  hostname: string;
  branch_id: number;
  branch_code: string;
  incident_id: number | null;
  incident_reference: string | null;
  severity: Severity;
  status: "firing" | "resolved";
  message: string;
  current_value: number | null;
  started_at: string;
  last_seen_at: string;
  resolved_at: string | null;
  occurrences: number;
  acknowledged_at: string | null;
}

export interface AlertRule {
  id: number;
  key: string;
  name: string;
  description: string;
  metric: string;
  operator: ">=" | "<=";
  threshold: number;
  consecutive_samples: number;
  severity: Severity;
  category: string;
  enabled: boolean;
  updated_at: string;
  firing: number;
}

export interface Runbook {
  id: number;
  key: string;
  name: string;
  description: string;
  categories: string[];
  steps: { action: string; label: string }[];
  max_attempts: number;
  step_timeout_seconds: number;
  min_role: Role;
  auto_execute: boolean;
  enabled: boolean;
  updated_at: string;
  executions_30d: number;
  success_rate_30d: number | null;
}

export interface Execution {
  id: number;
  incident_id: number;
  incident_reference: string;
  incident_title: string;
  runbook_id: number;
  runbook_name: string;
  server_id: number;
  hostname: string;
  status: ExecutionStatus;
  attempt: number;
  trigger: "manual" | "automatic" | "retry";
  queued_at: string;
  started_at: string | null;
  finished_at: string | null;
  duration_seconds: number | null;
  step_results: StepResult[];
  verification: Verification;
  error: string | null;
}

export interface Scenario {
  key: string;
  name: string;
  description: string;
  expected_category: string;
  severity_sensitive: boolean;
  signals: string[];
}

export interface Fault {
  id: number;
  server_id: number;
  hostname: string;
  branch_code: string;
  scenario: string;
  severity: string;
  recovery_behavior: "recoverable" | "unrecoverable" | "timeout";
  status: "active" | "cleared";
  note: string | null;
  started_at: string;
  cleared_at: string | null;
  cleared_by: string | null;
  incident_id: number | null;
  incident_reference: string | null;
}

export interface WorkerState {
  status: "running" | "stale" | "paused" | "unknown";
  last_cycle_at: string | null;
  age_seconds: number | null;
  cycle_ms?: number;
  servers?: number;
}

export interface Overview {
  generated_at: string;
  overall_status: "operational" | "degraded" | "outage";
  worker: WorkerState;
  servers: { total: number; healthy: number; degraded: number; unavailable: number };
  branches: { total: number; healthy: number; degraded: number; unavailable: number; items: BranchSummary[] };
  incidents: {
    open: number;
    open_by_severity: Partial<Record<Severity, number>>;
    items: {
      id: number;
      reference: string;
      title: string;
      severity: Severity;
      status: IncidentStatus;
      hostname: string;
      branch_code: string;
      detected_at: string;
      escalated: boolean;
    }[];
    trend_7d: { day: string; critical: number; high: number; other: number }[];
  };
  alerts_firing: number;
  availability_24h: number | null;
  utilization: {
    cpu: number | null;
    memory: number | null;
    disk: number | null;
    hottest: { server_id: number; hostname: string; cpu: number; memory: number; disk: number }[];
  };
  events: {
    id: number;
    incident_id: number;
    reference: string;
    severity: Severity;
    incident_title: string;
    kind: string;
    message: string;
    created_at: string;
  }[];
  recovery: {
    id: number;
    incident_id: number;
    runbook: string;
    hostname: string;
    status: ExecutionStatus;
    attempt: number;
    queued_at: string;
    finished_at: string | null;
  }[];
}

export interface Reliability {
  window: string;
  from: string;
  to: string;
  availability: {
    overall: number | null;
    available_samples: number;
    total_samples: number;
    daily: { day: string; availability: number | null }[];
    by_branch: { branch_id: number; code: string; name: string; availability: number | null; samples: number }[];
    worst_servers: { server_id: number; hostname: string; availability: number | null }[];
  };
  incidents: {
    detected: number;
    resolved: number;
    by_severity: Record<Severity, number>;
    by_category: Record<string, number>;
    trend: ({ day: string } & Record<Severity, number>)[];
    origin: Record<string, number>;
  };
  mttd_seconds: number | null;
  mttr_seconds: number | null;
  mttr_recovery_seconds: number | null;
  recovery: {
    attempts: number;
    succeeded: number;
    success_rate: number | null;
    first_attempt_success_rate: number | null;
  };
  definitions: Record<string, string>;
}

export interface AuditEvent {
  id: number;
  actor_id: number | null;
  actor_label: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  summary: string;
  detail: Record<string, unknown>;
  ip_address: string | null;
  request_id: string | null;
  created_at: string;
}

export interface RuntimeSetting {
  key: string;
  value: unknown;
  default: unknown;
  description: string;
  kind: "bool" | "enum" | "int" | "float";
  choices: string[];
  updated_at: string | null;
}

export interface SettingsResponse {
  runtime: RuntimeSetting[];
  environment: Record<string, string | number | boolean>;
}

export interface SearchResults {
  branches: { id: number; code: string; name: string; city: string }[];
  servers: { id: number; hostname: string; ip_address: string; status: ServerStatus }[];
  incidents: { id: number; reference: string; title: string; severity: Severity; status: IncidentStatus }[];
}
