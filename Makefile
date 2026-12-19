PY ?= python

.PHONY: install data features train eval up down test lint

install:
	$(PY) -m pip install -r requirements-dev.txt
	$(PY) -m pip install -e .

# download the dump and turn Posts.xml / Users.xml into parquet with labels
data:
	$(PY) scripts/download_data.py
	$(PY) -m leftopen.data.build

# leakage-safe features + time based split
features:
	$(PY) -m leftopen.features.build

# baselines, logistic regression, LightGBM (validation only)
train:
	$(PY) -m leftopen.models.train

# threshold, calibration, importance, error analysis, final test evaluation
eval:
	$(PY) -m leftopen.evaluation.evaluate
	$(PY) -m leftopen.evaluation.drift
	$(PY) -m leftopen.evaluation.report

up:
	docker compose up --build -d
	docker compose exec api python -m api.seed

down:
	docker compose down

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check .
