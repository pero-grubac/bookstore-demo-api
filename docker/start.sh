#!/usr/bin/env bash
# Start the API, the Celery worker, or both in one container.
#
#   start.sh api      uvicorn only (local docker-compose.yml)
#   start.sh worker   Celery worker only (local docker-compose.yml)
#   start.sh all      both (the default; the live demo runs this on Render)
#
# With "all", SIGTERM/SIGINT are forwarded to both processes, and when either
# one exits the other is stopped too, so the container never keeps running
# half-alive. The container exits with the status of the process that ended
# first.
set -euo pipefail

role="${1:-all}"

if [[ "${MIGRATE_ON_START:-false}" == "true" ]]; then
  if [[ "${ENVIRONMENT:-development}" == "production" ]]; then
    echo "MIGRATE_ON_START is not allowed in production;" \
      "run the migrations workflow instead" >&2
    exit 1
  fi
  alembic upgrade head
fi

api=(
  uvicorn app.main:app
  --host 0.0.0.0
  --port "${PORT:-8000}"
  # Trust X-Forwarded-* from the platform's proxy so URLs use https.
  --proxy-headers
  --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-127.0.0.1}"
)
worker=(
  celery -A app.worker:celery_app worker
  --loglevel=info
  # One small task type: the solo pool keeps memory low (512 MB on Render).
  --pool=solo
  --without-heartbeat --without-gossip --without-mingle
)

case "$role" in
  api) exec "${api[@]}" ;;
  worker) exec "${worker[@]}" ;;
  all) ;;
  *)
    echo "usage: $0 [api|worker|all]" >&2
    exit 2
    ;;
esac

"${api[@]}" &
api_pid=$!
"${worker[@]}" &
worker_pid=$!

stop() {
  kill -TERM "$api_pid" "$worker_pid" 2>/dev/null || true
}
trap stop TERM INT

set +e
wait -n "$api_pid" "$worker_pid"
status=$?
stop
wait "$api_pid" "$worker_pid"
echo "start.sh: a process exited with status $status, container stops" >&2
exit "$status"
