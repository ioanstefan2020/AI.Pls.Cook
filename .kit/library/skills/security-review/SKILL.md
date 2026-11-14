---
name: security-review
description: "Use at milestones or when code touches auth, input, network, files, secrets or firmware update. Severity-ranked, read-only."
---
Check: secrets in code or history, injection, authentication and authorization, input validation, dependency vulnerabilities (run the ecosystem audit command), unsafe defaults, CORS and headers, file handling, logging of personal data, memory safety (C and C++), crypto misuse. Hardware: debug ports left open, unsigned firmware updates, hard-coded keys.
Credential flows end to end: do the documented seed and demo credentials work through the real API; is a per-device or per-user credential really what the transport or API checks (not one shared secret); does revocation take effect; are default passwords and anonymous access removed outside demos.
Output as in code-review (BLOCKER to NIT, file:line, fix). Write the findings to docs/findings/security-<task>.md. Mark what you could not check.

Feedback: if this skill or agent misled you or fell short, add one line to docs/skill-feedback.md (name | problem | fix idea). Do not edit skills or agents mid-task; skill-evolve applies the fixes at handoff (hackathon: at each wave end, by the integration owner).
