---
name: tdd
description: "Use when implementing testable logic or fixing a bug. Red, green, refactor in small steps."
---
1. Write one failing test for the next small behaviour. Run it and confirm it fails for the right reason.
2. Write the minimum code to pass. Run the test.
3. Refactor with tests green. Repeat.
Test public behaviour, not internals. Keep tests fast and deterministic. Isolate time, network and hardware behind fakes. Bug fix = failing regression test first.
A fake behind an interface must pass the same contract tests as the real implementation: run the suite against both when the real one is available, and label what only ran against the fake as FAKE-ONLY. Coverage is a floor, not a goal: also look at tests per module and test lines versus source lines.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
