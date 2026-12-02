# DevOps course project - common commands.
# Usage: make help

VENV := .venv
PY := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
RUFF := $(VENV)/bin/ruff
PYTEST := $(VENV)/bin/pytest
UVICORN := $(VENV)/bin/uvicorn
PIP_COMPILE := $(VENV)/bin/pip-compile

HOST ?= 127.0.0.1
PORT ?= 8000

.DEFAULT_GOAL := help
APP_HOST ?= $(HOST)
APP_PORT ?= $(PORT)
LOG_LEVEL ?= info
PROMETHEUS_PORT ?= 9090
GRAFANA_PORT ?= 3000

.PHONY: help venv install lock lint fmt fmt-check test cov run dev check clean smoke load

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-12s %s\n", $$1, $$2}'

venv: ## Create virtual environment if missing
	test -d $(VENV) || python3 -m venv $(VENV)

install: venv ## Install project with dev dependencies (editable)
	$(PIP) install -c requirements-dev.lock -e ".[dev]"
	$(PIP) check

lock: ## Compile pinned dependency locks with pip-tools
	$(PIP_COMPILE) --quiet --strip-extras --output-file requirements.lock pyproject.toml
	$(PIP_COMPILE) --quiet --strip-extras --extra dev --output-file requirements-dev.lock pyproject.toml

lint: ## Static analysis with Ruff
	$(RUFF) check .

fmt: ## Auto-format code with Ruff
	$(RUFF) format .

fmt-check: ## Check formatting without modifying files
	$(RUFF) format --check .

test: ## Run tests
	$(PYTEST)

cov: ## Run tests with coverage report
	$(PYTEST) --cov=app --cov-report=term-missing --cov-report=xml

run: ## Start API (single worker: required by prometheus-client)
	APP_HOST="$(APP_HOST)" APP_PORT="$(APP_PORT)" LOG_LEVEL="$(LOG_LEVEL)" $(PY) -m app

dev: ## Start API with autoreload for development
	$(UVICORN) app.main:app --host "$(APP_HOST)" --port "$(APP_PORT)" --log-level "$(LOG_LEVEL)" --reload

check: lint fmt-check test ## Run everything that CI runs

smoke: ## Verify deployed API, Prometheus and Grafana
	bash scripts/smoke.sh --monitoring --base-url "http://127.0.0.1:$(APP_PORT)" \
		--prometheus-url "http://127.0.0.1:$(PROMETHEUS_PORT)" --grafana-url "http://127.0.0.1:$(GRAFANA_PORT)"

load: ## Run the bounded 60-second k6 scenario against localhost
	mkdir -p loadtest/results/local
	APP_PORT="$(APP_PORT)" RESULT_DIR=loadtest/results/local k6 run loadtest/k6/scenario.js

clean: ## Remove caches and local reports
	rm -rf .pytest_cache .ruff_cache htmlcov .coverage coverage.xml junit.xml
	find app tests -type d -name __pycache__ -exec rm -rf {} +
