---
name: code-review
description: "Use when reviewing a diff or finished task. Severity-ranked findings, read-only."
---
Review order: correctness and edge cases, error handling, tests (do they fail when the code is wrong?), readability and naming, duplication and coupling, performance hot spots, security basics, docs.
Output at most 20 findings: BLOCKER / MAJOR / MINOR / NIT, each with file:line, the problem and a concrete fix. No style bikeshedding beyond the project linter. End with PASS or CHANGES NEEDED.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
