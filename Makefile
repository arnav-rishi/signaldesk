# SignalDesk - run `make help`. Activate the backend venv first (or set PY / NPM).
PY ?= python
NPM ?= npm

.PHONY: help dev dev-api dev-web test lint types seed snapshot tts-warm analyse demo-cache e2e build

help:
	@echo "make dev | test | lint | types | seed | demo-cache | e2e | build"

dev-api:
	cd backend && $(PY) -m uvicorn app.api.main:app --reload --port 8765

dev-web:
	cd frontend && $(NPM) run dev

dev:  ## API on :8765 and web on :5173 (two terminals: make dev-api / make dev-web)
	@echo "Run 'make dev-api' and 'make dev-web' in two terminals"

test:
	cd backend && $(PY) -m pytest -q
	cd frontend && $(NPM) run test

lint:
	cd backend && $(PY) -m ruff check app tests && $(PY) -m ruff format --check app tests && $(PY) -m mypy app
	cd frontend && $(NPM) run lint && $(NPM) run typecheck

types:  ## Generate frontend/src/types.ts from the FastAPI OpenAPI schema
	cd backend && $(PY) -c "import json; from app.api.main import app; open('../frontend/openapi.json','w').write(json.dumps(app.openapi(), indent=1))"
	cd frontend && npx openapi-typescript openapi.json -o src/types.ts

seed:  ## Fetch live data and analyse all 10 stocks (needs LLM_API_KEY for debate/explainer)
	cd backend && $(PY) -m app.cli analyse

snapshot:  ## Freeze the current database as the boot snapshot (fixtures/seed.db) after a clean `make seed`
	cd backend && $(PY) -m app.cli snapshot

tts-warm:  ## Pre-generate the Gnani voice for every stock (EN + HI) so judge playback is instant
	cd backend && $(PY) -m app.cli tts-warm

demo-cache:  ## Pre-warm the LLM cache with the three Judge Console presets
	cd backend && $(PY) -m app.cli demo-cache

e2e:
	cd frontend && $(NPM) run e2e

build:
	cd frontend && $(NPM) run build
