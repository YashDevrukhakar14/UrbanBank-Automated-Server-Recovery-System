# UrbanBank SLO and Error-Budget Baseline

> These targets describe the demonstration platform and its simulated fleet.
> They do not represent a certified banking service or real branch availability.

## Service-level indicators

| SLI | Definition | Data source | Reporting window |
|---|---|---|---|
| API availability | Fraction of HTTP requests completed with a non-5xx response | API/ingress request metrics | 30 days |
| Readiness | Fraction of readiness samples reporting a reachable database | `/api/v1/health/ready` | 30 days |
| Incident detection | Percentage of injected critical faults producing an incident within the configured detection window | Failure Lab + incident timestamps | Per scenario |
| Recovery success | Percentage of recovery executions that pass the post-recovery verification probe | Recovery execution records | 30 days |
| Recovery latency | Time from incident detection to verified resolution | Incident timestamps | Per incident |

## Initial service objectives

| Objective | Target | Alert interpretation |
|---|---:|---|
| API availability | 99.5% | Availability below target consumes the 30-day error budget |
| Readiness | 99.0% | Investigate database or dependency readiness degradation |
| Incident detection | 95% within 5 minutes | Detection misses or delays require rule and worker review |
| Recovery success | 95% | Failed verification indicates a runbook or fault-state issue |
| Verified recovery MTTD/MTTR | Tracked without a fabricated production target | Report median and P95 from executed scenarios |

An availability SLO of 99.5% permits approximately 216 minutes of 5xx or
unavailable time over a 30-day reporting window.
