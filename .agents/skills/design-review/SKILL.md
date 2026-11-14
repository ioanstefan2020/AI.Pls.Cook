---
name: design-review
description: "Use when designing or reviewing structure: boundaries, data model, failure modes, scaling. Writes ARCHITECTURE or an ADR."
---
Check: clear module boundaries and dependency direction, data model and ownership, failure modes and recovery, how the system scales and where it breaks first, how a new feature plugs in, observability (logs, metrics), simplicity (cut anything not needed by the current goal), and the complexity level chosen at tailoring.
Output: a short ARCHITECTURE.md section (diagram in ASCII or mermaid) plus a list of risks. Record significant choices in docs/DECISIONS.md.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
