# Decisions
| id | question | answer | date | source |
|----|----------|--------|------|--------|
| D-01 | Brief 1: what we build | GridTrust: GIS reconciliation and trust sidecar for PPC, Challenge 2 (self-updating digital grid model) | 2026-11-14 | BRIEF |
| D-02 | Brief 2: 60-second demo | trust dashboard -> red zone/cable evidence -> ghost diff approve -> reject false Mapillary pole -> /field trace + photo -> make eval numbers; works when make demo-data && make demo + Playwright e2e pass | 2026-11-14 | BRIEF |
| D-03 | Brief 3: judging | (1) mechanism identifying field changes, (2) visible confidence for unverified sections; works alongside existing GIS; ANRE human-in-the-loop | 2026-11-14 | BRIEF |
| D-04 | Brief 4: scope | MUST/SHOULD/NICE as in docs/BRIEF.md item 4 and MASTER-PLAN section 5 | 2026-11-14 | BRIEF |
| D-05 | Brief 5: constraints | Python 3.12 uv FastAPI GeoPandas DuckDB; React TS Vite MapLibre; no Google imagery extraction, no GIS write, no real data in git, no live LLM on demo path | 2026-11-14 | BRIEF |
| D-06 | Brief 6: deadline | 2026-11-16T12:00+02:00 (ASSUMED until confirmed), freeze 240 min, demo prep 90 min | 2026-11-14 | BRIEF |
| D-07 | Brief 7: team | 4 humans, 5 agents (Codex not used): p1-p4 builders, p5 = H2 agy verifier; integrator tasks to p1 | 2026-11-14 | human |
| D-08 | Brief 8: accounts | GitHub x4, Claude Code (H1,H2), agy (all); GEMINI_API_KEY per person, MAPILLARY_TOKEN optional; no paid LLM keys | 2026-11-14 | BRIEF |
| D-09 | Brief 9: repo | git@github.com:ioanstefan2020/AI.Pls.Cook.git, no existing code, PPC sample in data/raw/ppc_sample (gitignored) | 2026-11-14 | BRIEF |
| D-10 | Brief 10: cut order and fallback | explanations -> N-1 -> vision -> Mapillary/OSM -> verify -> planner -> field PWA -> LLM -> meters -> eval; fallback mini town fixture + replay + video | 2026-11-14 | BRIEF |
| D-11 | D1 product | GridTrust: GIS reconciliation and trust sidecar for the GIS team plus a field view for electricians | 2026-11-14 | human |
| D-12 | D2 scope | 48-hour build, demo on ONE small locality from the real PPC sample | 2026-11-14 | human |
| D-13 | D3 backend | Python 3.12 (uv), FastAPI, GeoPandas+Shapely 2+pyproj, NetworkX, DuckDB+spatial, Pydantic v2, pytest, ruff | 2026-11-14 | human |
| D-14 | D4 frontend | React+TypeScript+Vite+MapLibre GL JS, TanStack Query, Tailwind; responsive /field PWA route | 2026-11-14 | human |
| D-15 | D5 data lake | folders + DuckDB medallion bronze/silver/gold; no Spark, Kafka, Postgres | 2026-11-14 | human |
| D-16 | D6 trust | Bayesian log-odds evidence fusion with per-source reliability learned as Beta(alpha,beta) from decisions; not an LLM | 2026-11-14 | human |
| D-17 | D7 LLM | only for reading documents/free text (and optional photos); Gemini free key behind provider interface; every call cached; demo in replay mode | 2026-11-14 | human |
| D-18 | D8 imagery | Google Maps/Street View for human verification via deep links only; Mapillary + OSM as automated sources (NICE) | 2026-11-14 | human |
| D-19 | D9 human in the loop | always; lanes batch-approve, desk review, field check grouped by transformer post | 2026-11-14 | human |
| D-20 | D10 proof | scenario factory injects known changes into the real sample, noisy generators, evaluation harness precision/recall | 2026-11-14 | human |
| D-21 | D11 data | real PPC data never in git; data/raw gitignored; only synthetic fixtures committed | 2026-11-14 | human |
| D-22 | D12 CRS | compare in EPSG:3844, display in EPSG:4326; ignore differences < 1 m or within source sigma | 2026-11-14 | human |
| D-23 | D13 team (amended at kickoff) | 5 agents for 4 humans: p1-p4 builders, p5 = H2's second agent (agy) verifier; Codex not used; integrator tasks I-1..I-4 go to p1 | 2026-11-14 | human |
| D-24 | D14 deadline (ASSUMPTION until confirmed) | 2026-11-16T12:00+02:00; freeze 240 min; demo prep 90 min | 2026-11-14 | human |
| D-25 | D14 deadline confirmed | 2026-11-16T12:00+02:00 confirmed by human; supersedes the D14 assumption (D-24) | 2026-11-14 | human |
| D-26 | DA-2 shared network code | T-00 adds NetworkModel protocol (load, graph, upstream_path, zone_of) + fixture impl in contracts/network.py; T-02 adds TrustProvider protocol (trust_for(ids)) in contracts/evidence.py; T-21, T-22, T-40 depend on T-00 and T-02 | 2026-11-14 | human |
| D-27 | DA-3 demo beats 3-4 | script shows the reliability bar moving and "N assets changed, delta X" in the change feed, not guaranteed zone recolour; beat 4 is a batch reject of several Mapillary detections; T-22 pins the deltas in a test | 2026-11-14 | human |
| D-28 | DA-4 real sample go/no-go | at end of T-01 (H+3) p1 logs one decision: real sample, real sample + fixture overlay, or fixture town; p4 ties the demo case to a named edge id then | 2026-11-14 | human |
| D-29 | DA-5 eval not circular | config/scenarios.yaml holds hidden true source reliabilities that differ from config/sources.yaml priors; engine never reads them | 2026-11-14 | human |
| D-30 | DA-6 DuckDB and offline | geometry stored as WKB, maths in Shapely/GeoPandas; DuckDB spatial extension optional, never required; eval and demo-data use their own DB file or the API (single-writer lock); blank map style fallback; one offline rehearsal in V-4 | 2026-11-14 | human |
| D-31 | DA-1 p1 load | I-1..I-4 stay on p1 (README, DEMO, PITCH); V-2..V-4 on p5 also run the clean-clone smoke from p5's clone; T-14 fieldwork and T-15 export move to p2 (export at backend/gridtrust/api/engine/export.py) | 2026-11-14 | human |
| D-32 | Gemini model and SDK | google-genai 3.3.x, model gemini-3.8-flash pinned in config, structured output via response_json_schema (research 2026-11-14) | 2026-11-14 | researcher |
| D-33 | Satellite basemap | Esri World Imagery display-only with attribution "Esri, Vantor, Earthstar Geographics, and the GIS User Community"; licence UNVERIFIED; ANCPI not usable | 2026-11-14 | researcher |
| D-34 | Mapillary licence | derived data shown with Mapillary logo and link back; CC BY-SA imagery | 2026-11-14 | researcher |
| LOCK | decisions frozen | LOCK | 2026-11-14 | human |
| D-35 | D-35 branches (amends trunk-on-main) | everybody works on branch dev; nobody commits to main; ship hook pushes dev; p1 promotes dev to main (fast-forward) only when make test, make lint and smoke pass; team.json main=dev | 2026-11-14 | human |
| D-36 | D-36 database (supersedes D-15, D-30, DuckDB in D-05 and D-13) | PostgreSQL 16 + PostGIS in Docker (postgis/postgis:16-3.4), psycopg 3, schemas bronze/silver/gold, docker-compose.yml and backend/gridtrust/db owned by p2, eval uses database gridtrust_eval | 2026-11-14 | human |
| D-37 | D-37 helpers | H2 uses Codex and Claude subagents as workers inside p2 paths only; amends "Codex not used" in D-07 and D-23; they are not team agents | 2026-11-14 | human |
| D-38 | D-38 trust spec amendments | MASTER-PLAN section 8.1 overrides section 8: weight floor 0, red at <= 50, per-observation position_sigma_m, decision effects on the asset (approve raises trust), definitions for missing_in_gis prior, stale, coverage, strong disagreement, audit hash; Observation gains optional position_sigma_m and status | 2026-11-14 | human |
| D-39 | D-39 hosting (open) | Lovable can host only the built frontend; demo stays make demo on a laptop; public URL only after MUST is green, p1 decides | 2026-11-14 | human |
| D-40 | D-28 real sample go/no-go | real sample + fixture overlay: real KMZ ingested with ids N-S-*/E-S-* next to the fixture town in one NetworkModel; scripted demo case stays on fixture E-0451; DATA_MODE=fixture fallback | 2026-11-14 | T-01 p1 (p2 profile of Retea_JT_PTAB_7812.kmz) |
| D-41 | engine wiring and demo reset | p2 owns TrustEngine wiring in api/engine/__init__.py (built from network.store.get_network, then set_trust_provider + set_evidence_lookup); gridtrust.engine.run_all(database=None) and gridtrust.db.reset_demo() provided by p2 for make demo-data | 2026-11-14 | p2 -> p1 18:43 |
| D-42 | I-4 timing / p1 parked | keep-open-park: MVP done; I-4 stays open until Monday demo prep; humans test everything first, then plan improvements before more building | 2026-11-14 | H1 answer 19:50 |
| D-43 | D-42 imagery source (amends D8) | automated detection on Mapillary images (CC BY-SA) with our own pretrained detector plus Mapillary's detections, and our own geotagged photos; Google Street View only embedded for humans (Maps Embed API), never downloaded or analysed | 2026-11-14 | human |
| D-44 | D-43 team round 2 | 4 agents p1-p4; p5 retired; H2 runs only p2; V-5 goes to p4 | 2026-11-14 | human |
| D-45 | D-44 branches round 2 (amends D-35) | one branch per task feat/T-xx-name from latest dev; ship hook pushes the branch; PR to dev; p1 merges within 30 min after make test and make lint, else the owner merges after the same checks; main moved only by p1 | 2026-11-14 | human |
| D-46 | D-45 keys | MAPILLARY_TOKEN and GOOGLE_MAPS_API_KEY in .env (empty until H1 pastes them); Mapillary token server-only; only the referrer-restricted Maps Embed key reaches the browser | 2026-11-14 | human |
| D-47 | D-46 demo story | detections build an as-observed GIS map; a documented-edit legacy file is uploaded and compared; second proof: real PPC KMZ vs the same detections; demo area decided by T-50 coverage check | 2026-11-14 | human |
| D-48 | D-47 real mode | DATA_MODE=real: no synthetic evidence; synthetic generators only for tests and the fixture fallback | 2026-11-14 | human |
| D-49 | D-48 UI base | round 2 UI builds on feat/minimal-ui (merged in dev 4c9b159); round 1 saved as tag round1-final | 2026-11-14 | human |
| D-50 | D-49 street_view_mode | embed: Google Street View iframe (Maps Embed API) inside the app panel; link mode stays as fallback when no key; human accepted the terms risk | 2026-11-14 | human |
| D-51 | D-50 demo area | PPC PTAB 7812 bbox: 2396 Mapillary images, 212 utility-pole and 132 street-light features (vector tiles, 2026-11-14) | 2026-11-14 | T-50 p1 |
| D-52 | I-5: promote dev->main despite red tests and invalid eval-real | human: promote anyway, gaps documented in DEMO.md | 2026-11-15 | human |
| D-53 | D-50 street view (amends D-50) | Google Street View = deep link only, no Google key, no embed; imagery analysed = Mapillary (CC BY-SA) and own photos only | 2026-11-15 | human H2 |
| D-54 | done criterion | a task is done after a review by a STRONGER model than the writer (Hydrogen->Argon, Astra medium->Astra high, Sonnet->Opus) against the real data path (no mocks, no hardcoded results), no blocker/high open; critical-path tasks also get a second-vendor review when quota allows; no end batch review | 2026-11-15 | human H2 |
| D-55 | merge rights (amends D-45) | anyone merges their own PR into dev after make test + make lint green and the D-53 verdict is recorded in the PR; p1 no longer gates merges; main is still moved only by p1 | 2026-11-15 | human H2 |
| D-56 | p1 takes over engine/imagery.py + evaluation real path: remove hard-coded demo answers (N-P-0010..12, DA-0183, GHOST in id), honest eval-real | H1: take it over yourself; p2's fix read the answer key | 2026-11-15 | human |
| D-57 | human answer 01:04: unblock + promote dev->main | done (main promoted); its '11/11, 100%' claim predates p1's audit: that engine read hard-coded answer ids; honest engine kept (H1 told p1 to take over the engine) | 2026-11-15 | human |

## Kit changes

- 2026-11-14 kit change: project skills gridtrust-rules, gis-domain, trust-model, evidence-adapter, scenario-factory, map-ui; agent geo-qa; library: security-review, design-review, wiring-audit, agent-forge, security-auditor; playwright MCP on; bash_allow uv/make/npm/npx/pytest/ruff/curl/python3 -m; kit.json deadline, freeze 240, demo prep 90, commands, smoke, wiring