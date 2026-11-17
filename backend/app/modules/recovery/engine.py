"""Recovery execution: RESPOND -> RECOVER -> VERIFY.

The worker claims queued executions, runs each runbook step through the
adapter with a timeout, then verifies with a fresh probe evaluated against
every enabled alert rule. An execution only succeeds if verification passes;
otherwise it is retried up to the runbook's ``max_attempts`` and then escalated.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models import Alert, AlertRule, Incident, MetricSample, RecoveryExecution, Runbook, Server
from app.models.enums import AlertStatus, ExecutionStatus, ExecutionTrigger, IncidentStatus
from app.modules.audit import service as audit
from app.modules.incidents import service as incidents
from app.modules.monitoring.engine import MonitoringEngine, rollup_row, rule_spec, sample_row, upsert_hourly
from app.modules.monitoring.rules import evaluate_snapshot
from app.modules.recovery.adapters import ACTIONS, RecoveryAdapter, StepContext, adapter_for
from app.observability import metrics as prom

logger = logging.getLogger("urbanbank.recovery")


class RecoveryEngine:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession], settings: Settings,
                 monitor: MonitoringEngine) -> None:
        self.session_factory = session_factory
        self.settings = settings
        self.monitor = monitor
        self._adapters: dict[str, RecoveryAdapter] = {}

    def _timeout(self, runbook: Runbook) -> float:
        return max(0.05, runbook.step_timeout_seconds * self.settings.sim_time_scale)

    async def recover_orphans(self) -> int:
        """Executions left 'running' by a crashed worker are failed (and retried if allowed)."""
        async with self.session_factory() as session:
            rows = list((await session.execute(
                select(RecoveryExecution).where(RecoveryExecution.status == ExecutionStatus.running.value)
            )).scalars())
            for execution in rows:
                await self._finish_failure(session, execution, ExecutionStatus.failed,
                                           "Worker restarted while this execution was running", time.perf_counter())
            await session.commit()
            return len(rows)

    async def claim_next(self) -> int | None:
        async with self.session_factory() as session:
            now = datetime.now(UTC)
            stmt = (
                select(RecoveryExecution.id)
                .where(RecoveryExecution.status == ExecutionStatus.pending.value,
                       RecoveryExecution.queued_at <= now)
                .order_by(RecoveryExecution.queued_at, RecoveryExecution.id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            execution_id = (await session.execute(stmt)).scalar_one_or_none()
            if execution_id is None:
                return None
            claimed = await session.execute(
                update(RecoveryExecution)
                .where(RecoveryExecution.id == execution_id, RecoveryExecution.status == ExecutionStatus.pending.value)
                .values(status=ExecutionStatus.running.value, started_at=now)
            )
            await session.commit()
            return execution_id if claimed.rowcount == 1 else None

    async def run_pending(self) -> list[int]:
        """Process every currently due execution (used by tests and the worker loop)."""
        done = []
        while (execution_id := await self.claim_next()) is not None:
            await self.execute(execution_id)
            done.append(execution_id)
        return done

    async def execute(self, execution_id: int) -> str:
        started = time.perf_counter()
        async with self.session_factory() as session:
            execution = await session.get(RecoveryExecution, execution_id)
            runbook = await session.get(Runbook, execution.runbook_id)
            server = await session.get(Server, execution.server_id)
            incident = await session.get(Incident, execution.incident_id)

            adapter = adapter_for(server, self.settings, self._adapters)
            if adapter is None:
                return await self._finish_failure(session, execution, ExecutionStatus.failed,
                                                  "No recovery adapter available for this server", started)

            incidents.add_event(
                session, incident, "recovery_started",
                f"Runbook '{runbook.name}' started (attempt {execution.attempt}/{runbook.max_attempts}, "
                f"adapter: {adapter.name})",
                data={"execution_id": execution.id, "attempt": execution.attempt},
            )
            await session.commit()

            ctx = StepContext(self.settings.sim_time_scale, self._timeout(runbook), execution.id)
            results: list[dict] = []
            for index, step in enumerate(runbook.steps, start=1):
                action = step["action"]
                label = ACTIONS[action].label if action in ACTIONS else action
                step_started = datetime.now(UTC)
                try:
                    outcome = await asyncio.wait_for(adapter.execute(session, server, action, ctx), ctx.timeout_seconds
                                                     + ACTIONS[action].simulated_seconds * ctx.time_scale)
                except TimeoutError:
                    await session.rollback()
                    results.append({"index": index, "action": action, "label": label, "ok": False,
                                    "detail": f"Timed out after {ctx.timeout_seconds:g}s",
                                    "started_at": step_started.isoformat()})
                    execution = await session.get(RecoveryExecution, execution_id)
                    execution.step_results = results
                    return await self._finish_failure(session, execution, ExecutionStatus.timed_out,
                                                      f"Step {index} ({label}) timed out", started)
                except Exception as exc:  # adapter failure is an execution failure, not a crash
                    logger.exception("Recovery step failed")
                    await session.rollback()
                    execution = await session.get(RecoveryExecution, execution_id)
                    results.append({"index": index, "action": action, "label": label, "ok": False,
                                    "detail": f"Adapter error: {exc}", "started_at": step_started.isoformat()})
                    execution.step_results = results
                    return await self._finish_failure(session, execution, ExecutionStatus.failed,
                                                      f"Step {index} ({label}) raised an error", started)

                results.append({"index": index, "action": action, "label": label, "ok": outcome.ok,
                                "detail": outcome.detail, "started_at": step_started.isoformat(),
                                "finished_at": datetime.now(UTC).isoformat()})
                execution.step_results = list(results)
                incidents.add_event(session, incident, "recovery_step",
                                    f"Step {index}/{len(runbook.steps)} {label}: {outcome.detail}",
                                    data={"execution_id": execution.id, "ok": outcome.ok})
                await session.commit()
                if not outcome.ok:
                    return await self._finish_failure(session, execution, ExecutionStatus.failed,
                                                      f"Step {index} ({label}) reported failure", started)

            return await self._verify_and_finish(session, execution, runbook, server, incident, adapter, started)

    async def _verify_and_finish(self, session: AsyncSession, execution: RecoveryExecution, runbook: Runbook,
                                 server: Server, incident: Incident, adapter: RecoveryAdapter,
                                 started: float) -> str:
        async with self.monitor.state_lock:
            now = datetime.now(UTC)
            probe = await adapter.probe(session, server, now)
            rules = [rule_spec(r) for r in (await session.execute(
                select(AlertRule).where(AlertRule.enabled.is_(True)))).scalars()]
            breached = evaluate_snapshot(rules, probe)
            passed = probe.available and not breached

            # The verification probe is a real observation: persist it like any other sample.
            await session.execute(insert(MetricSample), [sample_row(server.id, now, probe)])
            await upsert_hourly(session, [rollup_row(server.id, now, probe)])
            self.monitor.record_probe(server.id, now, probe)
            if probe.heartbeat:
                server.last_heartbeat_at = now
            if probe.health_check_ok:
                server.last_health_check_at = now

            execution.verification = {
                "checked_at": now.isoformat(),
                "passed": passed,
                "rules_evaluated": len(rules),
                "breached_rules": [r.key for r in breached],
                "probe": probe.as_dict(),
            }
            if not passed:
                reason = ("verification failed: " + ", ".join(r.name for r in breached)) if breached \
                    else "verification failed: server not available"
                return await self._finish_failure(session, execution, ExecutionStatus.failed, reason, started,
                                                  locked=True)

            execution.status = ExecutionStatus.succeeded.value
            execution.finished_at = now
            firing = (await session.execute(
                select(Alert).where(Alert.server_id == server.id, Alert.status == AlertStatus.firing.value)
            )).scalars()
            for alert in firing:
                alert.status = AlertStatus.resolved.value
                alert.resolved_at = now
            server.status = "healthy"
            incidents.add_event(
                session, incident, "recovery_succeeded",
                f"Verified healthy: {len(rules)} rules passing, health check OK "
                f"(attempt {execution.attempt}).",
                data={"execution_id": execution.id, "verification": execution.verification}, at=now,
            )
            if incident.status == IncidentStatus.recovery_in_progress.value:
                incidents.transition(session, incident, IncidentStatus.resolved, actor=None,
                                     note="verified by automated recovery", now=now)
            incident.resolved_by_recovery = True
            incident.escalated = False
            incident.resolution_summary = (
                f"Resolved by runbook '{runbook.name}' on attempt {execution.attempt}. "
                f"Post-recovery verification passed all {len(rules)} enabled rules."
            )
            audit.record(session, action="recovery.succeeded", entity_type="incident", entity_id=incident.id,
                         summary=f"{incident.reference} recovered by '{runbook.name}' (verified)",
                         detail={"execution_id": execution.id})
            await session.commit()
        elapsed = time.perf_counter() - started
        prom.recovery_executions_total.labels(runbook=runbook.key, outcome="succeeded").inc()
        prom.recovery_duration_seconds.labels(outcome="succeeded").observe(elapsed)
        prom.incidents_resolved_total.labels(category=incident.category, via="recovery").inc()
        logger.info("Recovery %s succeeded for incident %s", execution.id, incident.id)
        return ExecutionStatus.succeeded.value

    async def _finish_failure(self, session: AsyncSession, execution: RecoveryExecution, status: ExecutionStatus,
                              reason: str, started: float, *, locked: bool = False) -> str:
        now = datetime.now(UTC)
        runbook = await session.get(Runbook, execution.runbook_id)
        incident = await session.get(Incident, execution.incident_id)
        execution.status = status.value
        execution.finished_at = now
        execution.error = reason
        incidents.add_event(session, incident, "recovery_failed",
                            f"Attempt {execution.attempt}/{runbook.max_attempts} {status.value.replace('_', ' ')}: "
                            f"{reason}", data={"execution_id": execution.id})

        if execution.attempt < runbook.max_attempts and incident.status == IncidentStatus.recovery_in_progress.value:
            backoff = timedelta(seconds=2.0 * execution.attempt * self.settings.sim_time_scale)
            retry = RecoveryExecution(
                incident_id=incident.id, runbook_id=runbook.id, server_id=execution.server_id,
                status=ExecutionStatus.pending.value, attempt=execution.attempt + 1,
                trigger=ExecutionTrigger.retry.value, triggered_by_id=execution.triggered_by_id,
                queued_at=now + backoff,
            )
            session.add(retry)
            await session.flush()
            incidents.add_event(session, incident, "recovery_retry_scheduled",
                                f"Retry {retry.attempt}/{runbook.max_attempts} scheduled",
                                data={"execution_id": retry.id})
        else:
            incident.escalated = True
            if incident.status == IncidentStatus.recovery_in_progress.value:
                incidents.transition(session, incident, IncidentStatus.investigating, actor=None,
                                     note="automated recovery exhausted", now=now)
            incidents.add_event(
                session, incident, "escalated",
                f"Automated recovery failed after {execution.attempt} attempt(s). Manual intervention required.",
                data={"execution_id": execution.id},
            )
            audit.record(session, action="recovery.escalated", entity_type="incident", entity_id=incident.id,
                         summary=f"{incident.reference} escalated: '{runbook.name}' failed {execution.attempt}x",
                         detail={"execution_id": execution.id, "reason": reason})
            prom.recovery_escalations_total.inc()
        await session.commit()
        prom.recovery_executions_total.labels(runbook=runbook.key, outcome=status.value).inc()
        prom.recovery_duration_seconds.labels(outcome=status.value).observe(time.perf_counter() - started)
        logger.info("Recovery %s finished: %s (%s)", execution.id, status.value, reason)
        return status.value
