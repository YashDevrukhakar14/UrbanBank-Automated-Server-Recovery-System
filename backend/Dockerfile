# ---- builder: resolve wheels into an isolated virtualenv -------------------
FROM python:3.11.9-slim-bookworm AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv \
 && /opt/venv/bin/pip install --upgrade pip==24.2 \
 && /opt/venv/bin/pip install -r requirements.txt

# ---- runtime: no compilers, non-root ----------------------------------------
FROM python:3.11.9-slim-bookworm AS runtime
LABEL org.opencontainers.image.title="urbanbank-backend" \
      org.opencontainers.image.description="UrbanBank API and monitoring worker"
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/venv/bin:$PATH \
    APP_ENV=production \
    API_WORKERS=1
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY --chown=app:app alembic.ini ./
COPY --chown=app:app alembic ./alembic
COPY --chown=app:app app ./app
USER 10001:10001
EXPOSE 8000 9100
# Liveness of the API process. The worker overrides this in compose/k8s.
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/live', timeout=2)"]
# One uvicorn worker per container: Prometheus counters are per-process, so
# scale horizontally (replicas) instead of in-process workers.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${API_WORKERS} --proxy-headers --forwarded-allow-ips='*' --timeout-graceful-shutdown 20 --no-server-header"]
