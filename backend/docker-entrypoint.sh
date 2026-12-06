#!/bin/sh
# Backend container entrypoint.
# Runs pending Alembic migrations before starting the app, unless
# LUCK_SKIP_MIGRATIONS=true (then the command runs directly).
set -e

if [ "${LUCK_SKIP_MIGRATIONS:-false}" != "true" ]; then
    echo "Running database migrations (alembic upgrade head)..."
    alembic upgrade head
fi

exec "$@"