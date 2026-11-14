---
name: demo-first
description: "Use in BUILD mode for demos, at start and when scope grows. Defines the 60-second demo and keeps it real and runnable."
---
1. Write docs/DEMO.md: what the judges see in order, in 60 seconds, plus the fallback if something fails (recorded video, seeded data).
2. Mark each backlog item DEMO-CRITICAL, NICE or CUT. Build only DEMO-CRITICAL first, as vertical slices; the project must always run with one command.
3. ONE command starts EVERY component (backend, workers, simulator, frontend) with a port fallback and prints the URLs and demo credentials. A demo that needs two terminals is not done.
4. Seed data and demo credentials must pass the system's own validators: add a test that logs in with the documented credentials through the real API.
5. Fill kit.json smoke (cmd, ready_urls, checks) and run python3 tools/smoke.py after every merge to main. It tests a clean clone.
6. Mock what is expensive behind a clear interface and label it FAKE-ONLY in the ledger. Re-check the demo path after every merge.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
