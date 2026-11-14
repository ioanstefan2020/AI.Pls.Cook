MODE: HACKATHON
STYLE: ponytail=lite caveman=off adhd=off

# Project
GridTrust: GIS trust sidecar for PPC. Spec docs/ref/MASTER-PLAN.md
Skills: gridtrust-rules, gis-domain

# Commands (land with T-00; unverified)
test: make test
run: make dev; make demo-data && make demo
lint: make lint

# How we work (timed event: speed and automation first)
- Default agent: orchestrator (Claude Code: the main session). XS and S tasks directly, M and L delegated, qa-tester verifies. No context limit, no handoff, no call budget, no size ceiling: your tool compacts the context itself.
- Team (.kit/team.json exists, also for one person): skill team-build. Agents are p1..pN, each in its own clone with its own PORT (`team.py port`). tools/team.py ships every commit, carries messages (say, inbox, wait), keeps the clock and the modes. Edit only your own paths. Clock phases: build, freeze (only must tasks, fixes, README, demo script), demo (no new code).
- BRANCHES: everybody works on `dev` (`git switch dev`); the hook ships to `origin/dev`. Never commit or push to `main`: p1 promotes `dev` to `main` at verified points (docs/TEAM-UPDATE.md). Database: PostgreSQL + PostGIS via `make db` (Docker).
- MODES (`python3 tools/team.py mode`; the human switches with "continuous" / "interactive", or /continuous, /interactive):
  - interactive (default): never stop between tasks; end your turn ONLY with a `QUESTION:` (after the other ready tasks), with `STUCK:` (same failure after 3 different attempts) or when `team.py finished` exits 0 and the final report is written.
  - continuous: never ask in chat. Record each question with `team.py ask --task T-xx` (queued, that task is parked), take the safe default (`note.py assume`) or go on with other tasks. End only when finished, STUCK, or nothing workable is left; then list the queued questions. Back to interactive: ask all queued questions in ONE message.
  - "pause" or /pause: `team.py loop off`, finish the step, report. Resume: team-build.
- State lives in files and git, not in memory: docs/PLAN-SPLIT.md, CONTRACTS.md, PLAN.md, BACKLOG.md, DECISIONS.md, LOG.md, DEMO.md. After a compaction re-read PLAN-SPLIT and CONTRACTS, run `team.py inbox` and `team.py next`.
- Speed: vertical slices, the project always runs with one command, demo path first (demo-first). Behind schedule: skill scope-cut.

# Hard rules
1. Smallest complete change (ponytail). No new dependency without a one-line reason. No unrequested refactors.
2. Never say done, fixed or works without evidence (verify-done). Never edit or skip a test to make it pass.
3. Never claim hardware behaviour unless the human confirmed it: "simulated only" or "needs hardware check".
4. Never invent APIs, pins, versions or citations. Unsure: UNVERIFIED, then check docs or search.
5. Same symptom: 3 different attempts, then `STUCK:` or a `QUESTION:` (skill debug-loop).
6. Commit after every green step (the hook ships it). Never commit secrets; use env vars. Nothing destructive unasked.
7. No assumptions about what the human wants: research it; a safe reversible default exists: take it and `python3 tools/note.py assume "what" "why" "risk"`; none: a question (per MODE).
8. Requirements live in the ledger. Mark work `claimed`; only `ledger.py verify` verifies. Wave end: skill final-gate; fix gaps yourself. Never write complete or production-ready while a gap or an unmeasured number stands.
9. A new or changed requirement mid-run goes through skill change-request before code.
10. Evidence is REAL, FAKE-ONLY, MOCKED or UNTESTED: passing unit tests do not prove the system runs; start it and look.

# Memory
- Session start: docs/USER.md (if present), docs/MEMORY.md, docs/LOG.md, PLAN, BACKLOG; orchestrator also `python3 tools/ledger.py summary`.
- When the human corrects you, append one line to docs/MEMORY.md.

# Style
- Apply the STYLE line at session start by loading each skill that is on. Style never changes code, commands, paths or errors; text written to files stays plain and complete.
- Search first, read only the needed ranges. Never read tools/*.py (run with --help). Append notes with tools/note.py.

# Self-improvement
A skill or agent misled you: one line in docs/skill-feedback.md (skill | problem | fix idea). The integration owner runs skill-evolve at each wave end. A pattern you repeat 3 times: skill-forge makes it a project skill. Edit skills in .agents/skills, agents in .kit/agents-src, then `python3 tools/gen.py` (rewrites every tool's copy).

# Index
Agents: .kit/agents-src (source) -> .agents/agents (agy), .opencode/agents (OpenCode), .claude/agents (Claude Code). Skills: .agents/skills (mirrored to .claude/skills). Library: python3 tools/lib.py list.
