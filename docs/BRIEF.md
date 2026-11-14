# HACKATHON BRIEF
Fill this in ONCE, by the person who tailors (the others just clone). Write each answer under its question; lists are fine. "none" when an item does not apply. "?" or empty means "not decided": the agent asks about it. With all 10 filled it asks at most three blocking questions, plus "how many people" if item 7 does not say, then plans. Then say kickoff (OpenCode: /kickoff).

FULL SPEC: docs/ref/MASTER-PLAN.md (locked decisions D1-D14, tasks, contracts, trust math). Kickoff instructions: docs/ref/KICKOFF-PROMPT.md. Mentor input: docs/ref/MENTOR-NOTES.md. Domain: docs/ref/DOMAIN.md. Research: docs/ref/RESEARCH-NOTES.md, docs/ref/research-blueprint.md.

## 1. What do you build, and which event and track (1-3 sentences)?
GridTrust: a GIS reconciliation and trust sidecar for PPC (Rețele Electrice România). It cross-references the PPC GIS sample with connection files (ATR/PIF), work orders, smart meters, street-level imagery and field-crew reports. It shows a trust score with provenance for every asset and every transformer zone, proposes corrections for a human to approve, and learns how reliable each source is from those decisions. Event: PPC AI hackathon (bootcamp), Challenge 2 "A digital model of the grid that updates itself as the network evolves" (area: GIS / network technical data).

## 2. What are the steps of the 60-second demo, and how will you know it works?
1. Dashboard for one small locality from the real PPC sample: zones coloured by trust (green, amber, red, grey = no data), open changes, source reliability.
2. Click a red zone, then a red cable: the evidence list shows why (old GIS edit date, a work order saying the cable moved around a roundabout, ATR route, smart-meter client count mismatch).
3. Ghost diff on the map (GIS solid vs proposed dashed). Approve: the zone recolours and the work-order source reliability rises.
4. Reject a false Mapillary pole: Mapillary reliability drops and other zones re-score live.
5. Phone view /field: tap a house → path to the connected transformer post + navigate. In a low-trust zone: "check PT-A then PT-B". A photo report updates trust.
6. Evaluation numbers printed by `make eval` (precision/recall on known injected changes).
It works when: `make demo-data && make demo` from a clean clone serves the app on $PORT; the Playwright e2e test of these steps passes (tests/e2e); `make eval` prints a report; every step is shown with the real sample (fixture town as fallback).

## 3. Judging criteria, prizes and sponsor APIs or tools you want to use (copy them from the event page):
Challenge 2 success criteria (from the sheet): (1) a working mechanism that identifies field changes for updating the model; (2) a visible, clearly communicated confidence level for network sections that haven't been verified recently. Constraints: must work alongside the existing distribution GIS (no replacement); must respect electricity distribution regulation (ANRE: AI proposes, a human approves, audit trail). Questions on the sheet: where field changes get lost (field, paperwork, data entry); which team is hurt most and what one bad decision costs; what signals already exist (work orders, connection requests, outage reports); how a user wants to see "how much can I trust this section". Sponsor data: PPC simplified GIS sample (in hand), smart-meter data, connection requests/documents. External: Google Maps/Street View (human verification via deep links only, because of the terms), Mapillary (free token), OpenStreetMap power data, Gemini API free tier for document parsing. Prizes: ? (not needed for planning).

## 4. Features, split into MUST (the demo needs it), SHOULD, NICE:
MUST: ingest the PPC sample into a normalised network model (substation, transformer post, pole transformer, pole, distribution box, branch box, switch, client; LEA/LES/service drop; consumer/prosumer/producer; TechSpec keyed by code); topology graph + zones (transformer service areas); evidence lake (one Observation schema, source registry); cross-reference engine (missing, ghost, moved >1 m, attribute, connectivity, stale); trust engine per asset and zone with coverage and explanations; interactive map (distinct symbols, click any element → attributes + trust + evidence, search by ID/address, trust heatmap); review queue with ghost diff, approve/reject/field-check, audit log, live re-score; source reliability learning (Beta updates); scenario factory + evidence generators on the real sample; dashboard (KPIs, changes feed, source reliability); one-command demo.
SHOULD: evaluation harness (precision/recall); trace to the connected transformer + top-3 candidates when low trust + navigation link; field-check planner grouped by transformer post; smart-meter and outage-correlation analytics; Gemini document parser with cache/replay; /field PWA for electricians with photo reports; GIS change-set export; Street View/satellite verify buttons.
NICE: real Mapillary + OSM sources; field photo vision classifier; N-1 backfeed view; plain-language explanations RO/EN, dark mode.

## 5. Tech preferences and constraints (languages, frameworks, hardware, must-use, must-avoid, rules of the event):
Backend: Python 3.12 via uv (pin it: one machine has Python 3.14), FastAPI, GeoPandas, Shapely 2, pyproj, NetworkX, PostgreSQL 16 + PostGIS in Docker (psycopg 3; replaces DuckDB, D-36), Pydantic v2, pytest, ruff. Frontend: React + TypeScript + Vite + MapLibre GL JS, TanStack Query, Tailwind; the field app is a responsive PWA route, not a native app. Data lake = folders (bronze files) + PostgreSQL schemas bronze/silver/gold (no Spark, Kafka). One command runs everything (`make dev`, `make demo`). Must avoid: automated extraction from Google imagery (terms); any automatic write to the official GIS; committing real PPC data (data/raw is gitignored); LLM calls on the live demo path (replay cache instead); training CV models. Positions compared in EPSG:3844 (Stereo 70), displayed in EPSG:4326; differences under 1 m are ignored. Event rule: ANRE human-in-the-loop.

## 6. Deadline with time zone (ISO, for example 2026-11-15T14:00+02:00) and the real hours each person will work:
2026-11-16T12:00+02:00 (ASSUMED: 48h weekend event; CONFIRM before kickoff). Freeze 240 min before, demo prep 90 min before. Hours: each of the 4 people about 30 h until the deadline, sleeping in shifts; agents run continuous at night.

## 7. Team size (1-4), each person's strengths, how many computers, and which agent tool each person uses (agy, Claude Code, OpenCode, Codex):
4 humans, 4 computers, 6 agents.
- H1 (David, ASSUMED; integration owner, demo owner): Claude Code + Codex + agy. Runs 2 agents: p1 Claude Code builder (skeleton, ingest, network graph, network API, trace, fieldwork, export, demo data) and p5 Codex integrator (README, demo script, pitch, clean-clone tests, cross-review).
- H2 (name ?): Claude Code + agy. Runs 2 agents: p2 Claude Code builder (evidence contracts, lake, engine, trust, reliability, meters/outages, engine API) and p6 agy verifier (Playwright e2e of the demo path each wave).
- H3 (name ?): agy only. p3 agy builder (React app: map, symbology, panels, search, heatmap, review + ghost diff, dashboard, trace view). Human also does pitch design.
- H4 (name ?): agy only. p4 agy builder (fixtures, scenario factory, evidence generators, evaluation, Gemini parser, /field PWA, Mapillary/OSM). Human also hand-writes realistic Romanian documents.
Strengths: all CS students; Python and React readable by all; nobody is a GIS specialist (domain lives in docs/ref/DOMAIN.md).

## 8. Accounts, API keys and hardware you have (names only, NEVER the secrets):
GitHub accounts (all 4). Claude Code subscriptions (H1, H2). Codex/ChatGPT (H1). Antigravity/agy (all 4). To create: GEMINI_API_KEY (free Google AI Studio key, one per person, because limits are per project), MAPILLARY_TOKEN (free, optional, NICE). No Google Maps API key (deep links only). No paid LLM API keys. No hardware.

## 9. Existing code, templates or starter repo to build on, and the GitHub repo URL (empty private repo, everyone has write access):
No existing code. PPC simplified GIS sample is in hand: goes to data/raw/ppc_sample/ (gitignored, shared via team drive, never committed). Research and mentor notes in docs/ref/. Repo: git@github.com:ioanstefan2020/AI.Pls.Cook.git (https://github.com/ioanstefan2020/AI.Pls.Cook); all 4 have write access.

## 10. What is cut first if time runs short, and what is the fallback demo (video, mock data)?
Cut order: explanations/dark mode → N-1 view → photo vision → Mapillary/OSM → verify buttons → field-check planner → /field PWA → LLM parser → meters/outage analytics → evaluation harness. Never cut: ingest, graph/zones, evidence lake, engine, trust, map, review loop, reliability learning, scenario factory, dashboard. Fallback demo: the "mini town" fixture instead of the real sample, LLM_MODE=replay (no API key), and a recorded video of the demo path made during demo prep.
