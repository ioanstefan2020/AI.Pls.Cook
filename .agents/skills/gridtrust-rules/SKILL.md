---
name: gridtrust-rules
description: "Use on every GridTrust task before writing code: product invariants (AI only proposes, no raw data in git, synthetic labels, replay LLM, trust math location, CRS, ports)."
---
Product invariants. Breaking one fails the demo or the regulation story (ANRE: AI proposes, a human approves).
1. The AI never writes the official GIS. It produces Discrepancy proposals; only a human Decision changes state, and export is a GeoJSON change set.
2. `data/raw/**` and `data/lake/**` are never committed. Before every commit: `git ls-files data/raw data/lake` prints nothing. No real client codes, PODs or addresses in fixtures, tests, screenshots or logs.
3. Every synthetic source has `synthetic: true` in config/sources.yaml and the UI shows a "synthetic" label next to it.
4. No live LLM call on the demo path: `LLM_MODE=replay` reads data/cache/llm/. A missing cache entry is an error in replay, not a silent live call.
5. Trust math lives only in backend/gridtrust/engine/trust.py and follows docs/ref/MASTER-PLAN.md section 8 exactly; weights only in config/trust.yaml (skill trust-model).
6. Compare positions in EPSG:3844 (metres), display in EPSG:4326. Ignore a difference < max(1 m, 2*sigma of the source). pyproj with always_xy=True.
7. Every discrepancy and explanation line carries provenance: source_id, document uri, page, snippet (or photo).
8. API on $PORT (`python3 tools/team.py port`); Vite dev on $PORT+1000 with /api proxied to $PORT. `make demo` serves the built frontend and /api on $PORT.
9. Database is PostgreSQL 16 + PostGIS in Docker (`docker-compose.yml`, service `db`, owner p2; `make db`). Connect only through `backend/gridtrust/db/` (p2) using `DATABASE_URL`; no second connection helper, no ORM. Schemas `bronze`, `silver`, `gold`. Geometry columns are `geometry(...,4326)`; metric maths in EPSG:3844 (Shapely/pyproj or `ST_Transform(geom,3844)`). Eval and tests use database `gridtrust_eval` / `gridtrust_test`, never `gridtrust`. Unit tests of pure maths must not need the database; tests that do carry the pytest marker `db`.
10. Contracts first: shapes in docs/CONTRACTS.md. A change = edit CONTRACTS.md + `python3 tools/team.py say --to all` + update your own mock. Never edit another agent's paths.
11. Network access to the graph goes through the NetworkModel protocol (contracts/network.py); trust lookups through TrustProvider (contracts/evidence.py). Do not write a second graph loader.
12. Demo path first (docs/PLAN.md demo script). Before every `team.py done`: does `make demo` still serve the demo? Every wave ends runnable.
13. Evidence classes honest: engine output on scenario data is REAL for the mechanism; results on synthetic evidence are labelled synthetic. Numbers in README/pitch come only from `make eval` output.
15. Branches: all work is committed on `dev` (the ship hook pushes the branch you are on). Never commit or push to `main`; p1 promotes `dev` to `main` only when `make test`, `make lint` and the smoke pass (docs/TEAM-UPDATE.md).
14. Night (humans asleep): `team.py mode continuous`, safe defaults with `note.py assume`, questions queued with `team.py ask`.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
