#!/usr/bin/env bash
# R-009 smoke: `make demo-data` then `make demo`; the served state has real engine output
# (zone trust from the engine, not the constant 70 fake; open discrepancies > 0).
set -u
P=${SMOKE_PORT:-3097}
cd "$(dirname "$0")/../../.."
make demo-data >/dev/null 2>&1 || { echo "R-009 demo-data FAILED"; exit 1; }
setsid env PORT=$P make demo >/dev/null 2>&1 &
PG=$!
trap 'kill -- -$PG 2>/dev/null' EXIT
for _ in $(seq 1 120); do curl -sf "http://127.0.0.1:$P/api/health" >/dev/null && break; sleep 1; done
B="http://127.0.0.1:$P/api"
curl -sf "$B/zones" | python3 -c "
import json,sys; t=[f['properties']['trust'] for f in json.load(sys.stdin)['features']]
assert t and all(x is not None for x in t) and any(x != 70.0 for x in t), t" || { echo "R-009 zones still fake"; exit 1; }
curl -sf "$B/discrepancies" | python3 -c "import json,sys; assert json.load(sys.stdin)['total'] > 0" || exit 1
echo "R-009 smoke ok on $P"
