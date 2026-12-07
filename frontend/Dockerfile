# ──────────────────────────────────────────────
# Luck Platform — Frontend (Next.js) Dockerfile
# ──────────────────────────────────────────────

# ---- Build stage ----
FROM node:20-slim AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --legacy-peer-deps

COPY . .
RUN npm run build

# ---- Runtime stage ----
FROM node:20-slim AS runtime

WORKDIR /app

RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/* && \
    groupadd --gid 1001 appuser && \
    useradd --uid 1001 --gid 1001 --create-home appuser

ENV NODE_ENV=production
ENV PORT=3000
ENV HOSTNAME=0.0.0.0

# Standalone server (next.config.js output: 'standalone') — minimal trace,
# no node_modules needed at runtime.
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
# Copy public directory if it exists and has content
COPY --from=build /app/public ./public

RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 3000

CMD ["node", "server.js"]