# Requirements ledger (generated from docs/requirements.json: edit with tools/ledger.py, never by hand)

| id | requirement | source | tasks | status | evidence class | check | verified by |
|---|---|---|---|---|---|---|---|
| R-001 | Repo skeleton runs with one command: make dev starts API and frontend; make test and make lint run; /api/health answers on $PORT | MASTER-PLAN D3 D4 | T-00 | verified | REAL | cd backend && uv run pytest tests/api_network/test_health.py | ledger-run |
| R-002 | Real data and secrets protected: data/raw, data/lake and .env are gitignored; no real client code in fixtures | MASTER-PLAN D11 | T-00 | verified | REAL | cd backend && uv run pytest tests/network/test_r002_data_pro | ledger-run |
| R-003 | PPC sample profiled: layers, CRS, fields, null rates, id and date fields documented, field mapping YAML proposed | MENTOR-NOTES sample | T-01, T-10 | verified | FAKE-ONLY | cd backend && uv run pytest tests/ingest/test_profile.py | ledger-run |
| R-004 | Sample ingested into the network model with all asset kinds (substation, transformer post, pole transformer, pole, distribution box, branch box, switch, client; LEA, LES, service drop; consumer, prosumer, producer) and TechSpec by code | MENTOR-NOTES grid model | T-10 | verified | FAKE-ONLY | cd backend && uv run pytest tests/ingest/test_sample_ingest. | ledger-run |
| R-005 | Topology graph built (explicit or snapped) with a validation report of orphans, dangles and loops | MASTER-PLAN 6 | T-11 | verified | REAL | cd backend && uv run pytest tests/network/test_topology.py t | ledger-run |
| R-006 | Zones are transformer service areas with polygons, client counts, trust and weakest asset | MENTOR-NOTES zone | T-11 | planned | UNTESTED |  |  |
| R-007 | Network API returns layers as GeoJSON, asset detail with attributes and TechSpec, zones | MASTER-PLAN 9 | T-12 | verified | REAL | cd backend && uv run pytest tests/api_network/test_network_a | ledger-run |
| R-008 | Search by asset id, code, POD or address returns assets and the map flies to them | MENTOR-NOTES search | T-12, T-31 | verified | REAL | npm --prefix frontend test -- --run src/panels/SearchBar.tes | ledger-run |
| R-009 | make demo-data builds the full demo state from the real sample (fixture fallback) and make demo serves it on $PORT | BRIEF 2 | T-17 | planned | UNTESTED |  |  |
| R-010 | Evidence contracts and source registry with priors, half-life, sigma, lineage and synthetic flag | MASTER-PLAN 7.2 | T-02 | verified | REAL | uv run --project backend pytest -q backend/tests/engine/test | ledger-run |
| R-011 | Evidence lake with bronze, silver, gold layers in DuckDB; POST /api/observations stores observations | MASTER-PLAN D5 | T-20 | verified | REAL | DATABASE_URL=postgresql://gridtrust:gridtrust@127.0.0.1:5400 | ledger-run |
| R-012 | Matcher links observations to assets by id, then spatial within source sigma, then topology; ambiguous matches go to review | MASTER-PLAN 4 A3 | T-21 | verified | REAL | uv run --project backend pytest -q -p no:warnings backend/te | ledger-run |
| R-013 | Discrepancies detected of kinds missing_in_gis, ghost_in_gis, moved, attribute_mismatch, connectivity_mismatch, stale; moves under 1 m ignored | MENTOR-NOTES 1m | T-21 | verified | REAL | uv run --project backend pytest -q -p no:warnings backend/te | ledger-run |
| R-014 | Trust per asset follows MASTER-PLAN section 8 exactly (prior, log-odds fusion, decay, lineage dedup, bands) | MASTER-PLAN 8 | T-22 | verified | REAL | uv run --project backend pytest -q -p no:warnings backend/te | ledger-run |
| R-015 | Zone trust aggregates assets by criticality, client connectivity trust propagates as path minimum, grey when no evidence | MASTER-PLAN 8 | T-22 | verified | REAL | uv run --project backend pytest -q -p no:warnings backend/te | ledger-run |
| R-016 | Decisions approve, reject, field_check with three lanes batch, desk, field and batch approve | MASTER-PLAN D9 | T-23 | planned | UNTESTED |  |  |
| R-017 | Decision log is append-only and hash-chained; tampering is detected | MASTER-PLAN 17 | T-23 | planned | UNTESTED |  |  |
| R-018 | Source reliability learned as Beta(alpha,beta) from decisions (desk 0.5, field 1.0) and affected assets are re-scored | MENTOR-NOTES trust feedback | T-23 | planned | UNTESTED |  |  |
| R-019 | KPIs, change feed and trust-over-time snapshots served by the API | MENTOR-NOTES dashboard | T-25 | planned | UNTESTED |  |  |
| R-020 | Web app shell with MapLibre map and streets/satellite basemap switch | MASTER-PLAN D4 | T-03 | verified | REAL | npm --prefix frontend test -- --run src/map/styles.test.ts - | ledger-run |
| R-021 | Distinct symbology per node kind, voltage colours, LEA solid vs LES dashed, width by section, prosumer/producer markers, legend, layer toggles | MENTOR-NOTES symbology | T-30 | verified | REAL | npm --prefix frontend test -- --run src/map/styles.test.ts - | ledger-run |
| R-022 | Click any asset opens a panel with attributes, TechSpec, trust gauge, band, coverage, evidence list with snippets or photos, history | MENTOR-NOTES click | T-31 | verified | REAL | npm --prefix frontend test -- --run src/panels/AssetDetailPa | ledger-run |
| R-023 | Search bar in the UI | MENTOR-NOTES search | T-31 | verified | REAL | npm --prefix frontend test -- --run src/panels/SearchBar.tes | ledger-run |
| R-024 | Zone trust heatmap with grey hatch for no evidence | Challenge rubric 2 | T-32 | verified | REAL | npm --prefix frontend test -- --run src/map/styles.test.ts - | ledger-run |
| R-025 | Review queue UI with filters and GIS-vs-proposed comparison and approve, reject, field-check actions that re-colour live | Challenge rubric 1 | T-33 | verified | REAL | npm --prefix frontend test -- --run src/review/ReviewQueueMo | ledger-run |
| R-026 | Ghost diff shows the proposed geometry dashed over the GIS geometry on the map | MASTER-PLAN 5 | T-33 | verified | REAL | npm --prefix frontend test -- --run src/review/ReviewQueueMo | ledger-run |
| R-027 | Dashboard with KPIs, zones by band, discrepancies by kind, source reliability with interval, change feed, trust over time | MENTOR-NOTES dashboard | T-34 | verified | REAL | npm --prefix frontend test -- --run src/dashboard/DashboardM | ledger-run |
| R-028 | Mini town fixture in contract format committed for tests and fallback demo | BRIEF 10 | T-04 | verified | REAL | cd backend && uv run pytest tests/scenarios/test_fixture.py | ledger-run |
| R-029 | Scenario factory applies seeded mutations of 7 kinds to the network and writes ground truth | MASTER-PLAN D10 | T-40 | verified | REAL | cd backend && uv run pytest tests/scenarios/test_mutations.p | ledger-run |
| R-030 | Evidence generators produce work orders (Romanian text), ATR/PIF, smart meters, field reports, Mapillary-like detections and citizen reports from truth with per-source noise, flagged synthetic | MASTER-PLAN D10 | T-41 | verified | REAL | cd backend && uv run pytest tests/sources/test_generators.py | ledger-run |
| R-031 | make eval reports precision and recall per discrepancy kind, trust AUC, learned vs default reliability | MASTER-PLAN D10 | T-42 | verified | REAL | make eval | ledger-run |
| R-032 | Smart-meter analytics: meters per PT vs GIS clients, reverse flow without GIS prosumer, outage co-occurrence infers parent and flags connectivity | MENTOR-NOTES outages | T-24 | planned | UNTESTED |  |  |
| R-033 | Trace from a client to its connected transformer post with path, length and path trust; low trust gives top-3 candidate posts with reasons and a navigation link | MENTOR-NOTES nearest transformer | T-13, T-35 | verified | REAL | npm --prefix frontend test -- --run src/map/trace/TracePanel | ledger-run |
| R-034 | Field-check tasks grouped by transformer post with priority and visit order | MENTOR-NOTES send to X Y Z | T-14 | planned | UNTESTED |  |  |
| R-035 | Approved changes export as a GeoJSON change set for the existing GIS | Challenge constraint | T-15 | planned | UNTESTED |  |  |
| R-036 | Romanian documents parsed by LLM into observations with confidence and snippet; cached; replay mode needs no key | MASTER-PLAN D7 | T-43 | verified | REAL | cd backend && uv run pytest tests/sources/test_llm_parser.py | ledger-run |
| R-037 | Field PWA route shows location, tasks, trace and navigation and sends photo reports as observations | MENTOR-NOTES field app | T-44 | verified | REAL | python3 frontend/src/field/verify_R_037.py | ledger-run |
| R-038 | Verify buttons open Street View and satellite at the asset and record an imagery check observation | MASTER-PLAN D8 | T-36 | verified | REAL | npm --prefix frontend test -- --run src/panels/AssetDetailPa | ledger-run |
| R-039 | End-to-end test of the demo script passes against the running app | BRIEF 2 | V-1, V-2, V-3, V-4 | planned | UNTESTED |  |  |
| R-040 | README with verified run commands, demo script, pitch and fallback video ready; clean clone runs | BRIEF 10 | I-1, I-2, I-3, I-4 | in-progress | UNTESTED |  |  |
| R-041 | OSM power features and Mapillary utility-pole detections become observations with licence noted | MASTER-PLAN D8 | T-45 | verified | REAL | cd backend && uv run pytest tests/sources/test_external.py | ledger-run |
| R-042 | Field photos classified by a vision model into attribute observations | MASTER-PLAN 5 | T-46 | verified | REAL | cd backend && uv run pytest tests/sources/test_vision.py | ledger-run |
| R-043 | N-1 view shows which zones an alternate path can supply for an MV fault | MENTOR-NOTES N-1 | T-16 | verified | REAL | cd backend && uv run pytest tests/network/test_n1.py | ledger-run |
| R-044 | Plain-language explanations in Romanian and English, language toggle and dark mode | MASTER-PLAN 5 | T-26, T-37 | verified | REAL | npm --prefix frontend test -- --run src/panels/AssetDetailPa | ledger-run |

Status counts: {'verified': 33, 'planned': 10, 'in-progress': 1}. Verified by class: {'REAL': 31, 'FAKE-ONLY': 2}.
