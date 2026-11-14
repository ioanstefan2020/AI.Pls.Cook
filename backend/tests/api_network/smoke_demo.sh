#!/usr/bin/env bash
# R-001 smoke: `make demo` serves /api/health (status ok) and the built frontend on a spare port.
set -u
P=${SMOKE_PORT:-3091}
cd "$(dirname "$0")/../../.."
setsid env PORT=$P make demo >/dev/null 2>&1 &
PG=$!
trap 'kill -- -$PG 2>/dev/null' EXIT
for _ in $(seq 1 90); do
  if curl -sf "http://127.0.0.1:$P/api/health" | grep -q '"status":"ok"' \
     && curl -sf "http://127.0.0.1:$P/" | grep -q '<div id="root">'; then
    echo "R-001 smoke ok on $P"; exit 0
  fi
  sleep 1
done
echo "R-001 smoke FAILED on $P"; exit 1
