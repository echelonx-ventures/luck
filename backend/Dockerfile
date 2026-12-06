# ──────────────────────────────────────────────
# Luck Platform — Backend (FastAPI) Dockerfile
# ──────────────────────────────────────────────

# ---- Build stage ----
FROM python:3.12-slim AS build

WORKDIR /app

# System dependencies for psycopg2, bcrypt, and pyswisseph (Swiss Ephemeris) compilation
# pyswisseph needs build-essential (gcc, libc6-dev, make) for C extension
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev build-essential && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ---- Runtime stage ----
FROM python:3.12-slim AS runtime

WORKDIR /app

# Runtime system libs + curl (compose healthchecks)
RUN apt-get update && \
    apt-get install -y --no-install-recommends libpq5 curl && \
    rm -rf /var/lib/apt/lists/* && \
    groupadd --gid 1000 appuser && \
    useradd --uid 1000 --gid 1000 --create-home appuser

COPY --from=build /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=build /usr/local/bin /usr/local/bin

COPY alembic.ini .
COPY alembic/ alembic/
COPY api/ api/
COPY core/ core/
COPY apps/ apps/
COPY __init__.py .
COPY docker-entrypoint.sh .

RUN chmod +x docker-entrypoint.sh && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

ENTRYPOINT ["./docker-entrypoint.sh"]
# Default: run migrations then start the API server.
# Skip migrations with: docker run … ./docker-entrypoint.sh uvicorn api.app:app …
CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]