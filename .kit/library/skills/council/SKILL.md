---
name: council
description: "Use only for high-stakes or hard-to-reverse decisions or when asked for a council. Costs several calls: perspectives, peer review, verdict."
---
1. Write the decision, the options and the constraints (docs/DECISIONS.md) in one brief.
2. Run 3 independent subagents (5 at most) with the same brief and different personas: contrarian (what fails), pragmatist (simplest, cheapest, ships in time), maintainer (debugging and extension later); optional security and learner. They never see each other's answers. Each returns at most 15 lines: pick, reasons, biggest risk.
3. Relabel the answers A, B, C and give them to a fresh reviewer subagent that ranks them and flags errors.
4. You are the chairman: write the verdict, the strongest dissent, what would change your mind, and the cost of being wrong. Present options with a recommendation; the human decides. Log it.
No subagents: run the personas as separate fresh sessions or clearly separated passes, and say independence is weaker.
Cost is 5-8 times one answer. Skip it for reversible choices.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
