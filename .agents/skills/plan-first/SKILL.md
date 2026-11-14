---
name: plan-first
description: "Use before a non-trivial feature, module or multi-file change. Writes PLAN, ledger and BACKLOG with acceptance checks; skeleton first."
---
1. Restate the goal in 2 lines, list assumptions, ask the human only about risky ones (max 3).
2. Targets: copy every measurable target (lines of code, pages, features, performance numbers) and rule (file size, coverage floor) into docs/PLAN.md and kit.json (targets, rules). Never trade one away silently.
3. Ledger: python3 tools/ledger.py add for every checkable requirement: each sentence of the brief, every agreed answer, every item of a list (each page, role, rule type or device type is its own row). Give each requirement 1-3 keywords (--keywords) and backlog ids (--tasks). Tests are tagged with the requirement id in their names (it("R-007 streams events over SSE")): that is how evidence gets traced. A broad umbrella requirement ("the service works") is created with --umbrella and is the only one that may use a whole-suite check. `python3 tools/ledger.py trace` must show zero unmapped before approval; orphan tasks are extras (step 9).
4. Order: walking skeleton first. The thinnest REAL path through the system (producer, transport, backend, storage, UI), started by ONE command, in milestone 1 or 2. Every later milestone extends it and ends runnable. A fake is allowed only behind an interface and stays FAKE-ONLY until a real-path test exists. Join real parts no later than the first milestone where both ends exist.
5. docs/PLAN.md: Goal / Non-goals / Targets / Architecture (link docs/ARCHITECTURE.md) / Milestones / Acceptance checks as exact commands.
6. docs/BACKLOG.md rows: id | size (XS S M L) | owned files | title | acceptance | status | owner. For M and L the acceptance includes a running-system check (start it, see data arrive), not only unit tests.
7. If the project touches auth, user input, files, network or secrets, add a short threat list: assets, entry points, mitigations.
8. Add a test approach per task (unit, integration, simulation, manual hardware check).
9. Extras: anything not requested goes under "Extras" in PLAN.md and starts only after every requested row is verified, capped at about 10 percent of the size.
10. Stop for approval unless MODE is BUILD and the human said go.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
