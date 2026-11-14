---
name: decide-with-research
description: "Use when choosing technologies or approaches or checking a claim. Sourced options table, recommendation, logged in DECISIONS."
---
1. State the decision and 3-6 weighted criteria taken from the project constraints.
2. Gather evidence. Official docs first (Context7 MCP for library docs if connected, otherwise web fetch/search), then reputable secondary sources. Note version and date for each source. Never use memory for versions, prices, limits or APIs.
3. Table: option | fit to criteria | cost and complexity | maturity and community | risks | source.
4. Recommend one option, say what would change your mind, mark anything unchecked UNVERIFIED.
5. Return at most 40 lines. The orchestrator presents it to the human as options with a recommended one, then logs the choice in docs/DECISIONS.md.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
