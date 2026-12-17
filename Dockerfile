# syntax=docker/dockerfile:1.7
# Rising Dough v3 — multi-stage, non-root runtime image.
# See docs/adr/0032-v3-remote-deployment-scaleway-stardust-warsaw.md §2 (base: ADR-0102)
# and docs/adr/0034-v3-sqlite-replication-litestream.md.

# ---------------------------------------------------------------------------
# Stage 1 — builder: resolves and compiles the venv with `uv`.
# ---------------------------------------------------------------------------
# Debian 13 (trixie, current stable) base, Python stays 3.12; reaches prod only via the
# drill-gate release path (ADR-0102, historical).
FROM mirror.gcr.io/library/python:3.12-slim-trixie@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=1

# Build toolchain only lives in this stage. The final stage carries just
# the resolved venv, so none of these binaries ship.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir "uv==0.11.2"

WORKDIR /app

# Copy only the lockfile + project metadata first so `uv sync` is cache-friendly.
COPY pyproject.toml uv.lock ./

# Resolve a production venv at /app/.venv. --no-install-project keeps the
# source tree out of the venv so we can mount it fresh in the runtime stage
# without triggering a reinstall.
RUN uv sync \
    --frozen \
    --no-dev \
    --no-install-project \
    --compile-bytecode

# ---------------------------------------------------------------------------
# Stage 2 — runtime: minimal non-root image.
# ---------------------------------------------------------------------------
FROM mirror.gcr.io/library/python:3.12-slim-trixie@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b AS runtime

# `curl` for the container healthcheck (hits /health, see T-D01).
# `ca-certificates` so outbound HTTPS (frankfurter FX etc.) works.
# `apt-get upgrade` picks up Debian security fixes newer than the base image (ADR-0103).
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Dedicated non-root account. uid/gid 10001 is high enough to avoid
# collisions with host-provided accounts and matches ADR-0032 §2.
RUN groupadd --system --gid 10001 app \
    && useradd \
        --system \
        --uid 10001 \
        --gid 10001 \
        --home-dir /app \
        --shell /usr/sbin/nologin \
        app

WORKDIR /app

# Bring in the resolved venv from the builder stage. Owned by app so the
# runtime user can read it without extra chmod shuffling.
COPY --from=builder --chown=app:app /app/.venv /app/.venv

# Application source + migrations. Tests, docs, local scratch, and `.claude/`
# are kept out of the image via .dockerignore.
COPY --chown=app:app src /app/src
COPY --chown=app:app migrations /app/migrations

# Licence and third-party notices ship with the image (ADR-0186, T-LC05).
COPY --chown=app:app LICENSE NOTICE /app/

# T-D19a / ADR-0071: entrypoint applies pending migrations, then execs CMD.
COPY --chown=root:root --chmod=0755 deploy/docker-entrypoint.sh /app/docker-entrypoint.sh

ENV PATH=/app/.venv/bin:$PATH \
    PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# /data holds the SQLite file and Litestream metadata on the host (see
# ADR-0034). Pre-create it so a cold boot before Litestream populates the
# volume still gives FastAPI a usable directory. Mode 0700 matches the
# host-mounted volume contract in ADR-0032 §2.
RUN mkdir -p /data \
    && chown app:app /data \
    && chmod 0700 /data

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

# Migrations run before every start (fresh volume, deploy, rollback, DR);
# see ADR-0071. The entrypoint `exec`s CMD so uvicorn stays PID 1.
ENTRYPOINT ["/app/docker-entrypoint.sh"]

# ADR-0133: uvicorn trusts X-Forwarded-For only from one pinned proxy address,
# read from FORWARDED_ALLOW_IPS (never `*`). The compose files override this
# default with the address of their proxy hop.
ENV FORWARDED_ALLOW_IPS=127.0.0.1

# T-FB17b: the version arg sits last so a per-tag value invalidates only this
# layer, not the cached build above it.
ARG APP_VERSION=dev
ENV BUDGET_APP_VERSION=${APP_VERSION}

CMD ["uvicorn", "budget_planner.web.app:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--proxy-headers"]
