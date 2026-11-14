# Contracts (GridTrust)

Every interface between agents. Source: docs/ref/MASTER-PLAN.md sections 7 and 9, plus the locked kickoff decisions (DA-2: NetworkModel and TrustProvider protocols).
Change rule: edit this file, then `python3 tools/team.py say --to all "CONTRACTS: <what changed>"`, then update your own mock. Never change a shape silently.

Conventions
- JSON everywhere; geometry as GeoJSON in **EPSG:4326** `[lon, lat]`. Metric coordinates (`geom_m`) are **EPSG:3844** `[x, y]` metres. All distances in 3844.
- Ids are strings. Timestamps ISO 8601 with offset. Dates without a value are `null`, never `""`.
- Python models: Pydantic v2 in `backend/gridtrust/contracts/network.py` (p1) and `contracts/evidence.py` (p2). TypeScript types mirror them in `frontend/src/api/types.ts` (p3).
- Mocks until the real part lands: inline examples below; p3 uses `frontend/public/mock/*.json` (same shapes); once T-04 lands, everyone uses the fixture `data/fixtures/mini/` (p4).

---

## 1. Network (gold): `contracts/network.py`, producer p1 (ingest T-10, network T-11), consumers p2, p3, p4

### Node
```json
{"id":"N-PT-0012","kind":"transformer_post","voltage":"MV","geom":{"type":"Point","coordinates":[26.1021,44.4305]},
 "geom_m":[585123.4,328456.7],"code":"41-1234","name":"PT 1234 Str. Florilor","attrs":{"subtype":"PTAB","power_kva":400},
 "zone_id":"Z-N-PT-0012","gis_last_update":"2019-03-11","source":"gis"}
```
`kind ∈ substation | transformer_post | pole_transformer | pole | distribution_box | branch_box | switch | service_point`; `voltage ∈ HV | MV | LV`. `gis_last_update` null = date unknown (prior 0.6).

### Edge
```json
{"id":"E-0451","kind":"underground_cable","voltage":"LV","from_node":"N-PT-0012","to_node":"N-CD-0031",
 "geom":{"type":"LineString","coordinates":[[26.1021,44.4305],[26.1030,44.4311]]},"length_m":96.4,
 "attrs":{"section_mm2":150,"material":"Al","conductor_type":"NA2XBY","install_year":2008},
 "spec_code":"TS-88812","zone_id":"Z-N-PT-0012","gis_last_update":"2019-03-11"}
```
`kind ∈ overhead_line (LEA) | underground_cable (LES) | service_drop`.

### Client
```json
{"code":"C-000123","pod":"POD-RO-000123","node_id":"N-SP-0123","type":"prosumer","contracted_kw":7.0,"pv_kw":5.0,
 "address":"Str. Florilor 12","geom":{"type":"Point","coordinates":[26.1033,44.4313]}}
```
`type ∈ consumer | prosumer | producer`. Fixtures use pseudonymised codes only.

### TechSpec
```json
{"spec_code":"TS-88812","material":"Al","length_m":96.0,"section_mm2":150,"updated_at":"2021-06-01"}
```

### Zone
```json
{"id":"Z-N-PT-0012","name":"PT 1234 Str. Florilor","geom":{"type":"Polygon","coordinates":[[[26.10,44.43],[26.11,44.43],[26.11,44.44],[26.10,44.43]]]},
 "n_assets":84,"n_clients":37,"trust":62.5,"coverage":2,"band":"amber","weakest_asset_id":"E-0451"}
```
Zone id = `"Z-" + PT node id`. `trust`, `coverage`, `band`, `weakest_asset_id` are filled from TrustProvider (null before the engine runs).

### NetworkModel protocol (DA-2; p1 provides the real and a fixture implementation in T-00, p2 and p4 import it, never write their own loader)
```python
class NetworkModel(Protocol):
    def load(self, path: str) -> None: ...            # data/fixtures/mini/ or the ingested sample
    def nodes(self) -> list[Node]: ...
    def edges(self) -> list[Edge]: ...
    def clients(self) -> list[Client]: ...
    def techspecs(self) -> dict[str, TechSpec]: ...
    def graph(self) -> "networkx.Graph": ...          # node ids as graph nodes, edge id in data["id"]
    def upstream_path(self, asset_id: str) -> list[str]: ...  # asset ids from the asset up to its feeding PT/PTA (inclusive)
    def zone_of(self, asset_id: str) -> str | None: ...
    def get(self, asset_id: str) -> Node | Edge | None: ...
```
Function `load_network(path) -> NetworkModel` in `backend/gridtrust/contracts/network.py` (landed in T-00).
Folder format it reads: `nodes.geojson`, `edges.geojson`, `clients.geojson` (EPSG:4326 FeatureCollections, properties = contract fields; `geom_m`/`length_m` computed in 3844 when absent) and optional `techspec.csv` (columns = TechSpec fields). Zones: multi-source BFS from every transformer_post/pole_transformer over LV edges; MV/HV assets and edges between two zones get `zone_id` null; an explicit `zone_id` in the data wins. Example: backend/tests/network/fixture_tiny/.
`gridtrust/` and `gridtrust/contracts/` are namespace packages: do not add `__init__.py` there.

---

## 2. Evidence (silver): `contracts/evidence.py`, producer p2 (T-02), consumers p1, p3, p4

### Source (from `config/sources.yaml`)
```json
{"id":"work_order","kind":"work_order","label":"Closed work orders (WFM)","synthetic":true,"prior":0.75,
 "alpha":7.5,"beta":2.5,"half_life_days":730,"position_sigma_m":30}
```

### Observation
```json
{"id":"OBS-77","source_id":"work_order","lineage_id":"WO-2291","observed_at":"2026-10-25T10:00:00+03:00",
 "ingested_at":"2026-11-14T20:00:00+02:00","target_asset_id":"E-0451",
 "geom":{"type":"LineString","coordinates":[[26.1021,44.4305],[26.1026,44.4312],[26.1030,44.4311]]},
 "claim":"position","value":{"route":"proposed"},"extractor_confidence":0.86,
 "raw_ref":{"uri":"data/fixtures/mini/docs/WO-2291.txt","page":1,"snippet":"cablu LES mutat pe partea dreapta a sensului giratoriu","photo":null}}
```
Optional fields (added 2026-11-14, D-38; additive, old mocks stay valid): `"position_sigma_m": 3.0` (accuracy of THIS observation; null/absent = the source's value) and `"status": "active" | "accepted" | "refuted"` (set by the engine after a decision; default `active`; refuted observations are shown struck through and do not count).
`claim ∈ exists | absent | position | attribute | connectivity`. `value` examples: `{"attribute":"material","value":"Cu"}`, `{"parent":"N-PT-0013"}`, `{"kind":"pole"}`.

### Discrepancy
```json
{"id":"D-0007","kind":"moved","asset_id":"E-0451","zone_id":"Z-N-PT-0012",
 "proposed_change":{"type":"Feature","geometry":{"type":"LineString","coordinates":[[26.1021,44.4305],[26.1026,44.4312],[26.1030,44.4311]]},
   "properties":{"diff":{"geom":"rerouted","max_offset_m":14.2}}},
 "supporting":["OBS-77","OBS-81"],"contradicting":[],"confidence":0.82,"lane":"desk","status":"open","impact_clients":37}
```
`kind ∈ missing_in_gis | ghost_in_gis | moved | attribute_mismatch | connectivity_mismatch | stale`; `lane ∈ batch | desk | field`; `status ∈ open | approved | rejected | field_check | auto_candidate`.

### Decision (append-only, hash-chained)
```json
{"id":"DEC-0003","discrepancy_id":"D-0007","actor":"ana","role":"reviewer","outcome":"approve","method":"desk",
 "note":"matches PIF","ts":"2026-11-15T10:12:00+02:00","prev_hash":"9f1c...","hash":"a83b..."}
```
`hash = sha256(prev_hash + json.dumps(other fields, sort_keys=True, separators=(",",":"), ensure_ascii=False))`, hex; first `prev_hash` = 64 zeros. `role ∈ viewer | reviewer | field`; only reviewer/field may decide (the role comes from the request body: demo roles, not authentication; never call it secure in the pitch).
Effect of a decision on trust (MASTER-PLAN 8.1 item 4): **approve** = the working model adopts the proposed change, the claim is re-based as verified now, trust rises; **reject** = the supporting observations become `refuted` and stop counting; **field_check** = no learning, goes to fieldwork.

### AssetTrust
```json
{"asset_id":"E-0451","score":41.0,"band":"red","coverage":3,"last_verified":"2026-10-25",
 "explanation":[{"obs_id":"OBS-77","source_id":"work_order","effect_points":-18.5,"text":"Work order WO-2291 says the cable was moved"}]}
```
`band ∈ green | amber | red | grey`. Red when exists/connectivity ≤ 50 with contradicting evidence (inclusive, MASTER-PLAN 8.1). `effect_points` is 0 for a source at reliability ≤ 0.5 (weights are never negative).

### TrustProvider protocol (DA-2; p2 provides it in T-02 with a constant fake, the real one in T-22; p1's routes call it)
```python
class TrustProvider(Protocol):
    def trust_for(self, asset_ids: list[str]) -> dict[str, AssetTrust]: ...
    def zone_trust(self, zone_ids: list[str] | None = None) -> dict[str, dict]: ...  # {zone_id: {trust, coverage, band, weakest_asset_id}}
```
Fake until T-22: every asset score 70, band amber, coverage 1.

### SourceAdapter protocol (extension point; p2 defines, p4 implements)
```python
class SourceAdapter(Protocol):
    source: Source
    def read(self, bronze_path: str) -> Iterable[Observation]: ...
```

---

## 3. HTTP API (FastAPI, all under `/api`, on `$PORT`)

Routers are auto-discovered: each package `backend/gridtrust/api/<name>/__init__.py` exposes `router = fastapi.APIRouter()` with paths WITHOUT the `/api` prefix (main.py adds it). p2 creates `api/engine/`, p4 may create `api/eval/`; nobody edits main.py. Unknown `/api/*` paths return 404; everything else falls back to the built SPA (`make demo`).

| method | path | producer | consumer | mock until it lands |
|---|---|---|---|---|
| GET | /api/health | p1 | all, smoke | `{"status":"ok","data_mode":"fixture","llm_mode":"replay"}` |
| GET | /api/network?layers=nodes,edges,clients&bbox=minx,miny,maxx,maxy | p1 | p3, p4 | frontend/public/mock/network.json |
| GET | /api/assets/{id} | p1 (+p2 trust) | p3, p4 | mock/asset-E-0451.json |
| GET | /api/zones | p1 (+p2 trust) | p3 | mock/zones.json |
| GET | /api/search?q= | p1 | p3, p4 | mock/search.json |
| GET | /api/trace/{id} | p1 | p3, p4 | mock/trace.json |
| GET | /api/topology | p1 | p3 (optional), p5 | none: `{"counts":{...},"orphans":[],"dangles":[],"loops":[[...]],"broken_edges":[],"self_loops":[],"voltage_hierarchy_breaks":[],"lv_without_zone":[],"component_sizes":[],"ok":true}` |
| GET | /api/n1 | p1 | p3 (optional, NICE) | none: `{"substations":[],"supplied_pts":[],"unsupplied_pts":[],"ties":[],"faults":[{"edge_id","zones_lost":[],"zones_restorable":[],"zones_unserved":[],"clients_lost":0}],"summary":"radial: ...","names":{}}` |
| GET | /api/fieldwork?near=lon,lat | p2 (T-14) | p4 | mock/fieldwork.json |
| GET | /api/export/changeset | p2 (T-15) | judges, p1 | mock/changeset.json |
| POST | /api/observations | p2 | p4 (field), generators | echo the body with an id |
| GET | /api/discrepancies?zone=&status=&lane=&kind= | p2 | p3 | mock/discrepancies.json |
| POST | /api/discrepancies/{id}/decision | p2 | p3 | mock/decision-result.json |
| GET | /api/sources | p2 | p3 | mock/sources.json |
| GET | /api/kpis | p2 | p3 | mock/kpis.json |
| GET | /api/changes | p2 | p3 | mock/changes.json |
| GET | /api/eval | p4 | p3 | mock/eval.json |

Shapes:
- **/api/network** → `{"nodes": FeatureCollection, "edges": FeatureCollection, "clients": FeatureCollection}`. Each Feature: `geometry` + `properties` = the Node/Edge/Client fields minus geom, plus `trust`, `band`, `coverage`, `synthetic_evidence` (bool).
- **/api/assets/{id}** → `{"asset": Node|Edge, "asset_type":"node"|"edge", "techspec": TechSpec|null, "trust": AssetTrust, "observations": [Observation], "decisions": [Decision], "discrepancies": [Discrepancy]}`.
- **/api/zones** → `FeatureCollection` of Zone (properties = Zone fields minus geom).
- **/api/search?q=** → `{"results":[{"id":"N-PT-0012","kind":"transformer_post","label":"PT 1234 Str. Florilor","geom":Point}]}`. Matches id, code, POD, address substring, max 20.
- **/api/trace/{id}** → `{"asset_id":"N-SP-0123","pt_id":"N-PT-0012","path":["N-SP-0123","E-0901","N-CD-0031","E-0451","N-PT-0012"],"geom":LineString,"length_m":240.5,"path_trust":48.0,"candidates":[{"pt_id":"N-PT-0013","rank":1,"reasons":["network distance 310 m","9 meters report to it"],"nav_url":"https://www.google.com/maps/dir/?api=1&destination=44.4311,26.1040"}],"nav_url":"https://www.google.com/maps/dir/?api=1&destination=44.4305,26.1021"}`. `candidates` non-empty only when `path_trust < 50`, max 3.
- **/api/fieldwork?near=** → `{"groups":[{"pt_id":"N-PT-0012","priority":12.4,"tasks":[{"discrepancy_id":"D-0007","asset_id":"E-0451","kind":"moved","geom":Point}]}],"visit_order":["N-PT-0012","N-PT-0013"]}`.
- **/api/export/changeset** → `{"type":"FeatureCollection","features":[{"type":"Feature","geometry":...,"properties":{"op":"update"|"insert"|"delete","asset_id":"E-0451","discrepancy_id":"D-0007","decision_id":"DEC-0003","provenance":[{"source_id":"work_order","uri":"...","snippet":"..."}]}}]}`.
- **POST /api/observations** → body: one Observation (without id/ingested_at) or `{"observations":[...]}`; multipart for a field photo (`file` + `observation` JSON; max 10 MB, image/jpeg|png). Returns `{"ids":["OBS-901"],"rescored_assets":12}`.
- **/api/discrepancies** → `{"items":[Discrepancy + {"asset_kind","title"}],"total":27}`. `kind=stale` items are returned only when asked for with `kind=stale` (they can be many).
- **POST /api/discrepancies/{id}/decision** → body `{"outcome":"approve"|"reject"|"field_check","method":"desk"|"field","actor":"ana","role":"reviewer","note":""}`; batch: `POST /api/discrepancies/batch-decision` with `{"ids":[...], ...same}`. Returns `{"decision":Decision,"sources_changed":[{"id":"work_order","mean_before":0.750,"mean_after":0.762}],"assets_changed":14,"zones_changed":[{"id":"Z-N-PT-0012","trust_before":41.0,"trust_after":63.2,"band_before":"red","band_after":"amber"}]}`.
- **/api/sources** → `{"items":[Source + {"mean":0.762,"ci90":[0.56,0.91],"n_obs":42,"n_decisions":3}]}`.
- **/api/kpis** → `{"n_assets":812,"n_zones":5,"zones_by_band":{"green":3,"amber":0,"red":1,"grey":1},"open_discrepancies":27,"by_kind":{"moved":6,"missing_in_gis":5},"pct_verified_365d":0.34}`.
- **/api/changes** → `{"feed":[{"ts":"...","type":"decision"|"observation"|"rescore","text":"Approved D-0007; 14 assets changed","assets_changed":14}],"snapshots":[{"ts":"...","avg_trust":61.2,"zones_by_band":{...}}]}`.
- **/api/eval** → `{"seed":42,"generated_at":"...","per_kind":{"moved":{"precision":0.0,"recall":0.0,"n":0}},"trust_auc":0.0,"reliability":{"default_err":0.0,"learned_err":0.0},"synthetic":true}` (numbers only from a real `make eval` run).

### Database access (D-36; p2 provides it in T-20, everyone else imports it)
```python
# backend/gridtrust/db/__init__.py
def connect(database: str | None = None) -> "psycopg.Connection": ...   # DATABASE_URL, optional db name override
def migrate(database: str | None = None) -> None: ...                    # idempotent: schemas, PostGIS extension, tables
```
Env (p1 adds to `.env.example`): `DB_PORT=54000 + (PORT − 3000)` (p1 54001, p2 54002, p5 54005: two clones on one machine never clash) and `DATABASE_URL=postgresql://gridtrust:gridtrust@127.0.0.1:${DB_PORT}/gridtrust` (local development credentials only, bound to localhost). `make db` = `docker compose up -d --wait db` then `migrate()`; `make dev`, `make demo`, `make demo-data`, `make eval`, `make test` depend on it. `/api/health` adds `"db":"ok"`.

---

## 4. Files and folders between agents
| artifact | producer | consumer | format |
|---|---|---|---|
| data/fixtures/mini/ | p4 (T-04) | everyone (tests, fallback demo) | nodes.geojson, edges.geojson, clients.geojson, techspec.csv, docs/*.txt, README.md |
| config/sample_mapping.yaml | p1 (T-01/T-10) | ingest | source field → contract field, per layer, CRS |
| config/sources.yaml, config/trust.yaml | p2 | engine, p4 generators (ids only) | YAML |
| config/scenarios.yaml | p4 | scenarios, generators, evaluation ONLY | seeds, mutation counts, noise knobs, hidden true_reliability |
| data/lake/bronze/ + PostgreSQL | p2 lake, p4 sources | engine | bronze = files as received under `data/lake/bronze/<source>/` plus a row in `bronze.files`; silver/gold = tables in PostgreSQL + PostGIS (schemas `silver`, `gold`), database `gridtrust` from `DATABASE_URL`; eval uses database `gridtrust_eval`, tests `gridtrust_test`. Reach it only through `backend/gridtrust/db/` (p2) or the API |
| docker-compose.yml | p2 (T-20) | everyone, `make db` (p1) | service `db`, image `postgis/postgis:16-3.4`, bound to `127.0.0.1:${DB_PORT}`, named volume, healthcheck |
| data/lake/scenarios/<seed>/ground_truth.json | p4 | evaluation only | see skill scenario-factory |
| data/cache/llm/<sha256>.json | p4 | LLM parser in replay | `{"model","prompt_hash","response"}` |
| tests/e2e/ | p5 | `make e2e` | Playwright |
