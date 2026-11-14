# GridTrust. API on $(PORT) (default: team.py port, else 3001); Vite dev on $(PORT)+1000 with /api proxied.
PORT ?= $(shell python3 tools/team.py port 2>/dev/null || echo 3001)
export PORT
VITE_PORT := $(shell echo $$(( $(PORT) + 1000 )))
# Postgres+PostGIS per clone (D-36): 54000 + (PORT - 3000); local dev credentials only, bound to localhost.
DB_PORT ?= $(shell echo $$(( 54000 + $(PORT) - 3000 )))
DATABASE_URL ?= postgresql://gridtrust:gridtrust@127.0.0.1:$(DB_PORT)/gridtrust
export DB_PORT DATABASE_URL
UV := cd backend && uv run
# Keys (D-46): MAPILLARY_TOKEN, GOOGLE_MAPS_API_KEY in .env (gitignored, never committed); exported to the API and tools.
ifneq (,$(wildcard .env))
include .env
export $(shell sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/\1/p' .env)
endif

.PHONY: setup db db-down dev api web test lint build demo demo-data e2e eval coverage roads clean-check

setup: ## install backend + frontend deps
	cd backend && uv sync
	cd frontend && npm install --no-audit --no-fund

backend/.venv: backend/pyproject.toml backend/uv.lock
	cd backend && uv sync
	@touch backend/.venv

frontend/node_modules: frontend/package.json frontend/package-lock.json
	cd frontend && npm install --no-audit --no-fund
	@touch frontend/node_modules

dev: backend/.venv frontend/node_modules db ## API (reload) + Vite dev server
	@echo "API http://127.0.0.1:$(PORT)/api/health   UI http://127.0.0.1:$(VITE_PORT)"
	@trap 'kill 0' INT TERM EXIT; \
	  (cd backend && uv run uvicorn gridtrust.main:app --reload --host 0.0.0.0 --port $(PORT)) & \
	  (cd frontend && npx vite --port $(VITE_PORT)) & \
	  wait

db: backend/.venv ## PostgreSQL+PostGIS in Docker on 127.0.0.1:$(DB_PORT), then migrate
	@if [ -f docker-compose.yml ]; then \
	  docker compose up -d --wait db && \
	  if [ -f backend/gridtrust/db/__init__.py ]; then cd backend && uv run python -c "from gridtrust.db import migrate; migrate()"; fi; \
	else echo "db: docker-compose.yml not there yet (T-20); skipping"; fi

db-down:
	docker compose down

api: backend/.venv db
	$(UV) uvicorn gridtrust.main:app --reload --host 0.0.0.0 --port $(PORT)

test: backend/.venv frontend/node_modules db
	$(UV) pytest
	cd frontend && npx vitest run

lint: backend/.venv frontend/node_modules
	$(UV) ruff check gridtrust tests
	$(UV) ruff format --check gridtrust tests
	cd frontend && npx tsc --noEmit -p tsconfig.json

build: frontend/node_modules
	cd frontend && npx vite build

demo: backend/.venv build db ## built frontend + /api in one process on $(PORT)
	@echo "GridTrust demo on http://127.0.0.1:$(PORT)"
	$(UV) uvicorn gridtrust.main:app --host 0.0.0.0 --port $(PORT)

demo-data: backend/.venv db ## T-17: ingest + scenario + evidence + engine (fixture fallback)
	$(UV) python -m gridtrust.demo

demo-real: backend/.venv db ## T-54: real-imagery demo from cached bundle in data/fixtures/real_demo/
	$(UV) python -m gridtrust.demo --real

e2e: frontend/node_modules
	cd tests/e2e && npx playwright test

eval: backend/.venv db
	$(UV) python -m gridtrust.evaluation

eval-real: backend/.venv
	$(UV) python -m gridtrust.evaluation --real

coverage: backend/.venv ## T-50: Mapillary images + pole/street-light features in the demo area and 2 neighbours
	$(UV) python -m gridtrust.gisio.coverage

roads: backend/.venv ## T-53: cache OSM roads (Overpass) for the active network + demo area, for offline routing
	OVERPASS_TIMEOUT_S=25 $(UV) python -m gridtrust.routing.prefetch

clean-check: ## real data must never be tracked
	@test -z "$$(git ls-files data/raw data/lake)" && echo "ok: no data/raw or data/lake in git"
