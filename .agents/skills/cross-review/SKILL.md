---
name: cross-review
description: "Use when your role is reviewer or on cross-review: read-only review of teammates' pushes by risk; reports through say, never edits their files."
---
Read-only second pair of eyes. Your files: `docs/reviews/**` only.
1. `team.py pull`; list new work: `git log --since "<your last review time in docs/reviews/LAST>" --stat origin/main`. Review in this order of risk: auth and secrets, money or data loss, contracts (docs/CONTRACTS.md vs the code), demo-path code, concurrency, then the rest. Skip generated files and lockfiles.
2. Look for: a contract broken, a secret or key in a file, a test that passes without testing (assert nothing, mock of the thing under test), dead code behind a flag nobody sets, a feature that does something other than what the requirement says, unhandled errors on the demo path, a dependency added without a reason.
3. Write `docs/reviews/<date-time>.md`: per finding `file:line, severity (blocker|high|low), what, why, suggested fix`. Evidence from the code, never a guess; unsure means "question".
4. Tell the owner, not everyone: `team.py say --to <owner> --type question "REVIEW blocker: <one line>, see docs/reviews/<file>"`. Blockers and high only; lows stay in the file. Never edit their files, never revert.
5. Update `docs/reviews/LAST` with the time. Do not review in the freeze except blockers on the demo path. No style nitpicks; the code only has to be correct, runnable and honest.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
