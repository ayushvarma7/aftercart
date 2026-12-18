PY := .venv/bin/python
PIP := .venv/bin/pip
BIN := ../.venv/bin
API_PORT ?= 8000
LOAD_PORT ?= 8010
LOAD_DB := /tmp/tme-load-$(shell date +%s).db

.PHONY: setup data train train-gbm abtest results chaos soak test gates lint typecheck imports gate-model gate-perf gate-web \
        experiments ope openapi serve web web-install load e2e docker screenshots

setup:
	test -d .venv || python3.12 -m venv .venv || python3 -m venv .venv
	$(PIP) install -q --upgrade pip
	$(PIP) install -q -r backend/requirements-dev.txt
	$(PIP) install -q -e backend --no-deps

data:
	cd backend && $(BIN)/python -m tme_data.build --datacard ../docs/DATA_CARD.md

train:
	cd backend && $(BIN)/python scripts/train_lr.py --seed 21 --n-train 60000

train-gbm:
	cd backend && $(BIN)/python scripts/train_gbm.py --seed 21 --n-train 60000

abtest:
	cd backend && $(BIN)/python scripts/run_abtest.py --n-max 8000

results:
	cd backend && $(BIN)/python scripts/run_funnel.py --n 10000 --seeds 31 32 33 34 35 --policy lin_ts
	cd backend && $(BIN)/python scripts/run_phase4.py --n 10000
	$(MAKE) abtest
	cd backend && $(BIN)/python scripts/build_results.py

lint:
	cd backend && $(BIN)/ruff check . && $(BIN)/ruff format --check .

typecheck:
	cd backend && $(BIN)/mypy src

imports:
	cd backend && $(BIN)/lint-imports

chaos:
	cd backend && $(BIN)/pytest -q -m chaos tests/chaos

soak:
	cd backend && SOAK_SECONDS=600 $(BIN)/pytest -q -m soak tests/soak

test:
	cd backend && $(BIN)/pytest -q -m "not gate and not chaos and not soak" --cov

# Fixed-seed 20k crowd sim: learned policies must beat random and popularity (paired 95% CI excludes zero)
gate-model:
	cd backend && $(BIN)/pytest -q -m gate tests/gates

# 200 RPS x 30 s against a throwaway server; p95 /v1/decide must be <= 50 ms
gate-perf:
	@TME_DB=$(LOAD_DB) TME_RATE_SHOPPER=500 TME_BURST_SHOPPER=1000 $(PY) -m uvicorn tme_server.main:build_app --factory \
	  --port $(LOAD_PORT) --app-dir backend/src > /tmp/tme-load-server.log 2>&1 & echo $$! > /tmp/tme-load.pid
	@for i in $$(seq 1 40); do curl -sf http://127.0.0.1:$(LOAD_PORT)/v1/health >/dev/null && break; sleep 0.5; done
	@$(PY) load/loadtest.py --url http://127.0.0.1:$(LOAD_PORT) --rps 200 --seconds 30 --p95-ms 50 \
	  --out reports/load.json; s=$$?; kill $$(cat /tmp/tme-load.pid) 2>/dev/null; exit $$s

load: gate-perf

web-install:
	cd web && npm ci

gate-web:
	cd web && npm run typecheck && npm run lint && npm run format:check && npm test

e2e:
	cd web && npx playwright install chromium && npm run e2e

gates: lint typecheck imports test gate-model gate-perf gate-web

experiments:
	cd backend && $(BIN)/python scripts/run_comparison.py --policies random popularity logistic eps_greedy lin_ts lin_ts_cold lin_ts_discounted --n 40000 --offset 60000 --seed 31
	cd backend && $(BIN)/python scripts/run_experiments.py --seed 41 --n 40000 --offset 60000 --out ../reports/experiments.json

ope:
	cd backend && $(BIN)/python scripts/run_ope.py --n 40000 --offset 60000 --seed 51 --out ../reports/ope.json
	@echo "Optional Open Bandit validation (own venv, pulls in torch):"
	@echo "  python3.12 -m venv .venv-ope && .venv-ope/bin/pip install -r backend/requirements-ope.txt"
	@echo "  cd backend && PYTHONPATH=src ../.venv-ope/bin/python scripts/ope_obd.py --out ../reports/ope.json"

openapi:
	cd backend && $(BIN)/python scripts/export_openapi.py
	cd web && npm run gen:api && npx prettier --write src/api/openapi.json src/api/schema.ts

serve:
	$(PY) -m uvicorn tme_server.main:build_app --factory --port $(API_PORT) --app-dir backend/src

web:
	cd web && npm run dev

docker:
	docker compose build

# Regenerate docs/img (full-size shots and slides) with Playwright, then build the README carousel.
screenshots:
	rm -f /tmp/tme-e2e.db
	cd web && SHOTS=1 npx playwright test e2e/screenshots.spec.ts --project=desktop
	$(PY) backend/scripts/make_carousel.py
