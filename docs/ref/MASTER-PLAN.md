# GridTrust: master plan (PPC Challenge 2, 48-hour build)

> One sentence: **GridTrust cross-references the PPC GIS against every other data source (connection files, work orders, smart meters, street-level imagery, field crews), says how much each asset and each transformer zone can be trusted and why, proposes the corrections, and learns which sources to believe from the GIS team's approve/reject decisions.**
>
> This file is the spec. The kit's kickoff reads it as `docs/ref/MASTER-PLAN.md`. Section 3 holds the locked decisions. Items marked **OPEN** are the only things the kickoff may still ask about.

> **AMENDED 2026-11-14 (docs/DECISIONS.md D-35..D-39 win over this file):** 5 agents, not 6 (D-23); fieldwork and export belong to p2 (D-31); the database is **PostgreSQL + PostGIS**, not DuckDB (D-36: read D3, D5 and every "DuckDB" below as Postgres); all work on branch `dev` (D-35); trust maths as amended in **section 8.1**. How to continue: `docs/TEAM-UPDATE.md`.

---

## 0. Reading order
1. Problem and what the judges score (section 1)
2. What the mentors said, which overrides the research doc (section 2)
3. Locked decisions (section 3)
4. Devil's advocate: what is wrong with our own idea and how we handle it (section 4)
5. Features ranked by value ÷ effort (section 5)
6. Architecture, data model, trust model, APIs (sections 6–9)
7. Team split, tasks, waves, clock (sections 10–11)
8. Demo script, pitch, evaluation proof (sections 12–13)
9. Risks, mentor questions, non-goals (sections 14–16)

---

## 1. Problem and scoring

**Challenge 2 sheet (quoted in the research doc):** *"The grid changes every day on the ground, but the digital model everyone relies on falls behind, and nobody sees the gap until a decision goes wrong."*

Two hard constraints:
- It must **work alongside the existing GIS**: no rip-and-replace. We are a sidecar that reads GIS exports and writes proposed change sets back.
- It must **respect distribution regulation** (ANRE): AI never overwrites the official asset register by itself. *The AI proposes, a human decides*, with an audit trail and the source document attached.

The two deliverables the judges check. A prototype missing either one loses half the score:
1. **A working mechanism that identifies field changes for updating the model.**
2. **A visible, clearly communicated confidence level for network sections that haven't been verified recently.**

Everything in the MUST list maps to one of these two. Everything else is a bonus.

---

## 2. What the mentors told us (this overrides the research doc)

Consolidated from the 14.11 notes; the full text is in `docs/ref/MENTOR-NOTES.md`:
- **A zone runs from transformer to transformer** (transformer service area). A big street like Iuliu Maniu has 4 zones; a village may have 1. Trust is reported **per zone** and per asset. **Search by location or ID** is required.
- **7 GIS people cover 12 counties.** Checking Bucharest by hand would take about a year. Sending 300 electricians is not efficient. *Use satellite / Google Maps style inputs to decide where to look.* GridTrust is a **support tool for the GIS team**, not a replacement.
- The GIS team works zone by zone (e.g. "today Sector 4"): it receives all data, compares it with reality and sees the differences. Each difference is **either validated automatically by AI or a person is sent to look**. In both cases the map gets updated.
- Inputs we have access to: **connection documents (racordări, with coordinates, an address, chains of segment points, or plain text), smart meter data, the GIS map, Google Maps, satellite (Airbus mentioned), people who report problems, and electricians' physical checks.** Overlay everything: top-down satellite, street-side imagery, the schema, field-verified facts.
- **Ignore changes under 1 m. Fix the big things.**
- Connection and investment data is *certain* but covers only **~30%** of changes. There is a 30-year plan, so routes get updated over time.
- **The field electrician is hurt most.** With no power at a house, they trace wires to the transformer post (post de transformare), which takes long. With a correct GIS they go straight to the transformer. **Idea: tap a house → the GIS takes you to the nearest *connected* transformer.**
- **Get it working manually first, automate the alerts after.** The concept matters most. Make it work on a **small locality first**, not Bucharest.
- **Trust score with provenance:** show the information or photo each decision was based on. **If the user says we were right, raise that source's trust; if not, lower it.** The model evolves over time. **Cyber by design.**
- **Low trust → don't send the electrician to the house. Send them first to transformers X, Y, Z and check there.**
- **Grid modelling, from the substation (stație) to the final client:** pole (stâlp), conductor, pole-mounted transformer, distribution box (cutie de distribuție / firidă), branching box (cutie cu ramificații), transformer post, overhead network (LEA), underground network (LES) → branches → clients. Clients include **consumers, prosumers (2-way flow) and producers.** **Every element is clickable with its attributes.** Click a wire and see its attributes. Show the path house → wire → transformer. **Each pole and wire type gets a clearly different symbol.** Attributes: underground/overhead, section, material, shown by colour.
- **Conductor data: the client has a code, and that code points into a separate database with material and length.** GIS geometry and technical attributes live in different systems linked by code. That gap is itself a source of mismatches.
- **N-1:** networks are designed to survive one failure. Two feeders on different streets loop at a point, so in a fault you switch over. About 60% of load can be taken over.
- **Outage correlation:** two outages close together on the same circuit should make the system infer they are linked. Use interruptions to correct customer topology.
- **Mobile app for field crews:** view the GIS, see the nearest transformer the house is connected to, and send photos/videos where the network looks wrong (a trusted source). Open question from mentors: *what would make electricians bother taking photos?*
- A dashboard that shows **changes in the distributed system**.
- A separate mentor push towards prediction / money / trading. **Decision: out of scope as features, kept as the pitch's "what a clean model unlocks" slide** (see section 16). We stay on Challenge 2's rubric.

User-research questions to ask PPC on day 1 (from Bogdan): who notices the map is wrong first; how often crews find mismatches; what the last mismatch cost; what a technician does today when the map is wrong; why finished works don't reach GIS. Answers we already have: the field crew is hurt most, connections cover only ~30% of changes, and data entry is the bottleneck (7 people, 12 counties).

---

## 3. Locked decisions (record these with `note.py decision ... --source human`)

| # | Decision | Why |
|---|---|---|
| D1 | Product = **GridTrust**, a GIS reconciliation and trust sidecar for the GIS team, plus a field view for electricians | Hits both rubric items; matches the mentors' "support tool" framing |
| D2 | **48-hour build, demo on ONE small locality from the real PPC sample** | Mentors: "make it work on something small now" |
| D3 | Backend **Python 3.12 (uv)**, **FastAPI**, **GeoPandas + Shapely 2 + pyproj**, **NetworkX**, **DuckDB** (+spatial extension), **Pydantic v2**, pytest, ruff | Best geo and graph tooling; zero-install database; the team reads Python |
| D4 | Frontend **React + TypeScript + Vite + MapLibre GL JS**, TanStack Query, Tailwind. One app, with a responsive **`/field` route as a PWA** (no native app) | Free maps with no token; one codebase for desktop and phone |
| D5 | **Data lake = folders + DuckDB, medallion layout**: `bronze` (raw, as received, immutable) → `silver` (every source normalised to ONE Observation schema) → `gold` (fused network model + trust). No Spark, Kafka or Postgres | 48h; all-local; the "data lake" claim stays honest |
| D6 | **Trust = Bayesian evidence fusion, NOT an LLM.** Log-odds fusion of observations weighted by **per-source reliability**, which is learned online as **Beta(α,β)** from reviewer approve/reject decisions. Upgrade path: logistic regression / Dawid–Skene once labels accumulate | Explainable to a regulator, works from 0 labels, updates per click, deterministic and testable |
| D7 | **LLM used only to read documents and free text** (Romanian ATR/PIF/work orders → Observations), and optionally field photos. Provider = **Gemini via a free AI Studio key** (`GEMINI_API_KEY`), behind a provider interface. **Every LLM call is cached on disk; the demo runs in replay mode with no key** | No paid keys; the free tier is small and changes often (2026), so a live call must never decide the demo |
| D8 | **Google Maps/Street View for human verification only** (deep links, no key needed). **Automated imagery source = Mapillary utility-pole detections (free token) + OSM power features**, both NICE. Field photos are our own data | Google's terms forbid tracing or extracting from their imagery. Satellite can't see underground cables at all, and sees wires poorly |
| D9 | **Human-in-the-loop always.** Three lanes: *batch-approve* (high confidence, ≥2 independent sources, not safety-critical: still one human click), *desk review*, *field check* (grouped by transformer post) | Regulation plus the mentors' "AI validates or we send someone" |
| D10 | **Proof by ground truth:** a scenario factory injects known changes into a copy of the real sample, generates evidence from that "truth" with per-source noise, and an evaluation harness measures precision/recall and whether trust drops where the errors are | Turns "trust us" into measured numbers. Judges will ask whether it works |
| D11 | **Real PPC data never goes into git.** `data/raw/**` is gitignored and shared by the team drive. Only synthetic fixtures are committed | NDA status unknown; cyber by design |
| D12 | Positions compared in **EPSG:3844 (Stereo 70, metres)**, displayed in **EPSG:4326**. Differences **< 1 m, or within a source's GPS accuracy, are ignored** | Mentors: ignore under 1 m. A wrong coordinate system shifts everything by kilometres |
| D13 | **6 agents for 4 humans:** p1–p4 builders, p5 = H1's second agent (Codex) as integrator, p6 = H2's second agent (agy) as verifier | Kit v2.0 maximum that still avoids file collisions |
| D14 | Deadline **OPEN**, assumed `2026-11-16T12:00+02:00`. Kit clock freeze margin **240 min**, demo prep **90 min** | 48h events need a longer freeze than the kit's 2h default |

---

## 4. Devil's advocate: the holes in our own plan, and the fix for each

| # | Objection | What we do |
|---|---|---|
| A1 | "Satellite + Google Maps will update the GIS." **No.** At 30–50 cm resolution poles show mostly by their shadow, wires barely, underground (LES) never. Google's terms forbid automated tracing and bulk Street View extraction | Imagery is a **human verification aid** (one-click Street View / satellite at the asset) and an **existence signal** from Mapillary detections (open data, known false positives: basketball poles). We say this openly in the pitch. Mentors respect honesty more than magic |
| A2 | "Synthetic data proves nothing." | Mutations are applied to the **real sample**. Every synthetic source is **labelled synthetic in the UI**. The harness reports measured precision/recall. Real smart-meter or connection data, if PPC hands it over, plugs in through the same adapter |
| A3 | The sample may have **no topology, no LASTUPDATE, no IDs linking to other systems** | Topology by endpoint snapping (configurable tolerance) with a validation report. No LASTUPDATE → prior 0.6 plus a "date unknown" flag. ID crosswalk → spatial match → topological match, in that order. Ambiguous matches go to the review queue, never auto-merged |
| A4 | Feedback loop poisoning: reviewers approve what the system suggests, so source reliability inflates itself | Desk decisions move reliability by 0.5; **field-verified decisions by 1.0**. Prior strength 10 pseudo-observations. Correlated sources (ATR design + PIF of the same project) share a **lineage** and count once |
| A5 | "As-designed ≠ as-built." ATR coordinates are a design; the trench moves around a roundabout | ATR = *as-designed* (prior 0.65, decays fast). PIF / reception = *as-built* (0.85). The roundabout story (cable moved, only the request document knows) is our demo case |
| A6 | Free Gemini tier: maybe 20–50 requests/day on Flash, per project, changing monthly | Batch documents, cache by hash, commit the demo cache, one key per teammate, replay mode. The parser is SHOULD, not MUST |
| A7 | 48h + 6 agents → integration hell | Contracts first, mocks for every dependency, a walking skeleton by H+4, one command runs everything, a verifier and an integrator agent, the kit's push-per-commit hook and ownership checks |
| A8 | Native mobile app = 6 hours lost | PWA route in the same React app: camera via `<input type=file capture>`, geolocation, installable |
| A9 | "Why would electricians take photos?" (mentors' own question) | Make it **a side effect of something they need**: the app gives them the route to the right transformer, and closing a field-check task *is* the photo plus a tick. Their reports carry the highest source trust, and that trust shows on the leaderboard. No gamification beyond that |
| A10 | A single score hides *why*. Low trust because of contradictions ≠ low trust because nobody looked | **Two dimensions:** trust (0–100) and coverage (independent sources in the last 365 days). Map colours: green = confirmed, amber = weak/stale, red = contradicted, **grey = no evidence** (shown hatched) |
| A11 | Prediction/CAPEX/trading features "make money" (Ioan's mentor) | Out of the rubric. One pitch slide: clean topology is the prerequisite for all of them |
| A12 | Agy-only teammates get weaker models and quota limits | Give them the most clearly specified folders (UI with mocks, generators with schemas). Humans H3/H4 also produce domain content by hand (realistic Romanian documents, pitch). Claude Code agents hold the algorithmic core |
| A13 | Romanian-specific data (Stereo 70, PT codes, LEA/LES) is unknown to agents | A project skill `gis-domain` plus `docs/ref/DOMAIN.md`. A `geo-qa` subagent checks CRS, geometry validity and topology on every M/L change |
| A14 | Trust weights look arbitrary | They are **config defaults** (shown in the UI) and get *learned* per source from decisions. The evaluation run compares learned vs default reliability |
| A15 | Python 3.14 is installed on at least one machine; geo wheels may lag | `uv python install 3.12`, pinned in `.python-version` |

---

## 5. Features ranked (value ÷ effort), MUST → SHOULD → NICE

Value = rubric weight + mentor emphasis + demo impact. Effort = agent-hours, including integration.

| Rank | Feature | Rubric | Priority | Effort |
|---|---|---|---|---|
| 1 | **Ingest the PPC sample → normalised network model** (nodes/edges/clients, all asset kinds, CRS handled, field mapping in YAML) | base | MUST | M |
| 2 | **Topology graph + zones (transformer service areas)** | base, #2 | MUST | M |
| 3 | **Evidence lake: every source → one Observation schema, with a source registry** | #1 | MUST | M |
| 4 | **Cross-reference engine:** match observations to assets → discrepancies (missing, ghost, moved >1 m, attribute, connectivity, stale) | **#1** | MUST | L |
| 5 | **Trust engine:** per asset + per zone, coverage, explanation list, downstream propagation | **#2** | MUST | M |
| 6 | **Interactive map:** distinct symbols per asset type, LEA/LES/voltage styling, click → attributes + trust + evidence, search by ID/address, trust heatmap by zone | **#2** | MUST | M+M |
| 7 | **Review queue with ghost diff** (GIS solid vs proposed dashed), approve / reject / field-check → audit log → re-score live | #1 | MUST | M+M |
| 8 | **Source reliability learning** (Beta updates per decision; visible in the dashboard) | mentor core | MUST | S |
| 9 | **Scenario factory + evidence generators** (known mutations on the real sample) | proof | MUST | L+M |
| 10 | **Dashboard:** KPIs, zones by band, discrepancies by type, source reliability, change feed, trust over time | mentor | MUST | M |
| 11 | **Evaluation harness** (precision/recall, trust separation) | proof | SHOULD | M |
| 12 | **Trace to the connected transformer** (house → path → PT; low trust → "check PT X, Y, Z first") + navigation deep link | mentor "best idea" | SHOULD | M+S |
| 13 | **Field-check planner** grouped by PT, ordered visit list | mentor | SHOULD | M |
| 14 | **Smart-meter + outage analytics** (meters per PT vs GIS clients, reverse flow without a GIS prosumer, outage co-occurrence → inferred parent) | #1 | SHOULD | M |
| 15 | **LLM document parser** (Romanian ATR/PIF/work order → Observations, cached) | #1 | SHOULD | M |
| 16 | **Field PWA** (`/field`: my location, tasks, trace, photo report → Observation) | mentor | SHOULD | M |
| 17 | GIS change-set export (GeoJSON, applyEdits-like) | constraint | SHOULD | S |
| 18 | Street View / satellite verify buttons + satellite basemap | mentor | SHOULD | S |
| 19 | Mapillary + OSM real external sources | #1 | NICE | M |
| 20 | Field photo VLM classifier (pole material, transformer present) | — | NICE | S |
| 21 | N-1 backfeed view (which zones an alternate path can supply) | mentor | NICE | M |
| 22 | Score explanations as plain sentences (RO/EN), language toggle, dark mode | polish | NICE | S |

**Cut order when behind (scope-cut):** 22 → 21 → 20 → 19 → 18 → 13 → 16 → 15 → 14 → 11. Items 1–10 are never cut. If they are at risk, the fallback is the fixture town instead of the real sample.

---

## 6. Architecture

```
               ┌──────────── bronze (data/raw, gitignored | data/fixtures, committed) ───────────┐
 PPC GIS sample │ smart meters │ connection docs (ATR/PIF) │ work orders │ field reports │ Mapillary/OSM │
               └──────┬──────────────┬───────────────┬───────────────┬────────────┬───────────┘
                ingest/ (p1)     sources/ adapters (p4) + LLM parser (p4) → Observation (silver)
                      │                         │
              network model + graph (p1)   lake + source registry (p2, DuckDB)
                      └──────────┬──────────────┘
                         engine/ (p2): match → discrepancy → trust → reliability
                                 │                     ▲ decisions (Beta update)
                       FastAPI /api (p1 network routes, p2 engine routes)
                                 │
          React app (p3): map, panels, review, dashboard │ /field PWA (p4)
                                 │
                 change-set export → back to the real GIS (human-approved only)
```
One process in demo mode: `make demo` builds the frontend and FastAPI serves it plus `/api` on `$PORT`.

### Repository layout and owners
```
backend/
  pyproject.toml, uv.lock, .python-version          p1 (T-00)
  gridtrust/contracts/network.py                    p1
  gridtrust/contracts/evidence.py                   p2
  gridtrust/ingest/**        gridtrust/network/**    p1
  gridtrust/api/network/**   gridtrust/fieldwork/**  p1
  gridtrust/lake/**  gridtrust/engine/**  gridtrust/api/engine/**   p2
  gridtrust/sources/**  gridtrust/scenarios/**  gridtrust/evaluation/**  p4
  tests/<same folder names>/**                       owner of that folder
config/  sample_mapping.yaml (p1)  sources.yaml, trust.yaml (p2)  scenarios.yaml (p4)
data/raw/** (gitignored)   data/fixtures/** (p4)   data/lake/** (generated, gitignored)   data/cache/llm/** (p4, committed for demo)
frontend/ package.json, lockfile, vite config       p1 (T-00)
frontend/src/{app,map,panels,review,dashboard,api}/** p3
frontend/src/field/**                               p4
tests/e2e/**                                        p6 (verifier)
README.md, docs/DEMO.md, docs/PITCH.md               p5 (integrator)
Makefile                                            p1
```

---

## 7. Data model (the contracts; full shapes go into docs/CONTRACTS.md)

### 7.1 Network (gold), `contracts/network.py`, owner p1
- **Node** `{id, kind, voltage, geom (Point 4326), geom_m (x,y in 3844), code, name, attrs{}, zone_id, gis_last_update|null, source:"gis"}`
  `kind ∈ substation | transformer_post (PT/PTCZ/PTAB) | pole_transformer (PTA) | pole | distribution_box (firidă/CD) | branch_box (cutie ramificație/manșon) | switch | service_point (POD/client)`
  `voltage ∈ HV | MV | LV`
- **Edge** `{id, kind, voltage, from_node, to_node, geom (LineString 4326), length_m, attrs{section_mm2, material, conductor_type, install_year}, spec_code|null, zone_id, gis_last_update|null}`
  `kind ∈ overhead_line (LEA) | underground_cable (LES) | service_drop (branșament)`
- **Client** `{code, pod, node_id, type ∈ consumer|prosumer|producer, contracted_kw, pv_kw|null, address, geom}`
- **TechSpec** (the "separate database keyed by code") `{spec_code, material, length_m, section_mm2, updated_at}`. A mismatch between TechSpec and the GIS edge is a discrepancy.
- **Zone** `{id (= PT node id), name, geom (Polygon), n_assets, n_clients, trust, coverage}`

### 7.2 Evidence (silver), `contracts/evidence.py`, owner p2
- **Source** `{id, kind, label, synthetic:bool, prior, alpha, beta, half_life_days, position_sigma_m}`
- **Observation** `{id, source_id, lineage_id, observed_at, ingested_at, target_asset_id|null, geom|null (4326), claim, value, extractor_confidence (0..1), raw_ref{uri, page|null, snippet|null, photo|null}}`
  `claim ∈ exists | absent | position | attribute | connectivity`
  `value` examples: `{"attribute":"material","value":"Cu"}`, `{"parent":"PT-1234"}`, `{"kind":"pole"}`
- **Discrepancy** `{id, kind, asset_id|null, zone_id, proposed_change (GeoJSON Feature + diff), supporting[obs_id], contradicting[obs_id], confidence, lane ∈ batch|desk|field, status ∈ open|approved|rejected|field_check|auto_candidate, impact_clients}`
  `kind ∈ missing_in_gis | ghost_in_gis | moved | attribute_mismatch | connectivity_mismatch | stale`
- **Decision** (append-only, hash-chained) `{id, discrepancy_id, actor, role, outcome ∈ approve|reject|field_check, method ∈ desk|field, note, ts, prev_hash, hash}`
- **AssetTrust** `{asset_id, score 0..100, band ∈ green|amber|red|grey, coverage, last_verified|null, explanation[{obs_id, source_id, effect_points, text}]}`

### 7.3 Adapter interface (how a new data source joins), owner p2, used by p4
`class SourceAdapter: source: Source; def read(bronze_path) -> Iterable[Observation]`. Each adapter declares its prior, half-life, position accuracy and lineage rule. Adding a source = one file + one `sources.yaml` entry. This is the main extension point we pitch.

---

## 8. Trust model (exact math; defaults live in `config/trust.yaml`)

**GIS prior** for each claim of an asset: `p0 = 0.5 + 0.4·exp(−age_days/1095)` (fresh edit 0.90, 3 years 0.65, very old → 0.50). LASTUPDATE missing → `p0 = 0.6`, flag "date unknown".

**Source reliability:** `r_s = α_s/(α_s+β_s)`, starting at `α0 = 10·prior_s`, `β0 = 10·(1−prior_s)`.

**Evidence weight:** `w_e = clip(logit(r_s), −3, 3) · exp(−Δt_e/H_s) · q_e`, where Δt = days since observed, H_s = source half-life, q_e = extractor confidence (LLM/detector; 1 for structured records). Within one lineage keep only the max |w|.

**Fusion per claim c:** `L_c = logit(p0) + Σ_e y_e·w_e`, where y = +1 if the evidence supports the GIS, −1 if it contradicts. `T_c = 100·σ(L_c)`.

**Asset trust:** `T = 0.4·T_exists + 0.3·T_connectivity + 0.2·T_position + 0.1·T_attributes` (claims with no evidence use the prior). The band is **red if any of exists/connectivity < 50 *with* contradicting evidence**. Otherwise green ≥ 80, amber 50–79, red < 50. **Grey when coverage = 0** (no independent lineage in 365 days).

**Position:** "moved" only if `distance_3844(GIS, evidence consensus) > max(1 m, 2·σ_s)`. An imprecise source (address geocode σ = 30 m) can support *exists nearby*, never *moved*.

**Propagation:** a client's connectivity trust = min of the trust along its path to the PT. Zone trust = criticality-weighted mean (PT 5, MV edge 3, LV edge 2, box 2, pole 1, client 1), and the zone also shows its weakest asset.

**Discrepancy confidence** = fused probability that the GIS claim is wrong, plus at least one supporting observation. Lanes: **batch** if confidence ≥ 0.9, ≥ 2 independent lineages and not MV connectivity or switch state; **field** if < 0.5, or strong sources disagree with each other; **desk** otherwise.

**Learning (the "AI" part):** on a decision, every source whose observations agreed with the outcome gets `α += m`, every one that disagreed gets `β += m`, with `m = 1.0` (field-verified) or `0.5` (desk). All affected assets and zones are re-scored at once. The dashboard shows each source's mean and 90% credible interval moving. **Next step (pitch):** with hundreds of labels, fit a calibrated logistic regression (features: source kind, age, distance, agreement count). Without labels, Dawid–Skene EM estimates source reliability from agreement alone.

**Default source priors** (design defaults, editable, learned over time):

| source | prior | half-life | σ position |
|---|---|---|---|
| field crew (on site, photo) | 0.90 | 730 d | 5 m |
| PIF / reception report (as-built) | 0.85 | 1825 d | 2 m |
| closed work order (WFM) | 0.75 | 730 d | asset-linked, or 30 m by address |
| smart-meter registry (meter → PT) | 0.80 (connectivity) | 180 d | — |
| human imagery check (reviewer used Street View/satellite) | 0.80 | by imagery date | 3 m |
| outage co-occurrence inference | 0.70 (connectivity) | 90 d | — |
| ATR / connection design (as-designed) | 0.65 | 365 d | 2 m |
| Mapillary detection | 0.60 (exists) | 1095 d from capture | 8 m |
| OSM power feature | 0.55 | 1825 d | 10 m |
| citizen report | 0.40 | 180 d | 20 m |
| LLM-extracted observation | inherits the document's source × q_e | | |

Every number must be covered by a unit test that pins the formula (e.g. fresh GIS + one field contradiction → red).

### 8.1 Amendments (2026-11-14, p2, D-38): these OVERRIDE the text of section 8 above where they differ

Found by running the formulas with numbers before any engine code was written. Every item gets a pinned test in T-22/T-23.

1. **Weight never negative.** `w_e = clip(logit(r_s), 0, 3) · exp(−Δt_e/H_s) · q_e`. A source at or below r = 0.5 has weight 0: it can still open a discrepancy (lane `field`) but cannot move trust. Without this, Mapillary after 5 desk rejects (r = 0.48) would make "the pole exists" evidence *lower* trust, and citizen reports (0.40) would count backwards from the start.
2. **Band boundary is inclusive.** Red if `T_exists` or `T_connectivity` is **≤ 50** with at least one contradicting observation (compare after rounding to 1 decimal). Fresh GIS (p0 = 0.90) + one field-crew contradiction today gives exactly 50.0; with `< 50` that pinned case was amber.
3. **Per-observation position accuracy.** `Observation.position_sigma_m` (optional) overrides the source's `position_sigma_m`. Asset-linked work orders and surveyed routes set it (2–5 m); address-geocoded ones leave it null and inherit 30 m. "Moved" uses the effective σ of the **consensus observation** = the active position observation with the largest weight `w_e`: moved iff `distance_3844 > max(1 m, 2·σ_eff)`.
4. **What a decision does to the asset** (the original text only updated the source):
   - **approve**: Beta update (supporting sources `α += m`, contradicting `β += m`). The sidecar's *working model* adopts the proposed change (the official GIS is untouched; the change goes to the export). For the affected claim: `p0 := 0.90`, age counted from the decision time, `last_verified := decision.ts`; supporting observations become `status: accepted` and count as `y = +1`, contradicting ones as `y = −1`. Trust of the asset therefore **rises** after an approve.
   - **reject**: Beta update the other way (supporting `β += m`, contradicting `α += m`). The supporting observations become `status: refuted` and are left out of fusion and coverage. A **field** reject (method `field`) is a human verification of the GIS: `p0 := 0.90`, `last_verified := decision.ts`. A desk reject leaves the prior as it was.
   - **field_check**: no Beta update; discrepancy `status: field_check`; it appears in `/api/fieldwork`.
5. **Definitions that were missing.**
   - *Independent lineage / coverage*: coverage = number of distinct `lineage_id` among active (not refuted) observations of the asset with `observed_at` within 365 days.
   - *missing_in_gis*: there is no GIS claim, so the prior is that the GIS is complete here: `p0 = 0.60`; confidence = `1 − σ(logit(0.60) − Σ w_e)`.
   - *stale*: `gis_last_update` older than `stale_days` (trust.yaml, default 1825) **and** coverage = 0. Confidence = `1 − p0`, lane `field`, no supporting observation needed (the only kind exempt from "≥ 1 supporting observation"). `/api/discrepancies` leaves `stale` out unless `kind=stale` is asked for; KPIs count it separately.
   - *Strong sources disagree* (lane `field`): two active observations on the same claim with opposite `y` and both `w_e ≥ 1.0`.
   - *Audit hash*: `hash = sha256(prev_hash + json.dumps(fields_without_hash, sort_keys=True, separators=(",",":"), ensure_ascii=False))` as hex; the first `prev_hash` is 64 zeros.
6. **Lane thresholds are config** (`config/trust.yaml`: `batch_min_conf 0.90`, `field_max_conf 0.50`, `batch_min_lineages 2`). With the default priors the batch lane is reached only by old GIS records contradicted by two strong fresh sources (0.90); that is intended, do not lower it to make the demo look busier.

---

## 9. API (FastAPI; shapes in CONTRACTS.md; all JSON, GeoJSON for geometry)

| method | path | owner | purpose |
|---|---|---|---|
| GET | `/api/health` | p1 | liveness + data mode (fixture / real / replay) |
| GET | `/api/network?layers=&bbox=` | p1 | GeoJSON FeatureCollections per layer, trust attached |
| GET | `/api/assets/{id}` | p1 (+p2 trust) | attributes, TechSpec, trust, explanation, observations, decisions |
| GET | `/api/zones` | p1 (+p2 trust) | zones with trust, coverage, weakest asset |
| GET | `/api/search?q=` | p1 | ID / code / POD / address substring → assets |
| GET | `/api/trace/{id}` | p1 | path to upstream PT, length, path trust, top-3 candidate PTs + reasons when low, nav link |
| GET | `/api/fieldwork?near=` | p1 | field-check tasks grouped by PT, ordered visit list |
| GET | `/api/export/changeset` | p1 | approved changes as a GeoJSON change set |
| POST | `/api/observations` | p2 | add one (field report, multipart photo) or many |
| GET | `/api/discrepancies?zone=&status=&lane=` | p2 | review queue |
| POST | `/api/discrepancies/{id}/decision` | p2 | approve/reject/field_check → audit + rescore + Beta update |
| GET | `/api/sources` | p2 | reliability α, β, mean, interval, counts |
| GET | `/api/kpis`, `/api/changes` | p2 | dashboard numbers, change feed, trust-over-time snapshots |
| GET | `/api/eval` | p4 | last evaluation report |

Navigation deep link (no key): `https://www.google.com/maps/dir/?api=1&destination=<lat>,<lng>`. Street View deep link: `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=<lat>,<lng>`.

---

## 10. Team and agents

| human | tools | agents | role |
|---|---|---|---|
| **H1** (assumed: David, this machine: Claude Code + Codex + agy) | Claude Code, Codex, agy | **p1** (Claude Code) builder: skeleton, ingest, network graph, network API, trace, fieldwork, export, demo data. **p5** (Codex) integrator: README, demo script, pitch, clean-clone tests, cross-review | integration owner, demo owner, talks to mentors |
| **H2** (Claude Code + agy) | Claude Code, agy | **p2** (Claude Code) builder: contracts/evidence, lake, engine (match, discrepancy, trust, reliability, outage analytics), engine API. **p6** (agy) verifier: Playwright e2e on the demo path after each wave | algorithm owner |
| **H3** (agy only) | agy | **p3** builder: React app (map, symbology, panels, search, heatmap, review queue + ghost diff, dashboard, trace view) | UI owner. Human also designs the pitch deck |
| **H4** (agy only) | agy | **p4** builder: fixtures, scenario factory, evidence generators, evaluation harness, LLM parser, field PWA, Mapillary/OSM | data and proof owner. Human writes realistic Romanian ATR/PIF/work-order texts with mentor input |

**OPEN:** real names for H2–H4 (the kickoff maps them with `team.py set pK --human <name>`).

Human jobs while agents run (about 10 min/hour on agent questions; the rest of the time):
- H1: mentor questions (section 15); get the sample's field meanings; approve contract changes.
- H2: sanity-check the trust behaviour on the map with real cases; tune `trust.yaml`.
- H3: pitch deck, visual design review, demo narration.
- H4: hand-write 6–10 realistic documents (the roundabout case, a new prosumer, a pole 145A insertion, an LEA→LES conversion); collect the mentors' wording.

---

## 11. Tasks, waves and clock (H = hours after kickoff ends; example absolute times if kickoff ends Sat 21:00 and the deadline is Mon 12:00)

Sizes: XS 15 min, S 30, M 60, L 120 (agent time). Each agent's must+should stays well under 60% of the hours to the freeze.

### Wave 0: skeleton, contracts, mocks (H0–H3, Sat 21:00–24:00)
| id | owner | prio | size | deps | paths | what | reqs |
|---|---|---|---|---|---|---|---|
| T-00 | p1 | must | S | — | .env.example, backend/pyproject.toml, backend/uv.lock, backend/.python-version, frontend/package.json, frontend/package-lock.json, frontend/vite.config.ts, Makefile, backend/gridtrust/contracts/network.py, backend/gridtrust/api/__init__.py, backend/gridtrust/main.py | Skeleton with every dependency; `make dev` (API + Vite), `make test`, `make demo` (build + serve on $PORT); `/api/health`; network contracts; .gitignore covers data/raw, data/lake, .env; `.env.example` lists GEMINI_API_KEY, MAPILLARY_TOKEN, LLM_MODE=replay | R-001, R-002 |
| T-01 | p1 | must | S | T-00 | backend/gridtrust/ingest/profile.py, docs/research/sample-profile.md | Profile the PPC sample: layers, CRS, fields, null rates, ID/date fields, counts per kind → profile doc + proposed `sample_mapping.yaml` | R-003 |
| T-02 | p2 | must | S | — | backend/gridtrust/contracts/evidence.py, config/sources.yaml, config/trust.yaml | Evidence contracts, source priors, trust config | R-010 |
| T-03 | p3 | must | S | — | frontend/src/app/**, frontend/src/map/**, frontend/public/mock/** | App shell, MapLibre map, streets/satellite basemap switch, renders mock GeoJSON per contract | R-020 |
| T-04 | p4 | must | M | — | data/fixtures/mini/**, backend/gridtrust/scenarios/fixture.py | "Mini town" fixture in contract format: 1 MV feeder, 3 PTs, ~60 poles, boxes, LEA+LES, ~100 clients (incl. prosumers), TechSpec table | R-028 |
| V-1 | p6 | must | S | — | tests/e2e/** | Playwright skeleton of the demo script against mocks | R-039 |
| I-1 | p5 | must | S | — | README.md, docs/DEMO.md, docs/PITCH.md | README skeleton, demo script draft, pitch outline | R-040 |

### Wave 1: parallel core (H3–H14, Sun 00:00–11:00; agents run `continuous` overnight)
| id | owner | prio | size | deps | paths | what | reqs |
|---|---|---|---|---|---|---|---|
| T-10 | p1 | must | M | T-01 | backend/gridtrust/ingest/**, config/sample_mapping.yaml | Sample → network model (all kinds, CRS normalise, field mapping YAML; fixture loader shares the path) | R-003, R-004 |
| T-11 | p1 | must | M | T-10 | backend/gridtrust/network/** | Topology graph (explicit or snapped), voltage hierarchy, zones = PT service areas + polygons, validation report (orphans, dangles, loops) | R-005, R-006 |
| T-12 | p1 | must | M | T-11, T-02 | backend/gridtrust/api/network/** | /api/network, /assets/{id}, /zones, /search; serve the frontend build | R-007, R-008 |
| T-20 | p2 | must | M | T-02 | backend/gridtrust/lake/** | DuckDB lake bronze/silver/gold, source registry, observation store, `POST /api/observations` | R-011 |
| T-21 | p2 | must | L | T-20, T-04 | backend/gridtrust/engine/match.py, backend/gridtrust/engine/discrepancy.py | Matcher (ID → spatial per σ → topological), the 6 discrepancy kinds, <1 m ignored, lineage dedup | R-012, R-013 |
| T-22 | p2 | must | M | T-21 | backend/gridtrust/engine/trust.py | Trust fusion exactly as in section 8, bands, coverage, propagation, zone aggregate, explanations | R-014, R-015 |
| T-30 | p3 | must | M | T-03 | frontend/src/map/** | Layers and symbology: distinct icons per node kind, voltage colours, LEA solid / LES dashed, width by section, prosumer/producer markers, legend, layer toggles | R-021 |
| T-31 | p3 | must | M | T-30 | frontend/src/panels/**, frontend/src/api/** | Click → side panel (attributes, TechSpec, trust gauge + band + coverage, evidence list with photo/doc snippet, history); search bar flies to the asset | R-022, R-023 |
| T-32 | p3 | must | S | T-30 | frontend/src/map/heatmap/** | Zone trust heatmap with a grey hatch for no evidence; toggle | R-024 |
| T-40 | p4 | must | L | T-04 | backend/gridtrust/scenarios/** | Scenario factory: seeded mutations of 7 kinds (move 5–30 m, insert pole 145A, LEA→LES, new prosumer branch, removed asset, client moved to another PT, attribute/TechSpec change) → truth network + ground truth file | R-029 |
| T-41 | p4 | must | M | T-40, T-02 | backend/gridtrust/sources/generators/** | Evidence from truth with per-source noise: work orders (Romanian text), ATR/PIF (CSV + text), smart meters (registry, kWh, export kWh, outage events), field reports, Mapillary-like detections with FP/FN, citizen reports → bronze + silver | R-030 |

### Wave 2: integration + SHOULD (H14–H26, Sun 11:00–23:00)
| id | owner | prio | size | deps | paths | what | reqs |
|---|---|---|---|---|---|---|---|
| T-23 | p2 | must | M | T-22 | backend/gridtrust/engine/review.py, backend/gridtrust/engine/reliability.py, backend/gridtrust/api/engine/** | Decisions (3 lanes, batch approve), hash-chained audit log, rescore, Beta updates, /api/discrepancies, /api/sources | R-016, R-017, R-018 |
| T-25 | p2 | must | S | T-23 | backend/gridtrust/engine/kpis.py | /api/kpis, /api/changes, trust snapshots over time | R-019 |
| T-24 | p2 | should | M | T-21, T-41 | backend/gridtrust/engine/meters.py | Meters per PT vs GIS clients; reverse flow without a GIS prosumer; outage co-occurrence → lowest common ancestor vs GIS parent → connectivity observations | R-032 |
| T-13 | p1 | should | M | T-11, T-22 | backend/gridtrust/network/trace.py, backend/gridtrust/api/network/trace.py | /api/trace: path to PT, length, path trust; low trust → top-3 candidate PTs (network distance, meter evidence, euclidean) with reasons; nav link | R-033 |
| T-14 | p1 | should | M | T-13, T-23 | backend/gridtrust/fieldwork/** | /api/fieldwork: field-check tasks grouped by PT, priority Σ(1−trust)·impact, nearest-neighbour visit order | R-034 |
| T-15 | p1 | should | S | T-23 | backend/gridtrust/api/network/export.py | Change-set export | R-035 |
| T-17 | p1 | must | S | T-12, T-23, T-41 | Makefile, backend/gridtrust/demo.py | `make demo-data`: ingest + scenario + evidence + engine on the real sample (fixture fallback) → ready state; `make demo` serves | R-009 |
| T-33 | p3 | must | M | T-31 | frontend/src/review/** | Review queue (filters zone/kind/lane/confidence), GIS-vs-proposed table, ghost diff on the map, approve/reject/field-check, live recolour, batch approve | R-025, R-026 |
| T-34 | p3 | must | M | T-31 | frontend/src/dashboard/** | Dashboard: KPIs, zones by band, discrepancies by kind, source reliability bars with interval, change feed, trust over time | R-027 |
| T-35 | p3 | should | S | T-31 | frontend/src/map/trace/** | Trace view: path highlight house → PT with distance; candidate list when low trust | R-033 |
| T-42 | p4 | should | M | T-41, T-21 | backend/gridtrust/evaluation/** | `make eval`: precision/recall per kind, trust separation (AUC mutated vs clean), learned vs default reliability → JSON + markdown + /api/eval | R-031 |
| T-43 | p4 | should | M | T-41, T-02 | backend/gridtrust/sources/llm/**, data/cache/llm/** | Gemini parser (structured JSON, Romanian prompt) → Observations with q_e and snippet; disk cache; `LLM_MODE=replay` needs no key; 6–10 generated + hand-written docs | R-036 |
| T-44 | p4 | should | M | T-03 | frontend/src/field/** | `/field` PWA: geolocate, nearest assets, my tasks, trace + navigate, photo report → POST /api/observations (source field_crew:<name>), manifest | R-037 |

### Wave 3: polish + NICE (H26–H34, Sun 23:00–Mon 07:00; agents continuous, humans sleep in shifts)
| id | owner | prio | size | deps | paths | what | reqs |
|---|---|---|---|---|---|---|---|
| T-36 | p3 | should | S | T-31 | frontend/src/panels/verify/** | "Verify" buttons: Street View / satellite deep links; reviewer records "checked on imagery" as an observation | R-038 |
| T-45 | p4 | nice | M | T-20 | backend/gridtrust/sources/external/** | OSM Overpass power features + Mapillary utility-pole detections for the bbox → Observations (cached, licence noted) | R-041 |
| T-46 | p4 | nice | S | T-43, T-44 | backend/gridtrust/sources/vision/** | Field photo → Gemini vision → attribute observations | R-042 |
| T-16 | p1 | nice | M | T-11 | backend/gridtrust/network/n1.py | N-1 view: for an MV fault, zones an alternate path can supply (only if the sample has loops / normally-open points) | R-043 |
| T-26 | p2 | nice | S | T-22 | backend/gridtrust/engine/explain.py | Explanation sentences RO/EN from templates | R-044 |
| T-37 | p3 | nice | S | T-34 | frontend/src/app/theme/** | RO/EN toggle, dark mode, loading/empty states | R-044 |
| I-2..I-4 | p5 | must | S each | wave ends | README.md, docs/** | Integrate each wave: clean-clone smoke, README commands verified, demo script, pitch, fallback video checklist | R-040 |
| V-2..V-4 | p6 | must | S each | wave ends | tests/e2e/** | Verify each wave's demo path; file bugs with evidence | R-039 |

### Freeze and demo (kit clock)
- **FREEZE at deadline − 4 h** (Mon 08:00): only must tasks, fixes, README, demo script.
- **DEMO PREP at deadline − 90 min** (Mon 10:30): `make demo` from a clean clone, rehearse twice, record the fallback video.
- Night: before sleeping, `team.py mode continuous --all --until <morning ISO>` and `night-shift`. Morning: `team.py morning`.

---

## 12. Demo script (60–90 s live core, inside a 4–5 min pitch)

1. **Dashboard** (locality X from the PPC sample): "N assets, M zones. Trust: 3 zones green, 1 red, 1 grey (no data). 27 open changes detected today." Source reliability panel visible.
2. **Click the red zone → map**: distinct symbols for PT, poles, boxes, LEA vs LES. Click the red cable: *"GIS last edit 2019. Work order WO-2291 (25.10.2026): 'cablu LES mutat pe partea dreaptă a sensului giratoriu'. ATR file shows the new route. Smart meters: 14 meters report to PT-2, GIS says 11."* Evidence list with snippets/photo.
3. **Ghost diff**: GIS route solid, proposed route dashed around the roundabout. **Approve** → zone recolours, work-order reliability ticks up (α+0.5), change set staged.
4. **Reject** a Mapillary "pole" (it was a basketball hoop) → Mapillary reliability drops → two other zones' scores change live. *"The system learns which sources to trust from your team's decisions."*
5. **Phone (/field)**: a client with no power → "connected to PT-1234, 240 m, here's the path" → Navigate. In a low-trust zone: "check PT-A, then PT-B". The electrician snaps a photo → observation → trust updates on the laptop.
6. **Proof**: `make eval` result. "We injected K known changes into the real PPC sample. GridTrust found X% of them at Y% precision, and trust is lower on changed assets (AUC Z)." **Only numbers the harness actually printed.**

Fallback: recorded video of the same path, plus `LLM_MODE=replay` and the fixture town if the real sample breaks.

---

## 13. Pitch skeleton (H3 + p5 own this)
1. Pain: 7 GIS people, 12 counties, ~a year to check Bucharest by hand. Field crews trace wires to find the transformer. Connections data covers ~30% of changes. (Mentor quotes.)
2. Insight: the truth is already scattered across systems. Each source is partly right, and how right it is can be *learned*.
3. Product: cross-reference → trust per asset and zone, with provenance → proposals → human decides → sources re-weighted.
4. Live demo (section 12).
5. Proof: evaluation numbers. Honest limits: imagery can't see underground; synthetic evidence labelled; regulation respected.
6. Fit: sidecar to the current GIS, ready for the new GIS&Topology platform (45M RON tender, research doc). Change-set export.
7. What a clean model unlocks (the other mentor's money angle): outage prediction, hosting capacity for prosumers, CAPEX targeting. Not built, but impossible without this.
8. Ask / next steps: real WFM/ATR exports, a pilot zone, field crew PWA rollout.

---

## 14. Top risks and the task that retires each
| risk | retired by |
|---|---|
| Sample format/CRS/fields unknown | T-01 profiling in hour 1; `sample_mapping.yaml` |
| No topology in the sample | T-11 snapping + validation report; fixture fallback |
| Engine and UI disagree on shapes | CONTRACTS.md + mocks in wave 0; p6 e2e against mocks |
| Gemini quota | T-43 cache + replay; parser is SHOULD |
| Agy quota/limits on H3/H4 | Clear specs, mocks; Claude Code agents can take over a folder via `team.py` reassign |
| Demo breaks on stage | T-17 one-command demo data, I-4 clean-clone smoke, fallback video |
| Judges doubt synthetic data | T-42 measured evaluation, synthetic labels in the UI |
| Real data leaks into git | `.gitignore` in T-00; reviewer check |

---

## 15. Questions for the PPC mentors (ask Sunday morning; H1)
1. Sample layers: which voltage levels, which asset kinds, CRS (Stereo 70 EPSG:3844?), are there LASTUPDATE / creation dates and IDs linking to the client-code database?
2. Can we get even 20 real rows (anonymised) of work orders, connection files (ATR/PIF) and smart-meter data (fields: meter → PT? outage events? voltage?), to make the generators realistic?
3. What document must be attached today to approve a GIS edit?
4. Which change type takes longest to reach GIS: new prosumer connections, emergency cable repairs, or switching reconfigurations?
5. Would you accept a "batch approve" lane for high-confidence, multi-source changes, or must every change be reviewed one by one?
6. Which small locality should the demo show?

---

## 16. Non-goals (say no fast)
Rebuilding a GIS; automatic writes to the official GIS; training computer-vision models; tracing Google imagery; energy/price prediction, trading, CAPEX forecasting; native mobile apps; user accounts beyond three demo roles (viewer, reviewer, field); Bucharest-scale performance.

---

## 17. Security ("cyber by design", cheap wins)
Real data never in git (D11); secrets only in `.env` (gitignored); hash-chained append-only decision log; three demo roles enforced on the decision endpoint; upload limits and MIME checks on photos; client codes pseudonymised in fixtures; every change carries provenance (source, document, page, snippet); the AI never writes the GIS, it only proposes. Enable the kit's `security-review` skill for API and upload code.
