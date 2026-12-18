PY := .venv/bin/python
PIP := .venv/bin/pip

.PHONY: setup data train test gates lint typecheck

setup:
	test -d .venv || python3.12 -m venv .venv || python3 -m venv .venv
	$(PIP) install -q --upgrade pip
	$(PIP) install -q -r backend/requirements-dev.txt
	$(PIP) install -q -e backend --no-deps

data:
	cd backend && ../$(PY) -m tme_data.build --datacard ../docs/DATA_CARD.md

train:
	cd backend && ../$(PY) scripts/train_lr.py --seed 21 --n-train 60000

lint:
	cd backend && ../.venv/bin/ruff check . && ../.venv/bin/ruff format --check .

typecheck:
	cd backend && ../.venv/bin/mypy src

test:
	cd backend && ../.venv/bin/pytest -q -m "not gate"
