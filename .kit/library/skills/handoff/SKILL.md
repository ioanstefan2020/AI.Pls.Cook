---
name: handoff
description: "Use when ending a session, when context is large, or on handoff or wrap up. Updates docs and LOG so a fresh session resumes cheaply."
---
1. Update docs/BACKLOG.md statuses, docs/PLAN.md checkboxes and docs/DECISIONS.md (supersede, do not delete). Requirement statuses change only through python3 tools/ledger.py.
2. Overwrite docs/LOG.md (max 40 lines): Done (verified or only claimed) / Next (ordered, item 1 concrete) / How to run / Open questions / Files touched / Gaps (copy the latest gate's known gaps) / Measured: numbers from tools/gate.py and tools/usage.py (agy transcripts), never estimates; "not measured" when there is no counter.
3. Prune docs/MEMORY.md to at most 40 lines: merge duplicates, drop rules that no longer apply, keep each rule one line with its reason.
4. Commit (git-flow).
5. If docs/skill-feedback.md has entries, run skill-evolve now.
6. Tell the human to start the next session with: "Read AGENTS.md, docs/LOG.md, docs/PLAN.md and docs/BACKLOG.md, then continue with Next item 1."

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
