# KICKOFF PROMPT: GridTrust (agent-kit v2.0 hackathon profile)

**How to use:** this file lives at `docs/ref/KICKOFF-PROMPT.md` in the new project. In the planner's tool (H1, Claude Code), run `/kickoff` and then send this one message:

```
Follow docs/ref/KICKOFF-PROMPT.md for this kickoff. It refines the kit's tailoring steps for this project; the kit's hard rules and tools still apply. Start with Phase 0.
```

---

## For the orchestrator: what this kickoff must do

You are tailoring agent-kit v2.0 (hackathon profile) for **GridTrust**, PPC Challenge 2. The humans already did the product research and the devil's-advocate pass. Your job is to **turn the spec into the kit's artifacts without re-deciding it**, ask only the OPEN questions, and leave a repository that 4 humans and 6 agents can clone and build from.

### Read first, in this order (all in `docs/ref/`)
1. `MASTER-PLAN.md`: **the spec.** Section 3 = locked decisions D1–D14. Section 11 = the task list. Sections 7–9 = contracts, trust math, API.
2. `MENTOR-NOTES.md`: what PPC mentors said. It wins over the research doc where they differ.
3. `DOMAIN.md`: Romanian grid vocabulary, the asset hierarchy, coordinate systems, symbology.
4. `RESEARCH-NOTES.md`: verified facts and open items, with sources.
5. `research-blueprint.md`: the long research doc (background; read sections on demand).

### Changes to the kit's tailoring steps (TAILOR/00-TAILOR-PROMPT.md)

**Phase 0:** unchanged.

**Phase 1 (express path):**
1. **Research, scoped.** Do not re-research the product. Send the researcher ONCE to verify the "UNVERIFIED / check at kickoff" items listed in `RESEARCH-NOTES.md` section C. Those are current package versions and APIs: google-genai SDK and the current free-tier Gemini Flash model id, DuckDB spatial extension, MapLibre GL JS, Mapillary API v4 map_features, Overpass, uv. Write the results to `docs/research/domain.md` with sources and dates.
2. Record the brief items, then **record D1–D14 from MASTER-PLAN section 3 as decisions** in ONE call: `python3 tools/note.py decision --many --source human` (one line per decision; D14 marked as an assumption until confirmed).
3. Decision table A–K: fill it from the brief and MASTER-PLAN. Mark ASSUMED only what neither says.
4. **Blocking questions (at most 3, ONE message), only these, and only if they are still unanswered in docs/BRIEF.md:**
   - (a) Confirm the deadline ISO (brief item 6 is assumed: `2026-11-16T12:00+02:00`).
   - (b) The names of H2, H3, H4 (brief item 7), so the split can map p2–p6 to people.
   - (c) The GitHub repo URL (brief item 9), if it is still "?".
   Anything else: take the MASTER-PLAN answer and log it with `note.py assume`.
5. Run devils-advocate ONCE, giving it MASTER-PLAN section 4 as "already handled". Show only **new** objections that would change a decision. Then ask for LOCK.

**Phase 2:** unchanged (`note.py lock`, continue in the same session).

**Phase 3 (plan artifacts):**
- `docs/PLAN.md`: goal, non-goals (MASTER-PLAN section 16), the demo script (section 12), acceptance checks as commands, architecture in ≤ 20 lines (section 6), top risks (section 14). `docs/DEMO.md`: time-boxed schedule with clock times from now to the freeze. `docs/BACKLOG.md`: mirrors section 11.
- **Ledger:** add EXACTLY the 44 lines below in ONE `python3 tools/ledger.py add-many <<'EOF' ... EOF` call. They get ids R-001..R-044 in order, which match the `reqs` column in MASTER-PLAN section 11. Then `python3 tools/ledger.py trace` must show zero unmapped.
- **AGENTS.md:** the `# Project` section is at most 6 short lines (the file is already near its 4,500-byte limit): what GridTrust is in one line, "spec: docs/ref/MASTER-PLAN.md", "domain: skill gis-domain", "product rules: skill gridtrust-rules". `# Commands`: write `make dev`, `make test`, `make lint`, `make demo-data && make demo`, each marked `(lands with T-00, verify after)`. They cannot be run yet, so do not claim they were verified. If the file goes over budget, shorten your own Project text, never the hard rules.
- **`.gitignore`** gets these lines (commit before any data exists): `data/raw/`, `data/lake/`, `.env`, `*.duckdb`, `frontend/dist/`, `node_modules/`, `.venv/`.
- **Library:** `python3 tools/lib.py enable security-review`, `enable design-review`, `enable wiring-audit`, `enable agent-forge`, `enable security-auditor`.
- **MCP** (`.kit/mcp-servers.json`): keep `context7` enabled; set `playwright` `"enabled": true` (the verifier p6 clicks through the demo). Check current docs before changing anything else.
- **`.kit/tools-map.json` → `opencode.bash_allow`:** add `uv`, `uv run *`, `make *`, `npm *`, `npx *`, `pytest *`, `ruff *`, `curl *`, `python3 -m *` (gen.py turns these into OpenCode and Claude Code permissions).
- **kit.json:** `max_parallel: 3`; `hackathon.deadline` = the confirmed ISO; `hackathon.freeze_before_min: 240`; `hackathon.demo_prep_min: 90`; `commands.test: "make test"`; `commands.lint: "make lint"`; `commands.e2e: "make e2e"`; `wiring.entrypoints: ["backend/gridtrust/main.py", "frontend/src/main.tsx"]`. Smoke: `cmd: "make demo"`, `ready_urls: ["http://127.0.0.1:${PORT}/api/health"]`. If smoke cannot take `${PORT}`, use `http://127.0.0.1:3001/api/health` and note that T-00 must confirm it.
- **Project skills (skill-forge).** Create these 6, each description under 200 characters, bodies lean (rules, gotchas, the exact commands; no generic knowledge):
  1. `gridtrust-rules`: the product invariants every agent obeys. The AI never writes the official GIS, it only proposes. `data/raw/**` is never committed. Every synthetic source has `synthetic: true` and the UI labels it. No live LLM call on the demo path (`LLM_MODE=replay`). Trust math lives only in `backend/gridtrust/engine/trust.py` and follows MASTER-PLAN section 8 exactly. Compare positions in EPSG:3844 and display in EPSG:4326; ignore differences < 1 m or < 2σ of the source. Every discrepancy carries provenance (source, document, page, snippet). The API is on `$PORT`; Vite dev is on `$PORT+1000` with `/api` proxied.
  2. `gis-domain`: condensed from `docs/ref/DOMAIN.md`: the asset hierarchy substation → MV → transformer post / pole transformer → LV (LEA/LES) → poles / distribution boxes / branch boxes → service drop → client (consumer/prosumer/producer). Romanian terms ↔ contract `kind` values. PT code masks, pole numbering (145 → 145A). TechSpec keyed by code. CRS handling with pyproj (`always_xy=True`). Symbology table.
  3. `trust-model`: the section 8 formulas, default priors table, invariants as test cases (fresh GIS + one field contradiction → red; no evidence → grey; lineage counted once; desk m=0.5, field m=1.0; σ rule for "moved"). How to change a weight: `config/trust.yaml` only.
  4. `evidence-adapter`: how to add a data source (one `SourceAdapter` file in `backend/gridtrust/sources/`, one `config/sources.yaml` entry with prior, half-life, σ, lineage rule, synthetic flag, plus a test that loads a fixture and checks the Observation contract).
  5. `scenario-factory`: the 7 mutation kinds, seeds, the ground-truth file format, per-source noise knobs, and how `make eval` scores (precision/recall per kind, trust AUC). It must never read the ground truth inside engine code.
  6. `map-ui`: MapLibre conventions. One source per layer; distinct icons per node kind; voltage colours (HV purple, MV red, LV blue); LEA solid, LES dashed; width by section; trust bands green/amber/red plus grey hatch; ghost diff = proposed geometry dashed and pulsing over GIS solid; the click → side panel pattern; mobile breakpoints for `/field`.
- **Project agent (agent-forge):** `geo-qa`, a read-only subagent that may run commands. It checks every M/L change touching ingest, network, engine or sources: CRS sanity (a known point lands inside Romania; EPSG:3844 ↔ 4326 round-trip < 0.01 m), geometry validity (`shapely.is_valid`), topology report (orphans, dangles), contract conformance (Pydantic round-trip on fixtures), and that no `data/raw` path is tracked by git. It returns severity-ranked findings. Source in `.kit/agents-src/geo-qa.md`.
- Then `python3 tools/gen.py` and `python3 tools/check.py` until there is no FAIL.

**Phase 4 (team-plan):** the answers to team-plan's questions are given here; do not ask them again.
- Humans: 4. Agents: H1 runs 2, H2 runs 2, H3 runs 1, H4 runs 1, so N = 6. Second agents are **helpers**: p5 = H1's second agent, **Codex**, role **integrator**; p6 = H2's second agent, **agy**, role **verifier**.
- `python3 tools/team.py init --people 6 --integration p1 --demo p1`, then:
  - `team.py set p1 --human <H1> --tool claude`
  - `team.py set p2 --human <H2> --tool claude`
  - `team.py set p3 --human <H3> --tool agy`
  - `team.py set p4 --human <H4> --tool agy`
  - `team.py set p5 --human <H1> --tool codex --role integrator`
  - `team.py set p6 --human <H2> --tool agy --role verifier`
- Builder paths (`team.py assign`), test folders included:
  - p1: `.env.example,backend/pyproject.toml,backend/uv.lock,backend/.python-version,backend/gridtrust/main.py,backend/gridtrust/api/__init__.py,backend/gridtrust/contracts/network.py,backend/gridtrust/ingest/**,backend/gridtrust/network/**,backend/gridtrust/api/network/**,backend/gridtrust/fieldwork/**,backend/gridtrust/demo.py,backend/tests/ingest/**,backend/tests/network/**,backend/tests/api_network/**,backend/tests/fieldwork/**,config/sample_mapping.yaml,Makefile,frontend/package.json,frontend/package-lock.json,frontend/vite.config.ts,frontend/tsconfig*.json,frontend/index.html,docs/research/sample-profile.md`
  - p2: `backend/gridtrust/contracts/evidence.py,backend/gridtrust/lake/**,backend/gridtrust/engine/**,backend/gridtrust/api/engine/**,backend/tests/lake/**,backend/tests/engine/**,backend/tests/api_engine/**,config/sources.yaml,config/trust.yaml`
  - p3: `frontend/src/app/**,frontend/src/map/**,frontend/src/panels/**,frontend/src/review/**,frontend/src/dashboard/**,frontend/src/api/**,frontend/src/main.tsx,frontend/public/mock/**`. Frontend tests live next to the code inside each owned folder (`*.test.tsx`), so p4's `frontend/src/field/**` never overlaps. p4 imports p3's map components read-only.
  - p4: `backend/gridtrust/sources/**,backend/gridtrust/scenarios/**,backend/gridtrust/evaluation/**,backend/tests/sources/**,backend/tests/scenarios/**,backend/tests/evaluation/**,config/scenarios.yaml,data/fixtures/**,data/cache/llm/**,frontend/src/field/**`
  - Shared (docs): `docs/**` stays shared as the kit sets it. `docs/CONTRACTS.md` changes are announced with `team.py say --to all`.
- `docs/CONTRACTS.md` FIRST: the shapes in MASTER-PLAN sections 7 and 9, each with producer, consumer, exact JSON shape, one example, and the mock to use until the real part lands (p3 uses `frontend/public/mock/*.json`; everyone uses the p4 fixture `data/fixtures/mini/` once T-04 lands, and the inline examples in CONTRACTS.md until then).
- `.kit/tasks.json`: start from **`docs/ref/tasks.json`** (generated from MASTER-PLAN section 11 and already run through `team.py plan-check`: OK with the paths above; copy it to `.kit/tasks.json` and adjust only if a LOCKed change requires it). It holds **exactly the tasks in MASTER-PLAN section 11** (ids, owner, deps, paths, size, wave, priority, req). Helper tasks: `I-1` (wave 0), `I-2` (deps: the wave-1 must tasks), `I-3` (deps: the wave-2 must tasks), `I-4` "final demo rehearsal + fallback video + pitch" (deps: I-3), all owner p5 with `"skill":"integrator"`. `V-1` (wave 0), `V-2`, `V-3`, `V-4` with the same dependency pattern, owner p6 with `"skill":"verifier"`. Mirror them in docs/BACKLOG.md.
- `team.py plan-check` until OK. Read each WARN (2 agents per human for H1 and H2 is intended).
- `docs/PLAN-SPLIT.md` as team-plan says, with **clock times** computed from the confirmed deadline. Include these "Start here" blocks: p1 Claude Code (`claude`, `/team-build`); p2 Claude Code; p3 and p4 agy (`python3 tools/agy_allow.py --apply`, restart agy, `team-build`); p5 Codex in a second clone on H1's machine (`python3 tools/team.py clone-as p5`, `cd` into it, `codex`, `$team-build`; Codex has no named subagents and does qa/review itself); p6 agy in a second clone on H2's machine (`clone-as p6`). Add an "ENV" block: copy `.env.example` to `.env`, set `GEMINI_API_KEY` (own free AI Studio key), optionally `MAPILLARY_TOKEN`; `LLM_MODE=replay` works with no key. Add a "DATA" block: put the PPC sample in `data/raw/ppc_sample/` from the team drive; never `git add` it.
- Show the split table and ask the ONE team-plan question ("Is this split OK, or what do you change?").

**Phase 5:** as in the kit. Also list under UNVERIFIED: whether `ledger.py verify` can run before code exists (it cannot; that is expected), the agy tool names on each machine, and Codex team-mode behaviour (not proven by the kit).

### Rules for every build agent, valid all event (put them in skill `gridtrust-rules`; listed here so the orchestrator checks them)
1. **Walking skeleton by H+4:** the fixture town on the map, with fake trust colours, served by `make demo`. Every wave ends runnable.
2. **Contracts before code.** A contract change means CONTRACTS.md + `say --to all` + updating your own mock. Never edit another agent's paths.
3. **Demo path first** (MASTER-PLAN section 12). Before every `done`, check: does the demo still run?
4. **Evidence classes are honest.** Engine output on the scenario data is REAL for the mechanism. Results on synthetic evidence are labelled as such. Numbers in the README/pitch come only from `make eval` output.
5. **Real PPC data:** load it from `data/raw/` and never commit it. Never put real client codes in fixtures, tests or screenshots.
6. **At night** (humans asleep): `mode continuous`, safe defaults logged with `note.py assume`, questions queued.

---

## Ledger lines (ONE add-many call, in this order → R-001..R-044)

```
Repo skeleton runs with one command: make dev starts API and frontend; make test and make lint run; /api/health answers on $PORT | MASTER-PLAN D3 D4 | T-00 | skeleton,health,make
Real data and secrets protected: data/raw, data/lake and .env are gitignored; no real client code in fixtures | MASTER-PLAN D11 | T-00 | gitignore,secrets,raw
PPC sample profiled: layers, CRS, fields, null rates, id and date fields documented, field mapping YAML proposed | MENTOR-NOTES sample | T-01,T-10 | profile,mapping,crs
Sample ingested into the network model with all asset kinds (substation, transformer post, pole transformer, pole, distribution box, branch box, switch, client; LEA, LES, service drop; consumer, prosumer, producer) and TechSpec by code | MENTOR-NOTES grid model | T-10 | ingest,kinds,techspec
Topology graph built (explicit or snapped) with a validation report of orphans, dangles and loops | MASTER-PLAN 6 | T-11 | topology,graph,snap
Zones are transformer service areas with polygons, client counts, trust and weakest asset | MENTOR-NOTES zone | T-11 | zone,service_area
Network API returns layers as GeoJSON, asset detail with attributes and TechSpec, zones | MASTER-PLAN 9 | T-12 | api,network,assets
Search by asset id, code, POD or address returns assets and the map flies to them | MENTOR-NOTES search | T-12,T-31 | search
make demo-data builds the full demo state from the real sample (fixture fallback) and make demo serves it on $PORT | BRIEF 2 | T-17 | demo,demo-data
Evidence contracts and source registry with priors, half-life, sigma, lineage and synthetic flag | MASTER-PLAN 7.2 | T-02 | contracts,evidence,source
Evidence lake with bronze, silver, gold layers in DuckDB; POST /api/observations stores observations | MASTER-PLAN D5 | T-20 | lake,duckdb,observations
Matcher links observations to assets by id, then spatial within source sigma, then topology; ambiguous matches go to review | MASTER-PLAN 4 A3 | T-21 | match,crosswalk,spatial
Discrepancies detected of kinds missing_in_gis, ghost_in_gis, moved, attribute_mismatch, connectivity_mismatch, stale; moves under 1 m ignored | MENTOR-NOTES 1m | T-21 | discrepancy,moved,ghost
Trust per asset follows MASTER-PLAN section 8 exactly (prior, log-odds fusion, decay, lineage dedup, bands) | MASTER-PLAN 8 | T-22 | trust,fusion,logodds
Zone trust aggregates assets by criticality, client connectivity trust propagates as path minimum, grey when no evidence | MASTER-PLAN 8 | T-22 | zone_trust,propagation,coverage
Decisions approve, reject, field_check with three lanes batch, desk, field and batch approve | MASTER-PLAN D9 | T-23 | decision,lane,batch
Decision log is append-only and hash-chained; tampering is detected | MASTER-PLAN 17 | T-23 | audit,hash
Source reliability learned as Beta(alpha,beta) from decisions (desk 0.5, field 1.0) and affected assets are re-scored | MENTOR-NOTES trust feedback | T-23 | reliability,beta,learn
KPIs, change feed and trust-over-time snapshots served by the API | MENTOR-NOTES dashboard | T-25 | kpis,changes
Web app shell with MapLibre map and streets/satellite basemap switch | MASTER-PLAN D4 | T-03 | shell,maplibre,basemap
Distinct symbology per node kind, voltage colours, LEA solid vs LES dashed, width by section, prosumer/producer markers, legend, layer toggles | MENTOR-NOTES symbology | T-30 | symbology,legend,layers
Click any asset opens a panel with attributes, TechSpec, trust gauge, band, coverage, evidence list with snippets or photos, history | MENTOR-NOTES click | T-31 | panel,attributes,evidence
Search bar in the UI | MENTOR-NOTES search | T-31 | searchbar
Zone trust heatmap with grey hatch for no evidence | Challenge rubric 2 | T-32 | heatmap
Review queue UI with filters and GIS-vs-proposed comparison and approve, reject, field-check actions that re-colour live | Challenge rubric 1 | T-33 | review,queue
Ghost diff shows the proposed geometry dashed over the GIS geometry on the map | MASTER-PLAN 5 | T-33 | ghost,diff
Dashboard with KPIs, zones by band, discrepancies by kind, source reliability with interval, change feed, trust over time | MENTOR-NOTES dashboard | T-34 | dashboard
Mini town fixture in contract format committed for tests and fallback demo | BRIEF 10 | T-04 | fixture,mini
Scenario factory applies seeded mutations of 7 kinds to the network and writes ground truth | MASTER-PLAN D10 | T-40 | scenario,mutation,ground_truth
Evidence generators produce work orders (Romanian text), ATR/PIF, smart meters, field reports, Mapillary-like detections and citizen reports from truth with per-source noise, flagged synthetic | MASTER-PLAN D10 | T-41 | generator,noise,synthetic
make eval reports precision and recall per discrepancy kind, trust AUC, learned vs default reliability | MASTER-PLAN D10 | T-42 | eval,precision,recall
Smart-meter analytics: meters per PT vs GIS clients, reverse flow without GIS prosumer, outage co-occurrence infers parent and flags connectivity | MENTOR-NOTES outages | T-24 | meters,outage,reverse_flow
Trace from a client to its connected transformer post with path, length and path trust; low trust gives top-3 candidate posts with reasons and a navigation link | MENTOR-NOTES nearest transformer | T-13,T-35 | trace,transformer,candidates
Field-check tasks grouped by transformer post with priority and visit order | MENTOR-NOTES send to X Y Z | T-14 | fieldwork,visit
Approved changes export as a GeoJSON change set for the existing GIS | Challenge constraint | T-15 | export,changeset
Romanian documents parsed by LLM into observations with confidence and snippet; cached; replay mode needs no key | MASTER-PLAN D7 | T-43 | llm,parser,replay
Field PWA route shows location, tasks, trace and navigation and sends photo reports as observations | MENTOR-NOTES field app | T-44 | field,pwa,photo
Verify buttons open Street View and satellite at the asset and record an imagery check observation | MASTER-PLAN D8 | T-36 | verify,streetview
End-to-end test of the demo script passes against the running app | BRIEF 2 | V-1,V-2,V-3,V-4 | e2e,demo_path
README with verified run commands, demo script, pitch and fallback video ready; clean clone runs | BRIEF 10 | I-1,I-2,I-3,I-4 | readme,pitch,smoke
OSM power features and Mapillary utility-pole detections become observations with licence noted | MASTER-PLAN D8 | T-45 | osm,mapillary
Field photos classified by a vision model into attribute observations | MASTER-PLAN 5 | T-46 | vision,photo
N-1 view shows which zones an alternate path can supply for an MV fault | MENTOR-NOTES N-1 | T-16 | n1,backfeed
Plain-language explanations in Romanian and English, language toggle and dark mode | MASTER-PLAN 5 | T-26,T-37 | explain,i18n
```

---

## Definition of done for this kickoff session
- `python3 tools/check.py` has no FAIL; the 6 project skills and the `geo-qa` agent exist in every tool's generated files.
- 44 ledger requirements, `ledger.py trace` shows zero unmapped; `team.py plan-check` OK.
- `docs/CONTRACTS.md`, `docs/PLAN.md`, `docs/BACKLOG.md`, `docs/DEMO.md`, `docs/PLAN-SPLIT.md` (with clock times and 6 Start-here blocks), `.kit/tasks.json`, `.kit/team.json` committed as "chore: tailor kit for GridTrust".
- The final message gives the push / preflight / teammate steps from the kit, plus: "H1 also starts p5 in Codex via `team.py clone-as p5`; H2 starts p6 in agy via `team.py clone-as p6`."
