# Plan: GridTrust

Spec: docs/ref/MASTER-PLAN.md (locked D1-D14 + kickoff decisions in docs/DECISIONS.md). Contracts: docs/CONTRACTS.md. Split: docs/PLAN-SPLIT.md. Tasks: .kit/tasks.json, docs/BACKLOG.md.

## Goal
A GIS reconciliation and trust sidecar for PPC (Challenge 2): cross-reference the PPC GIS sample with work orders, ATR/PIF, smart meters, imagery and field reports; show trust with provenance per asset and per transformer zone; propose corrections a human approves; learn source reliability from those decisions. Rubric: (1) a mechanism that identifies field changes, (2) visible confidence for unverified sections.

## Non-goals (say no fast)
Rebuilding a GIS; automatic writes to the official GIS; training CV models; tracing Google imagery; energy/price prediction, trading, CAPEX forecasting; native mobile apps; accounts beyond three demo roles (viewer, reviewer, field); Bucharest-scale performance.

## 60-second demo (inside a 4-5 min pitch)
1. Dashboard for one locality (real sample; fixture town fallback): zones by trust (green/amber/red/grey hatched), open changes, source reliability.
2. Click the red zone, then the red cable: evidence list with provenance (old GIS edit, work order WO-2291 "cablu LES mutat ... sensului giratoriu", ATR route, meters 14 vs GIS 11).
3. Ghost diff (GIS solid, proposed dashed). Approve: reliability bar for work orders rises, change feed shows "N assets changed", zone trust moves (DA-3: no promise of a band flip from one click).
4. Batch-reject several false Mapillary "poles": Mapillary reliability drops visibly; change feed shows the re-scored assets/zones.
5. /field on a phone: tap a house, path to its PT + navigate; low-trust zone shows "check PT-A then PT-B"; a photo report becomes an observation and trust updates on the laptop.
6. `make eval` numbers: precision/recall per kind on injected changes, trust AUC (only printed numbers, labelled synthetic evidence).

## Acceptance checks (commands; they exist after T-00)
- `make test` and `make lint` pass.
- `make demo-data && make demo` from a clean clone, then `curl -sf http://127.0.0.1:${PORT:-3001}/api/health` returns `"status":"ok"`.
- `make e2e`: Playwright runs the demo steps 1-5 against the running app (tests/e2e, p5).
- `make eval` prints the report and writes data/lake/eval/report.json.
- `git ls-files data/raw data/lake` prints nothing.
- `python3 tools/ledger.py verify R-xxx ...` per requirement; `python3 tools/ledger.py trace` zero unmapped.

## Architecture (MASTER-PLAN section 6)
```
bronze: PPC sample (data/raw, gitignored) | fixtures (committed) | docs | meters | field | Mapillary/OSM
  ingest/ (p1) -> NetworkModel (contracts/network.py)      sources/ adapters + LLM parser (p4) -> Observation
        network/ graph, zones, trace (p1)                 lake/ PostgreSQL+PostGIS bronze/silver/gold, registry (p2)
                     \__________ engine/ (p2): match -> discrepancy -> trust -> reliability (Beta) __________/
                                   FastAPI /api on $PORT (p1 network routes, p2 engine routes)
              React app (p3): map, panels, review, dashboard  |  /field PWA (p4)
                                   change-set export (human-approved only)
scenarios/ + generators/ + evaluation/ (p4): truth with hidden reliabilities -> evidence -> make eval
```
Geometry stored in PostGIS (`geometry(...,4326)`); metric maths in EPSG:3844 with Shapely/pyproj or PostGIS `ST_Transform`. Demo mode: `make demo` starts the `db` container (docker compose), builds the frontend, FastAPI serves it and /api. Branches: all work on `dev`; `main` only receives verified states promoted by p1 at wave ends (docs/TEAM-UPDATE.md).

## Top risks (MASTER-PLAN section 14 + kickoff)
| risk | retired by |
|---|---|
| Sample format/CRS/fields unknown, maybe no PTs/LV/clients | T-01 profiling + go/no-go decision at Sat 23:00 (real / overlay / fixture) |
| No topology in the sample | T-11 snapping + validation report; fixture fallback |
| Three graph loaders disagree | NetworkModel protocol in T-00; T-21/T-22/T-40 depend on it |
| Engine and UI disagree on shapes | CONTRACTS.md + mocks in wave 0; V-1 e2e against mocks |
| Demo clicks barely move numbers | trust-model pinned delta test; script shows reliability bar + assets changed |
| Circular evaluation | hidden true reliabilities in scenarios.yaml (engine never reads) |
| Docker/Postgres not running or image not pulled (offline) | `make db` waits for healthy; image pre-pulled in demo prep; eval uses database `gridtrust_eval`; fallback video |
| Trust numbers contradict the demo story (approve lowers trust, knife-edge band) | MASTER-PLAN section 8.1 amendments + pinned tests in T-22/T-23 |
| Gemini quota / model churn | gemini-3.8-flash pinned, cache + replay; parser is SHOULD |
| Network down on stage | blank basemap fallback; offline rehearsal in V-4 |
| Agy quota on H3/H4 | clear specs + mocks; Claude Code agents can take a folder via reassign |
| Demo breaks on stage | T-17 one-command demo data, V-2..V-4 clean-clone smoke, fallback video (I-4) |
| Real data leaks into git | .gitignore, geo-qa check, gridtrust-rules |
