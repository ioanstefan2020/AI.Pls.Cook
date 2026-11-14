#!/usr/bin/env bash
# R-007/R-008 smoke on the running server: `make demo` on a spare port, then network, zones, asset, search.
set -u
P=${SMOKE_PORT:-3093}
cd "$(dirname "$0")/../../.."
setsid env PORT=$P make demo >/dev/null 2>&1 &
PG=$!
trap 'kill -- -$PG 2>/dev/null' EXIT
for _ in $(seq 1 90); do curl -sf "http://127.0.0.1:$P/api/health" >/dev/null && break; sleep 1; done
B="http://127.0.0.1:$P/api"
curl -sf "$B/network" | python3 -c "import json,sys; d=json.load(sys.stdin); assert len(d['nodes']['features'])>0 and len(d['edges']['features'])>0" || exit 1
curl -sf "$B/zones" | python3 -c "import json,sys; d=json.load(sys.stdin); assert d['features'] and d['features'][0]['geometry']['type']=='Polygon'" || exit 1
curl -sf "$B/assets/E-0451" | python3 -c "import json,sys; d=json.load(sys.stdin); assert d['asset_type']=='edge' and d['techspec']" || exit 1
curl -sf "$B/search?q=N-PT-0012" | python3 -c "import json,sys; d=json.load(sys.stdin); assert d['results'][0]['id']=='N-PT-0012'" || exit 1
echo "R-007/R-008 smoke ok on $P"
