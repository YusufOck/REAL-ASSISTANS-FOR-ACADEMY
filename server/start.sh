#!/usr/bin/env bash
# Run one web process and one durable-queue worker in the same service instance.
set -euo pipefail
cd "$(dirname "$0")"

# Read-only gate: a deployment never silently applies an unreviewed migration.
python manage.py migrate --check --noinput
python manage.py check_recovery_schema
python manage.py check

gunicorn research_backend.wsgi:application \
  --bind "0.0.0.0:${PORT:-10000}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --worker-class gthread \
  --threads "${WEB_THREADS:-4}" \
  --timeout 60 &
api_pid=$!
python manage.py process_analysis_jobs &
worker_pid=$!

cleanup() {
  trap - EXIT TERM INT
  kill "$api_pid" "$worker_pid" 2>/dev/null || true
  wait "$api_pid" "$worker_pid" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

# If either child stops, shut down its peer and let the platform restart both.
if wait -n "$api_pid" "$worker_pid"; then
  exit 1
else
  exit $?
fi
