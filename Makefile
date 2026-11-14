# GridTrust. API on $(PORT) (default: team.py port, else 3001); Vite dev on $(PORT)+1000 with /api proxied.
PORT ?= $(shell python3 tools/team.py port 2>/dev/null || echo 3001)
export PORT
VITE_PORT := $(shell echo $$(( $(PORT) + 1000 )))
UV := cd backend && uv run

.PHONY: setup dev api web test lint build demo demo-data e2e eval clean-check

setup: ## install backend + frontend deps
	cd backend && uv sync
	cd frontend && npm install --no-audit --no-fund

backend/.venv: backend/pyproject.toml backend/uv.lock
	cd backend && uv sync
	@touch backend/.venv

frontend/node_modules: frontend/package.json frontend/package-lock.json
	cd frontend && npm install --no-audit --no-fund
	@touch frontend/node_modules

dev: backend/.venv frontend/node_modules ## API (reload) + Vite dev server
	@echo "API http://127.0.0.1:$(PORT)/api/health   UI http://127.0.0.1:$(VITE_PORT)"
	@trap 'kill 0' INT TERM EXIT; \
	  (cd backend && uv run uvicorn gridtrust.main:app --reload --host 0.0.0.0 --port $(PORT)) & \
	  (cd frontend && npx vite --port $(VITE_PORT)) & \
	  wait

api: backend/.venv
	$(UV) uvicorn gridtrust.main:app --reload --host 0.0.0.0 --port $(PORT)

test: backend/.venv frontend/node_modules
	$(UV) pytest
	cd frontend && npx vitest run

lint: backend/.venv frontend/node_modules
	$(UV) ruff check gridtrust tests
	$(UV) ruff format --check gridtrust tests
	cd frontend && npx tsc --noEmit -p tsconfig.json

build: frontend/node_modules
	cd frontend && npx vite build

demo: backend/.venv build ## built frontend + /api in one process on $(PORT)
	@echo "GridTrust demo on http://127.0.0.1:$(PORT)"
	$(UV) uvicorn gridtrust.main:app --host 0.0.0.0 --port $(PORT)

demo-data: backend/.venv ## T-17: ingest + scenario + evidence + engine (fixture fallback)
	$(UV) python -m gridtrust.demo

e2e: frontend/node_modules
	cd tests/e2e && npx playwright test

eval: backend/.venv
	$(UV) python -m gridtrust.evaluation

clean-check: ## real data must never be tracked
	@test -z "$$(git ls-files data/raw data/lake)" && echo "ok: no data/raw or data/lake in git"
