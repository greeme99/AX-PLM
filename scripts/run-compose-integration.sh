#!/usr/bin/env bash
# 1차 릴리스 게이트 01: 격리된 Compose 스택(PostgreSQL·Keycloak·MinIO·ClamAV·NATS·OpenSearch·API·Web) 통합 검증기.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE_FILE="$ROOT/deploy/compose.yml"
RESULTS_DIR="$ROOT/test-results"
PROJECT_NAME="axplm-smoke-$$-$(date +%s)"
KEEP_RUNNING="${KEEP_RUNNING:-0}"

mkdir -p "$RESULTS_DIR"

free_port() {
  python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()'
}

export AXPLM_KEYCLOAK_HOST_PORT="$(free_port)"
export AXPLM_API_HOST_PORT="$(free_port)"
export AXPLM_WEB_HOST_PORT="$(free_port)"
export VITE_KEYCLOAK_URL="http://localhost:${AXPLM_KEYCLOAK_HOST_PORT}"

COMPOSE=(docker compose -f "$COMPOSE_FILE" -p "$PROJECT_NAME")
STARTED=0

cleanup() {
  local rc=$?
  if [ "$STARTED" = "1" ] && [ "$rc" != "0" ]; then
    "${COMPOSE[@]}" logs --no-color > "$RESULTS_DIR/compose-integration-logs.txt" 2>&1 || true
    echo "컨테이너 로그 저장: $RESULTS_DIR/compose-integration-logs.txt" >&2
  fi
  if [ "$STARTED" = "1" ] && [ "$KEEP_RUNNING" != "1" ]; then
    "${COMPOSE[@]}" down --volumes --remove-orphans || true
  fi
  exit "$rc"
}
trap cleanup EXIT

"${COMPOSE[@]}" config --quiet
STARTED=1
"${COMPOSE[@]}" up --build -d

RESULT_PATH="$RESULTS_DIR/compose-integration-result.txt"
"${COMPOSE[@]}" exec -T api python /app/scripts/compose_smoke.py 2>&1 | tee "$RESULT_PATH"
echo "통합시험 통과. 결과: $RESULT_PATH"
