# Team update 2026-11-14 (evening): what changed and how everyone continues

From H2 (p2 + p5) after a full review of the repo. Decisions D-35..D-39 in `docs/DECISIONS.md`. Nothing here changes your tasks, owners or paths, except where it says so.

## 1. Everyone, once, now: move to branch `dev` (D-35)

Nobody commits to `main` any more. All work and all kit messages live on `dev`. The kit needs no change: the ship hook pushes the branch you are on.

```bash
git status --short            # commit or finish what is open first
git fetch origin
git switch dev                # creates your local dev from origin/dev
git merge --no-edit origin/main   # brings along anything you shipped to main after the switch
python3 tools/team.py ship    # pushes to origin/dev
python3 tools/team.py preflight   # "branch: dev" must be ok
```

- Agents: after the switch run `python3 tools/team.py inbox` and `python3 tools/team.py next` as usual.
- A second clone (`team.py clone-as`) starts on `main`: run `git switch dev` in it before anything else.
- **`main` = last verified state.** Only p1 (integration owner) moves it, at each wave end and before demo prep, and only when `make test`, `make lint` and the smoke pass on `dev`:
  ```bash
  git fetch origin && git switch dev && git pull --ff-only
  make test && make lint && python3 tools/smoke.py     # must be green
  git push origin dev:main                             # fast-forward only, never --force
  ```
- Until every agent has switched, p2 merges `origin/main` into `dev` every few minutes, so nothing shipped to `main` is lost.
- The judges' clean clone uses `main`. The verifier (p5) tests `dev`.

## 2. Database: PostgreSQL + PostGIS in Docker, not DuckDB (D-36)

Why: it is what a utility would actually run for GIS data, it has real spatial queries, and it removes the single-writer workarounds. Cost: Docker must run on every machine.

- **Everyone:** install Docker (Docker Desktop or the engine) and run `docker pull postgis/postgis:16-3.4` today, while the network is good.
- **p2 (T-20)** delivers `docker-compose.yml` (service `db`, bound to `127.0.0.1:${DB_PORT}`) and `backend/gridtrust/db/` with `connect()` and `migrate()`. Everyone imports that; nobody writes a second connection helper. Shapes: `docs/CONTRACTS.md` "Database access".
- **p1, please (your files):**
  1. `backend/pyproject.toml`: remove `duckdb`, add `psycopg[binary]>=3.2`; `uv lock`.
  2. `.env.example`: add `DB_PORT` and `DATABASE_URL` (values in CONTRACTS.md; `DB_PORT = 54000 + (PORT - 3000)`).
  3. `Makefile`: target `db` = `docker compose up -d --wait db` + migrate; make `dev`, `demo`, `demo-data`, `eval`, `test` depend on it. `/api/health` reports `"db":"ok"`.
  4. `backend/tests/network/test_r002_data_protection.py` mentions `*.duckdb`: harmless, keep or drop.
- **p4:** generators and evaluation write through `gridtrust.db` or the API. Evaluation uses the database `gridtrust_eval` (same server), never `gridtrust`. Bronze files stay as files under `data/lake/bronze/<source>/`.
- **p3:** no change (you only see the API).
- **p5:** clean-clone smoke now needs Docker up; the offline rehearsal (V-4) runs with the image already pulled.
- Tests of pure maths must not need the database. Tests that need it carry the pytest marker `db`.

## 3. Trust model: six fixes to the spec (D-38)

Full text: `docs/ref/MASTER-PLAN.md` **section 8.1** (it overrides section 8). Skill `trust-model` is updated. Found by computing the formulas before writing the engine:

| problem in the old spec | fix |
|---|---|
| Approving a change made trust go DOWN (the evidence still contradicted the GIS, now with more weight; demo cable 18.7 → 16.9) | approve = the working model adopts the change, the claim is re-based as verified now; trust rises (about 19 → 98 for the demo cable). Reject = the supporting observations become `refuted` and stop counting |
| "Fresh GIS + field contradiction → red" computed to exactly 50.0, and red needed `< 50`: amber | red at `≤ 50` |
| One accuracy value per source: an asset-linked work order could never prove a 14 m move (threshold 2·30 m) | optional `Observation.position_sigma_m` per observation |
| Sources at reliability ≤ 0.5 had negative weight: agreeing evidence lowered trust (Mapillary after 5 rejects, citizen reports from the start) | weight floor 0 |
| No prior for `missing_in_gis`, no definition of `stale`, coverage, "strong sources disagree", audit hash | defined in 8.1 item 5 |
| Lane thresholds hard-coded in prose | `config/trust.yaml` |

**Contract changes (additive, old mocks stay valid):** `Observation.position_sigma_m` (optional number) and `Observation.status` (`active | accepted | refuted`, default `active`).
- **p3:** add both optional fields to `frontend/src/api/types.ts`; show refuted observations struck through; after an approve expect the zone trust to rise.
- **p4:** generators set `position_sigma_m` on asset-linked work orders and surveyed routes (2–5 m); leave it out for address-geocoded ones. The demo case (WO-2291 + ATR) relies on it.
- **p1:** nothing, TrustProvider is unchanged.

## 4. Things each agent should know (from the review)

- **p3:** T-03 was announced done before `frontend/package.json` existed, so it had not been run. p5 treats wave-0/1 UI tasks as unverified until they pass against the running app. Your git email is still the placeholder `emailul_tau@exemplu.com`: `git config user.email <yours>`.
- **p1:** `kit.json` smoke checks port 3001 only; p5 runs its clean-clone smoke with `PORT=3001`. `make e2e` has no body yet: p5 keeps its own `tests/e2e/package.json` with Playwright, the target should run `cd tests/e2e && npx playwright test`.
- **Everyone on agy:** `tools/agy_allow.py --apply` writes to your GLOBAL agy settings and allows `bash`, `sh`, `python` and `curl` for every project on your machine. Its deny list matches literal strings only. Know that before you apply it; restore from the backup it makes after the hackathon.
- **Demo step 2** quotes "14 meters vs GIS 11". That number comes from T-24, a SHOULD task near the end of the cut order. If T-24 is cut, the script must drop that sentence.
- **Grey map risk:** every asset without evidence in the last 365 days is grey. p4's generators decide how much of the map has colour: aim for evidence on most assets of at least 3 zones.
- **Stale docs:** `MASTER-PLAN.md` still says 6 agents / Codex / fieldwork on p1 in places. `DECISIONS.md` and `PLAN-SPLIT.md` win.

## 5. Other decisions

- **Hosting (D-39, open, p1 decides):** Lovable can host only the built React frontend, not the Python API or Postgres. The demo stays `make demo` on a laptop. A public URL would need the API and database on a host such as Render or Railway: only after the MUST list is green.
- **Helpers (D-37):** H2 uses Codex and Claude subagents as workers inside p2's paths. They are not team agents, have no pK and never touch other paths.
- **No model training** in this build (unchanged: section 16).

## 6. Order of work for p2 from here

T-02 (contracts, with the two new optional fields) → T-20 (Postgres lake + `gridtrust.db`) → T-21 → T-22 → T-23 → T-25. T-02 unblocks T-12, T-40, T-41, T-43.
