---
name: deep-interview
description: "Use when requirements or decisions are unclear, when tailoring, or on grill me. One question at a time, options, a recommendation."
---
1. Ask ONE question at a time (batch only trivial independent ones).
2. Each question: why it matters (1 line), 2-4 options with one-line consequences, your recommended option with the reason, and "other".
3. Never assume. If the answer can be looked up (docs, repo, web), look it up first with skill decide-with-research, then ask with the findings.
4. Record every answer at once in docs/DECISIONS.md: id | question | answer | date | source. Also log every question in docs/DISCOVERY.md: id | question | why asked | answer | research-driven (yes or no) | what it affects. Anything you must assume goes there as A-xx and is shown to the human at LOCK.
5. Lists are asked in full and each item becomes its own requirement (every page, role, rule type, device type).
6. Ask the questions that break demos: OS, ports already in use (3000, 8000, 5432, 1883 ...), Docker available or not, runtime versions, offline needs.
7. Ask for measurable targets (lines of code, pages, features, performance numbers) and rules (file size, coverage). Record them. A size or breadth target means STYLE ponytail must be lite or off.
8. Stop when every decision needed to start is answered. Show a decision table and wait for explicit confirmation.
9. AUTONOMY defaults (AGENTS.md line 3, unattended runs only): do not wait. Take the recommended option for each question, log it as A-xx in docs/DISCOVERY.md with the alternative you did not take and the risk, and show the full assumption table first in the next report. Never use it for anything destructive, paid or secret.
Cover, in this order: goal and success criteria; users; scope and non-goals; constraints (deadline, team, hardware, budget, offline, platform); stack (language, framework, data, auth, hosting, CI); architecture and complexity level; quality bar (tests, lint, CI, observability, docs); targets and environment; process (solo or team, parallelism); learning goals (LEARN) or demo plan (BUILD); agents, skills and MCP needs; token and cost policy.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
