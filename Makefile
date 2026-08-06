.PHONY: up down install migrate revision dev api mcp worker web test test-int lint fmt types check seed load clean

BACKEND := backend
UV := uv run --project $(BACKEND)

up:
	docker compose up -d
	@echo "waiting for postgres and redis to be healthy..."
	@until [ "$$(docker compose ps --format json postgres | grep -c healthy)" -ge 1 ]; do sleep 1; done
	@echo "ready"

down:
	docker compose down

install:
	cd $(BACKEND) && uv sync --all-extras
	cd web && pnpm install

migrate:
	cd $(BACKEND) && uv run alembic upgrade head

revision:
	cd $(BACKEND) && uv run alembic revision --autogenerate -m "$(m)"

api:
	$(UV) uvicorn diarra.api.main:app --reload --port 8000

mcp:
	$(UV) uvicorn diarra.mcp.main:app --reload --port 8001

worker:
	$(UV) arq diarra.worker.main.WorkerSettings

web:
	cd web && pnpm dev

dev:
	@echo "run 'make api', 'make mcp', 'make worker' and 'make web' in separate terminals"

test:
	$(UV) pytest -q --cov=diarra --cov-report=term-missing $(BACKEND)/tests/unit

test-int:
	$(UV) pytest -q $(BACKEND)/tests/integration

lint:
	$(UV) ruff check $(BACKEND)
	$(UV) ruff format --check $(BACKEND)

fmt:
	$(UV) ruff check --fix $(BACKEND)
	$(UV) ruff format $(BACKEND)

types:
	$(UV) mypy --strict $(BACKEND)/src

check: lint types test

seed:
	$(UV) python -m diarra.scripts.seed

load:
	k6 run scripts/load/read_mix.js

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	rm -rf .pytest_cache .mypy_cache .ruff_cache
