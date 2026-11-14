---
name: delegate
description: "Use when handing work to a subagent or running agents in parallel. Sizing rubric, brief template, parallelism rules."
---
Sizing: XS = under 20 lines, one file. S = under 80 lines, up to 3 files. M = more, or a new module or interface. L = cross-cutting, new subsystem, or risky.
XS and S: do them directly (tdd, verify-done, commit). M and L: delegate.
Brief template (paths and facts only, never chat history): Goal / Requirement ids / Read list and "do not explore the repo" / Constraints / Acceptance checks (commands, including a running-system check) / Evidence class required / Out of scope / Report format (at most 25 lines: files changed, commands run with results, open issues).
No call budget in this mode. Parallel: up to kit.json max_parallel engineers, each on its own disjoint files in the same working tree (no worktrees: you integrate and commit once). One owner per file. A subagent that fails twice: try a different approach or the debugger; only a failure that survived 3 attempts becomes a QUESTION to the human.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
