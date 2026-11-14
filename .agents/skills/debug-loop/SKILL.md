---
name: debug-loop
description: "Use when a test fails, a bug is reported or a fix failed twice. Root-cause loop that stops after three failed attempts."
---
0. Verify before you change anything. Is it the code, the environment or the data? Check versions, env vars, ports and services, toolchain, drivers and permissions, connected hardware, disk space. Write down what is VERIFIED and what is only assumed.
1. Reproduce with the smallest command and keep the exact failing output. If it cannot be reproduced, say so and stop.
2. Ask what changed (git diff, git log). Bisect when the cause is unclear.
3. One hypothesis at a time plus the cheapest check that could disprove it. Check before changing code.
4. Smallest fix plus a regression test that fails before and passes after.
5. Same symptom after 3 attempts: stop. Report tried, ruled out, remaining hypotheses and what you need from the human.
6. Record the bug: LEARN mode in the Bug log of docs/LEARNING.md, BUILD mode as one line in docs/LOG.md.
Hardware symptoms: list what the human can measure instead of guessing in code (hw-verify).

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
