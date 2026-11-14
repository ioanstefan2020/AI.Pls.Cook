---
name: verify-done
description: "Use before claiming anything is done, fixed or working. Defines the evidence required and its classes."
---
- Run the real build and test commands from AGENTS.md with quiet flags and show the last ~30 lines.
- Classify every piece of evidence: REAL (the real system path: real broker, database, browser), FAKE-ONLY (a fake or in-memory stand-in), MOCKED (network or a dependency mocked, including mocked "e2e" tests), UNTESTED. Unit tests prove a unit, not that the system works. "Works" needs a REAL running-system check: start it, drive it as a user would, look at the stored data. If you cannot, say so.
- A fake is trusted only if it passes the same contract tests as the real thing.
- End with an Evidence block: commands run, results, the evidence class, and what was NOT verified (hardware, network, UI, timing).
- A failing check is reported, never summarized away. Never edit, delete or skip a test to make it pass unless the test is wrong, and say why.
- Never write "approx" for a measured quantity: write the number or "not measured".
- Requirements: you may mark them `claimed` only. `python3 tools/ledger.py verify` runs the check and records the class.
- Fresh-eyes mode (verify step N): do not edit source. Read the acceptance checks in docs/BACKLOG.md, run them, try 2-3 edge cases, answer PASS or FAIL with output.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
