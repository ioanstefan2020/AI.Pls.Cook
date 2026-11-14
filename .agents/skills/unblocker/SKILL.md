---
name: unblocker
description: "Use when your role is unblocker or a task needs a sponsor API, SDK or hardware: reads the docs, writes mocks and fixtures so nobody waits."
---
You remove waiting. Your files: `mocks/**`, `fixtures/**`, `docs/research/api/**`. Builders use your mocks until the real thing works.
1. First task: for every external thing in docs/PLAN.md (sponsor API, SDK, model API, hardware, data set): `docs/research/api/<name>.md` = official docs link and version, auth (env var NAMES only), the 3-5 calls the demo needs with real request/response examples, limits and prices, pitfalls, and one command that proves the key works (`UNVERIFIED` until you ran it; if you have no key, say so with `team.py ask` and go on).
2. Then `mocks/<name>/` (a tiny local server or a module with the same interface) and `fixtures/<name>/*.json` with realistic responses, errors included (rate limit, timeout, empty). The mock must match the shape in docs/CONTRACTS.md exactly; if the real API differs, say so to the contract owner: `team.py say --to all --type info "contract change: ..."`.
3. `team.py say --to all --type info "mock for <name> ready: mocks/<name>, run: <command>"` so builders switch to it at once.
4. When the real API works, add `fixtures` recorded from real calls and a switch (env var `USE_MOCK=1`); the demo path must work with the switch off AND on (fallback demo).
5. Hardware: write a simulator with the same interface and mark `simulated only`; never claim hardware behavior.
6. Ask rather than guess about keys, quotas, accounts, free-tier limits (`team.py ask`, with options and a recommendation).

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
