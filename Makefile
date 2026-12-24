.PHONY: install dev test test-unit test-integration test-frontend test-e2e lint typecheck format benchmark demo seed api worker web migrate docs security docker-up docker-down

PYTHON ?= python3

install:
	$(PYTHON) -m pip install -e '.[dev]'

dev:
	docker compose up --build

test test-unit:
	$(PYTHON) -m pytest

test-integration:
	$(PYTHON) -m pytest tests/test_persistence.py tests/test_api.py tests/test_api_extended.py tests/test_api_operations.py

test-frontend:
	cd apps/web && npm run lint && npm run test:unit && npm run build

test-e2e:
	cd apps/web && npm run test:e2e

lint:
	$(PYTHON) -m ruff check contextforge apps scripts tests training

typecheck:
	$(PYTHON) -m mypy contextforge apps training

format:
	$(PYTHON) -m ruff format contextforge apps scripts tests training

demo:
	$(PYTHON) -m contextforge.cli

seed:
	$(PYTHON) scripts/seed_demo.py

benchmark:
	$(PYTHON) scripts/run_benchmark.py

api:
	$(PYTHON) -m uvicorn apps.api.main:app --reload

worker:
	$(PYTHON) -m apps.worker

web:
	cd apps/web && npm run dev

docs:
	@echo "Documentation is maintained in README.md and docs/"

migrate:
	$(PYTHON) -m alembic upgrade head

docker-up:
	docker compose up --build

docker-down:
	docker compose down

security:
	$(PYTHON) -m pip check
	cd apps/web && npm audit --audit-level=high
