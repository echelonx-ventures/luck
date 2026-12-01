# ──────────────────────────────────────────────
# Luck Platform — Backend (FastAPI) Dockerfile
# ──────────────────────────────────────────────

# ---- Build stage ----
FROM python:3.13-slim AS build

WORKDIR /app

# System dependencies for psycopg2 / bcrypt compilation
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ---- Runtime stage ----
FROM python:3.13-slim AS runtime

WORKDIR /app

# Runtime system libs (keep bcrypt / psycopg2 working)
RUN apt-get update && \
    apt-get install -y --no-install-recommends libpq5 && \
    rm -rf /var/lib/apt/lists/* && \
    groupadd --gid 1000 appuser && \
    useradd --uid 1000 --gid 1000 --create-home appuser

COPY --from=build /usr/local/lib/python3.13/site-packages /usr/local/lib/python3.13/site-packages
COPY --from=build /usr/local/bin /usr/local/bin

COPY alembic.ini .
COPY alembic/ alembic/
COPY api/ api/
COPY core/ core/
COPY apps/ apps/
COPY __init__.py .

RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

# Default: run the API server.
# Override with: docker run … sh -c "alembic upgrade head"
CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]
