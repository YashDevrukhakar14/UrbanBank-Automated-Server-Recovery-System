"""Worker process: monitoring cycle + recovery queue.

Run with ``python -m app.worker``. On PostgreSQL the worker takes an advisory
lock so that only one instance is active; additional instances wait as hot
standbys. Shuts down gracefully on SIGTERM/SIGINT (in-flight recoveries finish).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import signal
import time

from prometheus_client import start_http_server
from sqlalchemy import text

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import dispose_engine, get_engine, get_session_factory
from app.modules.monitoring.engine import MonitoringEngine
from app.modules.recovery.engine import RecoveryEngine
from app.observability import metrics as prom

logger = logging.getLogger("urbanbank.worker")
LEADER_LOCK_ID = 7_340_001
MAX_CONCURRENT_RECOVERIES = 4


async def acquire_leadership(stop: asyncio.Event):
    """Hold a dedicated connection with the advisory lock for the process lifetime."""
    engine = get_engine()
    if engine.dialect.name != "postgresql":
        logger.info("Non-PostgreSQL database: running without leader election (single worker only)")
        return None
    conn = await engine.connect()
    while not stop.is_set():
        got = (await conn.execute(text("SELECT pg_try_advisory_lock(:id)"), {"id": LEADER_LOCK_ID})).scalar()
        await conn.commit()
        if got:
            logger.info("Leader lock acquired")
            prom.worker_leader.set(1)
            return conn
        logger.info("Another worker is leader; standing by")
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=5)
    await conn.close()
    return None


async def monitoring_loop(monitor: MonitoringEngine, interval: float, stop: asyncio.Event) -> None:
    while not stop.is_set():
        # Align to interval boundaries so ticks (and thus simulated values) are stable.
        delay = interval - (time.time() % interval)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=delay)
        if stop.is_set():
            break
        try:
            report = await monitor.run_cycle()
            if report.incidents_opened or report.alerts_opened or report.alerts_resolved:
                logger.info("Cycle: %s alerts opened, %s resolved, incidents opened %s",
                            report.alerts_opened, report.alerts_resolved, report.incidents_opened,
                            extra={"cycle_ms": report.duration_ms})
        except Exception:
            logger.exception("Monitoring cycle failed")


async def recovery_loop(recovery: RecoveryEngine, poll: float, stop: asyncio.Event) -> None:
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_RECOVERIES)
    running: set[asyncio.Task] = set()

    async def _run(execution_id: int) -> None:
        async with semaphore:
            try:
                await recovery.execute(execution_id)
            except Exception:
                logger.exception("Recovery execution %s crashed", execution_id)

    while not stop.is_set():
        try:
            while not semaphore.locked() and (execution_id := await recovery.claim_next()) is not None:
                task = asyncio.create_task(_run(execution_id))
                running.add(task)
                task.add_done_callback(running.discard)
        except Exception:
            logger.exception("Recovery poll failed")
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=poll)
    if running:
        logger.info("Waiting for %s in-flight recoveries", len(running))
        await asyncio.gather(*running, return_exceptions=True)


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        with contextlib.suppress(NotImplementedError, AttributeError):  # Windows
            loop.add_signal_handler(sig, stop.set)

    start_http_server(settings.worker_metrics_port)
    logger.info("Worker metrics on :%s", settings.worker_metrics_port)

    leader_conn = await acquire_leadership(stop)
    if stop.is_set():
        return
    factory = get_session_factory()
    monitor = MonitoringEngine(factory, settings)
    recovery = RecoveryEngine(factory, settings, monitor)
    await monitor.prime_history()
    orphans = await recovery.recover_orphans()
    if orphans:
        logger.warning("Marked %s orphaned recovery executions as failed", orphans)

    logger.info("Worker running (interval %ss, time scale %s)", settings.monitor_interval_seconds,
                settings.sim_time_scale)
    try:
        await asyncio.gather(
            monitoring_loop(monitor, settings.monitor_interval_seconds, stop),
            recovery_loop(recovery, settings.recovery_poll_seconds, stop),
        )
    finally:
        if leader_conn is not None:
            await leader_conn.close()
        await dispose_engine()
        logger.info("Worker stopped")


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
