# Plan split: GridTrust (5 agents, 4 humans)

> **UPDATE 2026-11-14 (read docs/TEAM-UPDATE.md first):** everybody works on branch **`dev`**, never on `main` (D-35). Database is **PostgreSQL + PostGIS** in Docker, not DuckDB (D-36). Trust spec amended (MASTER-PLAN section 8.1, D-38). One-time switch: `git fetch origin && git switch dev && git merge --no-edit origin/main`.

Deadline **Mon 2026-11-16 12:00 +02:00**. Freeze **Mon 08:00**. Demo prep **Mon 10:30**. Integration owner and demo owner: **p1**.
Read first: docs/CONTRACTS.md, skill gridtrust-rules, your folder's skill (below). State lives in git: `python3 tools/team.py next` tells you what to do.

## Who runs which agent
| human | agent | tool | role | port | skill to load |
|---|---|---|---|---|---|
| H1 (David) | p1 | Claude Code | builder: skeleton, ingest, network, network API, trace, demo data + integrator tasks I-1..I-4 (README, DEMO, PITCH) | 3001 | gis-domain, integrator |
| H2 | p2 | Claude Code | builder: evidence contracts, lake, engine, trust, reliability, meters, engine API, fieldwork, export | 3002 | trust-model, evidence-adapter |
| H3 | p3 | agy | builder: React app (map, symbology, panels, search, heatmap, review + ghost diff, dashboard, trace view) | 3003 | map-ui |
| H4 | p4 | agy | builder: fixtures, scenario factory, generators, evaluation, LLM parser, /field PWA, Mapillary/OSM | 3004 | scenario-factory, evidence-adapter |
| H2 | p5 | agy (second clone on H2's machine) | verifier: Playwright e2e of the demo path each wave + clean-clone smoke + offline rehearsal | 3005 | verifier |

Second agent: on H2's machine `python3 tools/team.py clone-as p5`, then `git switch dev` in that folder, start agy there. Codex and Claude subagents are used by H2 only as helpers inside p2's paths (D-37); they are not team agents.
Ports: API on $PORT (`python3 tools/team.py port`), Vite dev on $PORT+1000 with /api proxied.

## Paths (edit only your own; docs/** shared)
- p1: .env.example, backend/pyproject.toml, uv.lock, .python-version, backend/gridtrust/main.py, api/__init__.py, contracts/network.py, ingest/**, network/**, api/network/**, demo.py, backend/tests/{ingest,network,api_network}/**, config/sample_mapping.yaml, Makefile, frontend/package.json, package-lock.json, vite.config.ts, tsconfig*.json, index.html, docs/research/sample-profile.md, README.md, docs/DEMO.md, docs/PITCH.md
- p2: backend/gridtrust/contracts/evidence.py, lake/**, engine/**, api/engine/**, fieldwork/**, backend/tests/{lake,engine,api_engine,fieldwork}/**, config/sources.yaml, config/trust.yaml
- p3: frontend/src/{app,map,panels,review,dashboard,api}/**, frontend/src/main.tsx, frontend/public/mock/** (tests next to code, *.test.tsx)
- p4: backend/gridtrust/{sources,scenarios,evaluation}/**, backend/tests/{sources,scenarios,evaluation}/**, config/scenarios.yaml, data/fixtures/**, data/cache/llm/**, frontend/src/field/** (imports p3 map components read-only)
- p5: tests/e2e/**, tests/demo/**, docs/bugs/**

## Tasks per agent (order = wave, then id; first task has no dependency)
### p1 (first: T-00, then I-1)
  - I-1 [must, S, wave 0] README skeleton, demo script draft, pitch outline
  - T-00 [must, S, wave 0] Skeleton with every dependency: make dev (API + Vite), make test, make lint, make demo on $PORT, /api/health, network contracts + NetworkModel protocol with fixture impl, .env.example
  - T-01 [must, S, wave 0] Profile the PPC sample (layers, CRS, fields, null rates, ID/date fields, counts per kind) -> sample-profile.md + proposed sample_mapping.yaml + go/no-go decision (real / overlay / fixture) (deps T-00)
  - T-10 [must, M, wave 1] Sample → network model (all kinds, CRS normalise, field mapping YAML; fixture lo (deps T-01)
  - T-11 [must, M, wave 1] Topology graph (explicit or snapped), voltage hierarchy, zones = PT service area (deps T-10)
  - T-12 [must, M, wave 1] /api/network, /assets/{id}, /zones, /search; serve the frontend build (deps T-11, T-02)
  - I-2 [must, S, wave 2] integrate/verify wave 1 (deps T-10, T-11, T-12, T-20, T-21, T-22, T-30, T-31, T-32, T-40, T-41)
  - T-13 [should, M, wave 2] /api/trace: path to PT, length, path trust; low trust → top-3 candidate PTs (net (deps T-11, T-22)
  - T-17 [must, S, wave 2] `make demo-data`: ingest + scenario + evidence + engine on the real sample (fixt (deps T-12, T-23, T-41)
  - I-3 [must, S, wave 3] integrate/verify wave 2 (deps T-23, T-25, T-17, T-33, T-34)
  - I-4 [must, S, wave 3] Final demo rehearsal + fallback video checklist + pitch (docs/PITCH.md) (deps I-3)
  - T-16 [nice, M, wave 3] N-1 view: for an MV fault, zones an alternate path can supply (only if the sampl (deps T-11)
Mocks until deps land: TrustProvider fake (constant 70/amber) from contracts/evidence.py; fixture data/fixtures/mini/ (T-04) or CONTRACTS.md examples.
### p2 (first: T-02)
  - T-02 [must, S, wave 0] Evidence contracts, source priors, trust config + TrustProvider protocol
  - T-20 [must, M, wave 1] PostgreSQL+PostGIS lake (schemas bronze/silver/gold), docker-compose db, source registry, observation store, `POST /api/observations` (deps T-02)
  - T-21 [must, L, wave 1] Matcher (ID → spatial per σ → topological), the 6 discrepancy kinds, <1 m ignore (deps T-20, T-04, T-00, T-02)
  - T-22 [must, M, wave 1] Trust fusion exactly as in section 8, bands, coverage, propagation, zone aggrega (deps T-21, T-00, T-02)
  - T-14 [should, M, wave 2] /api/fieldwork: field-check tasks grouped by PT, priority Σ(1−trust)·impact, nea (deps T-13, T-23)
  - T-15 [should, S, wave 2] Change-set export (deps T-23)
  - T-23 [must, M, wave 2] Decisions (3 lanes, batch approve), hash-chained audit log, rescore, Beta update (deps T-22)
  - T-24 [should, M, wave 2] Meters per PT vs GIS clients; reverse flow without a GIS prosumer; outage co-occ (deps T-21, T-41)
  - T-25 [must, S, wave 2] /api/kpis, /api/changes, trust snapshots over time (deps T-23)
  - T-26 [nice, S, wave 3] Explanation sentences RO/EN from templates (deps T-22)
Mocks: NetworkModel fixture implementation from T-00; inline CONTRACTS.md examples until T-04 lands.
### p3 (first: T-03)
  - T-03 [must, S, wave 0] App shell, MapLibre map, streets/satellite basemap switch, renders mock GeoJSON 
  - T-30 [must, M, wave 1] Layers and symbology: distinct icons per node kind, voltage colours, LEA solid / (deps T-03)
  - T-31 [must, M, wave 1] Click → side panel (attributes, TechSpec, trust gauge + band + coverage, evidenc (deps T-30)
  - T-32 [must, S, wave 1] Zone trust heatmap with a grey hatch for no evidence; toggle (deps T-30)
  - T-33 [must, M, wave 2] Review queue (filters zone/kind/lane/confidence), GIS-vs-proposed table, ghost d (deps T-31)
  - T-34 [must, M, wave 2] Dashboard: KPIs, zones by band, discrepancies by kind, source reliability bars w (deps T-31)
  - T-35 [should, S, wave 2] Trace view: path highlight house → PT with distance; candidate list when low tru (deps T-31)
  - T-36 [should, S, wave 3] "Verify" buttons: Street View / satellite deep links; reviewer records "checked  (deps T-31)
  - T-37 [nice, S, wave 3] RO/EN toggle, dark mode, loading/empty states (deps T-34)
Mocks: frontend/public/mock/*.json in the CONTRACTS.md shapes (you write them in T-03); switch to /api per endpoint as it lands.
### p4 (first: T-04)
  - T-04 [must, M, wave 0] "Mini town" fixture in contract format: 1 MV feeder, 3 PTs, ~60 poles, boxes, LE
  - T-40 [must, L, wave 1] Scenario factory: seeded mutations of 7 kinds (move 5–30 m, insert pole 145A, LE (deps T-04, T-00, T-02)
  - T-41 [must, M, wave 1] Evidence from truth with per-source noise: work orders (Romanian text), ATR/PIF  (deps T-40, T-02)
  - T-42 [should, M, wave 2] `make eval`: precision/recall per kind, trust separation (AUC mutated vs clean), (deps T-41, T-21)
  - T-43 [should, M, wave 2] Gemini parser (structured JSON, Romanian prompt) → Observations with q_e and sni (deps T-41, T-02)
  - T-44 [should, M, wave 2] `/field` PWA: geolocate, nearest assets, my tasks, trace + navigate, photo repor (deps T-03)
  - T-45 [nice, M, wave 3] OSM Overpass power features + Mapillary utility-pole detections for the bbox → O (deps T-20)
  - T-46 [nice, S, wave 3] Field photo → Gemini vision → attribute observations (deps T-43, T-44)
Mocks: NetworkModel from T-00 over your own fixture; Source/Observation from T-02 (CONTRACTS.md examples until then).
### p5 (first: V-1)
  - V-1 [must, S, wave 0] Playwright skeleton of the demo script against mocks
  - V-2 [must, S, wave 2] integrate/verify wave 1 + clean-clone smoke from p5 clone (deps T-10, T-11, T-12, T-20, T-21, T-22, T-30, T-31, T-32, T-40, T-41)
  - V-3 [must, S, wave 3] integrate/verify wave 2 + clean-clone smoke from p5 clone (deps T-23, T-25, T-17, T-33, T-34)
  - V-4 [must, S, wave 3] Final demo path + clean-clone smoke from p5 clone + offline rehearsal, docker image pre-pulled (deps V-3)
Mocks: V-1 runs against p3's mock-backed UI; later waves against `make demo` from a clean clone.

## Waves with clock times (Europe/Bucharest)
| wave | from | to | goal |
|---|---|---|---|
| 0 skeleton, contracts, mocks | Sat 20:00 | Sat 23:00 | `make dev`; mocks; fixture town; V-1; I-1 |
| go/no-go real sample | Sat 23:00 | | p1 logs: real / real + fixture overlay / fixture town |
| walking skeleton | | Sun 00:00 | fixture town on the map, fake trust colours, `make demo` |
| 1 parallel core | Sat 23:00 | Sun 10:00 | ingest, graph+zones, network API, lake, match, trust, map layers, panels, heatmap, scenarios, generators (agents continuous overnight) |
| 2 integration + SHOULD | Sun 10:00 | Sun 22:00 | review loop, KPIs, dashboard, demo-data, trace, fieldwork, export, eval, LLM parser, /field; V-2/I-2 |
| 3 polish + NICE | Sun 22:00 | Mon 06:00 | verify buttons, NICE items; V-3/I-3, then V-4/I-4 |
| buffer | Mon 06:00 | Mon 08:00 | fixes from V-3/V-4 |
| FREEZE | Mon 08:00 | Mon 10:30 | only must tasks, fixes, README, demo script |
| DEMO PREP | Mon 10:30 | Mon 12:00 | clean-clone demo, rehearse twice, fallback video |
Night: before sleeping `python3 tools/team.py mode continuous --all --until 2026-11-15T08:00+02:00` and say night-shift; morning: `python3 tools/team.py morning`.

## Contracts
docs/CONTRACTS.md: Network (Node, Edge, Client, TechSpec, Zone), NetworkModel protocol (p1), Evidence (Source, Observation, Discrepancy, Decision, AssetTrust), TrustProvider and SourceAdapter protocols (p2), the HTTP API table with mocks, and file artifacts. Change = edit + `team.py say --to all`.

## Risks and the task that retires each
| risk | task |
|---|---|
| sample unknown / unusable | T-01 + go/no-go Sat 23:00 |
| no topology | T-11 snapping + report |
| graph loaders diverge | T-00 NetworkModel |
| shapes disagree | CONTRACTS.md + V-1 |
| tiny demo deltas | T-22 pinned delta test, demo script wording |
| circular eval | T-40/T-42 hidden true reliabilities |
| Postgres container missing / offline | T-20 docker-compose + `make db`; image pre-pulled; eval uses database `gridtrust_eval`; V-4 offline rehearsal |
| Gemini quota | T-43 cache + replay |
| demo breaks | T-17, V-2..V-4 clean-clone smoke, I-4 video |
| data leak | T-00 .gitignore, geo-qa |

## ENV (everyone)
```bash
cp .env.example .env          # .env is gitignored, never commit it
# set GEMINI_API_KEY=<your own free AI Studio key> (limits are per project: one key per person)
# optional MAPILLARY_TOKEN=<free token>
# LLM_MODE=replay works with no key (the demo always uses replay)
```

## DATA (everyone who runs the real sample)
Put the PPC sample from the team drive in `data/raw/ppc_sample/`. It is gitignored. Never `git add` it, never paste real client codes into fixtures, tests, issues or screenshots. Check: `git ls-files data/raw` prints nothing.

## Start here (one block per agent)
### Start here: p1 (H1, Claude Code)
```bash
git clone git@github.com:ioanstefan2020/AI.Pls.Cook.git
cd AI.Pls.Cook
git switch dev            # all work happens on dev, never on main
python3 tools/team.py preflight
claude                 # accept the trust dialog the first time
/team-build            # answer: I am p1
```

The planner (H1) also starts p1 in a NEW session (all state is in the repo).
### Start here: p2 (H2, Claude Code)
```bash
git clone git@github.com:ioanstefan2020/AI.Pls.Cook.git
cd AI.Pls.Cook
git switch dev            # all work happens on dev, never on main
python3 tools/team.py preflight
claude                 # accept the trust dialog the first time
/team-build            # answer: I am p2
```

### Start here: p3 (H3, agy)
```bash
git clone git@github.com:ioanstefan2020/AI.Pls.Cook.git
cd AI.Pls.Cook
git switch dev            # all work happens on dev, never on main
python3 tools/team.py preflight
python3 tools/agy_allow.py --apply   # backs up your agy settings first
# restart agy, open this folder, then say:
team-build             # answer: I am p3
```

### Start here: p4 (H4, agy)
```bash
git clone git@github.com:ioanstefan2020/AI.Pls.Cook.git
cd AI.Pls.Cook
git switch dev            # all work happens on dev, never on main
python3 tools/team.py preflight
python3 tools/agy_allow.py --apply   # backs up your agy settings first
# restart agy, open this folder, then say:
team-build             # answer: I am p4
```

### Start here: p5 (H2, agy)
```bash
cd AI.Pls.Cook                       # your main clone
python3 tools/team.py clone-as p5  # makes a second clone for p5 (identity, hook, port)
cd <the folder it prints>
git switch dev            # all work happens on dev, never on main
python3 tools/team.py preflight
python3 tools/agy_allow.py --apply   # backs up your agy settings first
# restart agy, open this folder, then say:
team-build             # answer: I am p5
```

Modes: interactive by default (stops only for a QUESTION); say "continuous" to queue questions and keep going; "interactive" to get the queued questions; "pause" to stop the loop. agy only, optional: `python3 tools/keepalive.py --wait-answer` restarts an agent that ends its turn.
