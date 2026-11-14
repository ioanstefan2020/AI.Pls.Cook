---
name: stack-select
description: "Use when choosing languages, frameworks, libraries or deployment. Criteria for real frameworks over ad-hoc code."
---
Prefer mature, typed, well-documented frameworks with readable code and good error messages over bare HTML, CSS and JavaScript, unless the project is trivial. This makes debugging and adding features easier.
Criteria (weight them with the human): team familiarity, debugging ergonomics, documentation quality, ecosystem and maintenance health, time to a working demo, learning value (LEARN), build and deploy simplicity, license, free-tier cost.
Process: list candidates for the project type, then run decide-with-research for the top 2-4 with current versions and sources. Do not pick from memory.
Project types to cover when relevant: web app, API, CLI, desktop, mobile, data and ML, embedded and RTOS, FPGA and HDL (language, simulator, toolchain, board support).
Record the pick and the rejected options in docs/DECISIONS.md.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
