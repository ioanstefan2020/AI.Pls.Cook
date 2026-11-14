---
name: final-gate
description: "Use at a wave end and before saying done, a release or a demo. Measured gate; gaps first; fix, do not wait."
---
1. `python3 tools/gate.py gate --name <wave> --run --smoke` (add --wiring when the system has services, workers or handlers). It re-runs every ledger check, so a regression shows as a gap.
2. Requirements: mark work `claimed` only; `ledger.py verify` runs the evidence; the check must name the requirement id (or use --probe with a reason): test -f, make -n and whole-suite runs are refused. Class REAL means the real system path; FAKE-ONLY and MOCKED stay gaps.
3. Substitution check: for each requirement closed, compare the literal request with what the code does. A different feature is a deviation: mark it `deviated` and say so at once.
4. Decision conformance: for every row of docs/DECISIONS.md give grep-able evidence or mark DEVIATION.
5. At the last gate before the deadline (and earlier when time allows) hand the milestone to the auditor subagent (fresh context, adversarial). Fix, run the gate again.
6. Report: Known gaps and untested claims, then Verified (with evidence), then Delivered. Anything unmeasured says "not measured".
7. Integration owner, after the gate: skill-evolve on docs/skill-feedback.md (max 3 small edits, never a safety rule, `python3 tools/gen.py`, commit "chore: evolve skills"); teammates pick the edits up on their next pull.
8. Do NOT wait for an answer: fix every gap you can now (new tasks through change-request, then do them), list the rest in docs/GATES.md and in `team.py say`, and continue. Only a gap that needs a decision from the human becomes a QUESTION.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
