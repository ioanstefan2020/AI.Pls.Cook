---
name: change-request
description: "Use when a requirement, rule or bug report is added, changed or dropped after planning, or a feature is added. Log it before any code."
---
1. Restate in one line what you understood, in the human's own words. Ask only if it is ambiguous.
2. Ledger first: python3 tools/ledger.py add --text "<literal request>" --source "injection <date>" --tasks <ids>. If it changes a decision, add a new row to docs/DECISIONS.md and mark the old one superseded.
3. Add backlog tasks: size, owned files, an acceptance command that FAILS without the feature, and for M and L a running-system check. Update docs/PLAN.md.
4. Impact: files, contracts, data, docs.
5. Commit the plan change alone ("docs: change request R-xx") before any code.
6. Tests first (tdd), then the normal pipeline.
7. Substitution check at the end: does the code do literally what was asked? ("per-org 600 requests per minute with a reset header" is not queue backpressure.) If it differs, mark the requirement `deviated`, say so, never swap silently.
8. Rules (maximum file lines, no paid services, coverage floor): enforce them mechanically (kit.json rules, a lint or CI step), not from memory.
9. Bug report: reproduce, regression test, root cause (debug-loop). Ledger row with source "bug report".

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
