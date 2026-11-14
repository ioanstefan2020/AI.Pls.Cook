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

## Round 2: real imagery (PPC PTAB 7812 area)

```bash
make demo-real   # cached bundle (data/fixtures/real_demo): detections -> as-observed map -> legacy GIS uploaded + activated -> engine
make demo        # then open http://127.0.0.1:$PORT
```
Run by p1 on 2026-11-15 on `dev`: `make demo-real` finishes in about 1.3 s: 374 detected assets (219 poles, 154 street lights, 1 box), legacy dataset `ds-legacy-01` (362 poles) active, 4 open discrepancies (2 moved, 2 missing). Checked on a running API: `/api/detections` (374), `/api/discrepancies` (83), `/api/assets/<id>` with `imagery[]` + `street_view` (275 of 362 legacy poles have a photo), `/api/route/<id>`, `/api/export/observed.kml`.

| command / endpoint | what it does |
|---|---|
| `make coverage` | counts Mapillary images and pole/street-light features in the demo area and 2 neighbours (needs `MAPILLARY_TOKEN`) |
| `make roads` | caches OSM roads (Overpass) for offline routing; rerun when Overpass is at capacity |
| `make eval-real` | scores the engine's discrepancies on the legacy file against the documented edits, detector precision on the hand-checked sample, and the real PPC KMZ coverage (2026-11-15: moved 2/3, missing 2/3, 0 false alarms; ghosts and attributes 0) |
| `POST /api/gis/upload`, `GET /api/gis/datasets`, `POST /api/gis/datasets/{id}/activate` | upload a .kmz/.kml/.geojson and make it the network the engine compares against (raw attributes kept) |
| `GET /api/route/{asset_id}?from=lon,lat` | route to the nearest road access point (OSRM, straight-line fallback) + Google Maps link |
| `GET /api/imagery/{image_id}`, `/api/imagery/{image_id}.jpg`, `/api/detections?bbox=` | detection photos, boxes and detected assets |
| `GET /api/export/observed.geojson` / `.kml` | the as-observed map, 100% from detections |
| `GET /api/config` | demo area, depot, `street_view_mode`, which keys are set (never the Mapillary token) |

Known limits (2026-11-15): ghost poles are flagged only where a camera passed within 25 m (the 2 planted ghosts were off the camera route); material/voltage are not visible to the detector and 0 pole transformers were detected, so attribute edits are not found from imagery; the offline bundle ships 15 of 35 thumbnails; Overpass was down, so the access point on real roads is untested (falls back to the asset position).
Licences: imagery from Mapillary contributors (CC BY-SA 4.0, attribution + link on every photo); roads from OpenStreetMap (ODbL); Google Street View only embedded, never downloaded or analysed.

## Environment variables

Names only; values go in `.env`, which is gitignored. See `.env.example`.

| name | purpose |
|---|---|
| `PORT` | API port (Vite dev uses `PORT+1000`) |
| `DB_PORT`, `DATABASE_URL` | local PostgreSQL + PostGIS (`DB_PORT = 54000 + PORT - 3000`) |
| `DATA_MODE` | `fixture` (committed mini town) or `sample` (ingested PPC sample) |
| `LLM_MODE` | `replay` (demo default: reads `data/cache/llm/`, no network) or `live` |
| `GEMINI_API_KEY` | only for `LLM_MODE=live` document parsing |
| `MAPILLARY_TOKEN` | server-only: imagery fetch and `make coverage` |
| `GOOGLE_MAPS_API_KEY` | browser key restricted by HTTP referrer, for the Street View embed; without it the UI shows an "Open Street View" link |
| `STREET_VIEW_MODE` | `link` forces the link fallback |
| `AREA_NAME`, `AREA_BBOX`, `DEPOT` | override the demo area (`minx,miny,maxx,maxy`) and the depot (`lon,lat`) |
| `ROUTING_OFFLINE` | `1`: routing uses only the cache (stage without network) |
| `GIS_DATASETS_DIR`, `DETECTED_ASSETS_PATH`, `IMAGERY_BRONZE_DIR` | where uploads, detected assets and imagery live (defaults under data/lake, gitignored) |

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
