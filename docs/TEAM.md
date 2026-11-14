# Team

Mode: **trunk**. Integration owner: **p1**. Demo owner: **p1**

| person | owns |
|--|--|
| p1 | .env.example, backend/pyproject.toml, backend/uv.lock, backend/.python-version, backend/gridtrust/main.py, backend/gridtrust/api/__init__.py, backend/gridtrust/contracts/network.py, backend/gridtrust/ingest/**, backend/gridtrust/network/**, backend/gridtrust/api/network/**, backend/gridtrust/demo.py, backend/tests/ingest/**, backend/tests/network/**, backend/tests/api_network/**, config/sample_mapping.yaml, Makefile, frontend/package.json, frontend/package-lock.json, frontend/vite.config.ts, frontend/tsconfig*.json, frontend/index.html, docs/research/sample-profile.md, README.md, docs/DEMO.md, docs/PITCH.md, backend/gridtrust/api/config.py, backend/gridtrust/api/gis/**, backend/gridtrust/api/imagery/**, backend/gridtrust/api/route/**, backend/gridtrust/gisio/**, backend/gridtrust/routing/**, backend/tests/gis/**, backend/tests/imagery_api/**, backend/tests/routing/**, backend/gridtrust/engine/**, backend/tests/engine/**, backend/gridtrust/evaluation/**, backend/tests/evaluation/**, config/sources.yaml, frontend/src/app/App.tsx |
| p2 | backend/gridtrust/contracts/evidence.py, backend/gridtrust/lake/**, backend/gridtrust/engine/**, backend/gridtrust/api/engine/**, backend/gridtrust/fieldwork/**, backend/tests/lake/**, backend/tests/engine/**, backend/tests/api_engine/**, backend/tests/fieldwork/**, config/sources.yaml, config/trust.yaml, docker-compose.yml, backend/gridtrust/db/**, backend/tests/db/**, backend/gridtrust/api/fieldwork/**, backend/tests/conftest.py, backend/gridtrust/detection/**, backend/tests/detection/**, config/detection.yaml |
| p3 | frontend/src/app/**, frontend/src/map/**, frontend/src/panels/**, frontend/src/review/**, frontend/src/dashboard/**, frontend/src/api/**, frontend/src/main.tsx, frontend/public/mock/**, frontend/src/imagery/**, frontend/src/upload/** |
| p4 | backend/gridtrust/sources/**, backend/gridtrust/scenarios/**, backend/gridtrust/evaluation/**, backend/tests/sources/**, backend/tests/scenarios/**, backend/tests/evaluation/**, config/scenarios.yaml, data/fixtures/**, data/cache/llm/**, frontend/src/field/**, backend/gridtrust/api/evaluation/**, tests/e2e/**, backend/tests/sources_imagery/**, tests/e2e/** |

Shared (anyone may edit, small and often): docs/**, README.md, kit.json, .kit/**, .gitattributes, .gitignore, AGENTS.md, CLAUDE.md, .agents/**, .opencode/**, .claude/**, .mcp.json, opencode.json

Rules: everybody works on main inside their own paths. Every commit is shipped to the remote by a hook (`team.py ship`).
Tasks are fixed in `.kit/tasks.json`; start one with `team.py start`, finish with `team.py done` (that tells the others what it unlocks).
Talk through `team.py say` and read with `team.py inbox` (files in docs/comms/, one per person, never edited by anyone else).
Interfaces live in docs/CONTRACTS.md and change only by agreement. Dependency manifests (package.json, requirements.txt) belong to the person who owns the skeleton: ask them with `say`.
