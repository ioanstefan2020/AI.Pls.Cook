---
name: perf-honest
description: "Use when a performance or capacity claim is made or a benchmark is written. Keeps benchmarks honest."
---
- Offered load and measured capacity are separate numbers. A benchmark where the measurement equals the generator's rate measures the generator.
- Drive the real path (the real ingestion entry point and real storage), not a sink or a None callback.
- Report: sustained rate, p50, p95 and p99 end-to-end latency (sent to stored or visible), queue depth, drops, storage lag, CPU and memory, and headroom (the highest rate with zero drops). Run long enough for a steady state (minutes, after a warm-up).
- A claim of "N per second sustained" is shown with a run at 1.5 times N.
- Anything not run is "not measured".

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
