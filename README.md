# GridTrust

A GIS trust layer that runs beside the PPC (Rețele Electrice România) distribution GIS without replacing it. It cross-references the GIS with work orders, connection files (ATR/PIF), smart meters, street-level imagery and field-crew reports. Every asset and every transformer zone gets a trust score with its provenance. The system proposes corrections; a human approves or rejects each one (ANRE: the AI proposes, a human decides, with an audit trail). From those decisions it learns how reliable each source is.

PPC AI hackathon, Challenge 2: "A digital model of the grid that updates itself as the network evolves".

## Run it

Prerequisites: Python 3.12 via [uv](https://docs.astral.sh/uv/), Node 20+ with npm, Docker (PostgreSQL + PostGIS run in a container), GNU make.

```bash
cp .env.example .env        # keys are optional (live LLM / Mapillary only)
make setup                  # uv sync + npm install
make demo-data && make demo # Postgres in Docker, demo state, then UI + API on $PORT
```

Then open http://127.0.0.1:3001 (the port is `$PORT`; each team clone gets its own via `python3 tools/team.py port`).

Verified from a clean clone of `dev` on 2026-11-14 (setup + demo-data in about 7 s with warm caches, plus the first `docker pull postgis/postgis:16-3.4`).

Developer loop:

| command | what it does |
|---|---|
| `make dev` | API with reload on `$PORT` + Vite on `$PORT+1000`, `/api` proxied |
| `make test` | backend pytest + frontend vitest |
| `make lint` | ruff check + ruff format --check + `tsc --noEmit` |
| `make demo` | builds the frontend and serves it together with `/api` in one process on `$PORT` |
| `make db` | starts PostgreSQL + PostGIS in Docker on `127.0.0.1:$DB_PORT` and migrates |
| `make demo-data` | resets the demo database, builds network, scenario, synthetic evidence, runs the engine |
| `make eval` | precision/recall per discrepancy kind on injected changes (3 seeds), trust AUC, learned vs default reliability |
| `make e2e` | Playwright run of the demo path (p5). On H1's machine 2026-11-14: 9 passed, 5 failed (specs assert mock values; p5 updating) |

Health check: `curl -s http://127.0.0.1:3001/api/health` returns `{"status":"ok","db":...,"data_mode":...,"llm_mode":"replay"}`.

## Environment variables

Names only; values go in `.env`, which is gitignored. See `.env.example`.

| name | purpose |
|---|---|
| `PORT` | API port (Vite dev uses `PORT+1000`) |
| `DB_PORT`, `DATABASE_URL` | local PostgreSQL + PostGIS (`DB_PORT = 54000 + PORT - 3000`) |
| `DATA_MODE` | `fixture` (committed mini town) or `sample` (ingested PPC sample) |
| `LLM_MODE` | `replay` (demo default: reads `data/cache/llm/`, no network) or `live` |
| `GEMINI_API_KEY` | only for `LLM_MODE=live` document parsing |
| `MAPILLARY_TOKEN` | optional street-level detections |

## Demo (60 seconds)

Full script: [docs/DEMO.md](docs/DEMO.md).

1. Dashboard: zones by trust (green / amber / red / grey hatched for "no evidence"), open changes, source reliability.
2. Red zone → red cable: the evidence list with provenance (work order snippet, ATR route, old GIS edit).
3. Ghost diff (GIS solid, proposed dashed) → Approve: the zone's trust rises, work-order reliability goes up, the change feed lists the re-scored assets.
4. Batch-reject false Mapillary "poles": Mapillary reliability drops.
5. `/field` on a phone: tap a house, see the path to its transformer post and navigate; a photo report becomes an observation.
6. `make eval` numbers (synthetic evidence, labelled as such).

## How it works

```
PPC GIS sample (data/raw, never committed) | fixture town (data/fixtures/mini)
   -> ingest -> NetworkModel: nodes, edges, clients, TechSpec, topology graph, zones (transformer service areas)
evidence: work orders, ATR/PIF, meters, field reports, Mapillary, citizen reports -> Observation (one schema)
   -> matcher (id -> spatial within source sigma -> topology) -> discrepancies (missing, ghost, moved, attribute, connectivity, stale)
   -> trust per asset and zone (MASTER-PLAN section 8.1) -> review queue -> human Decision (hash-chained log)
   -> source reliability learned as Beta(alpha, beta) -> re-score -> GeoJSON change set for the existing GIS
```

Stack: FastAPI, GeoPandas, Shapely 2, pyproj, NetworkX, PostgreSQL + PostGIS (psycopg 3); React, TypeScript, Vite, MapLibre GL, TanStack Query, Tailwind. Positions are compared in EPSG:3844 (Stereo 70) and shown in EPSG:4326.

## What is real and what is synthetic

- Real: the PPC GIS sample (when present locally), the ingest, topology, matching, trust and learning code.
- Synthetic, and labelled "synthetic" in the UI: the evidence streams (work orders, ATR/PIF, meters, field reports, imagery detections). They are generated from injected changes with known ground truth, which is what makes `make eval` possible.
- No live LLM call on the demo path: parsed documents are replayed from `data/cache/llm/`.

## Repository

`backend/gridtrust/` (contracts, ingest, network, lake/db, engine, sources, scenarios, evaluation, api), `frontend/src/` (map, panels, review, dashboard, field), `config/` (sample mapping, sources, trust weights, scenarios), `docs/` (plan, contracts, decisions). Team process: `docs/PLAN-SPLIT.md`, `docs/TEAM-UPDATE.md`.
