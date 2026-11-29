.PHONY: setup start stop test lint dbt-build clean

setup: ## Install Python dependencies in a local virtual environment
	python3 -m venv .venv
	. .venv/bin/activate && pip install --upgrade pip
	. .venv/bin/activate && pip install -r requirements.txt

start: ## Start local services defined in docker-compose.yml
	docker compose up -d

stop: ## Stop local services
	docker compose down

test: ## Run the Python test suite
	. .venv/bin/activate && pytest -v

lint: ## Run Ruff static analysis and format check
	. .venv/bin/activate && ruff check src tests scripts airflow
	. .venv/bin/activate && ruff format --check src tests scripts airflow

dbt-build: ## Load the sample data, then build and test every dbt model (same steps as CI)
	. .venv/bin/activate && python scripts/ingest_sample_data.py
	. .venv/bin/activate && dbt build --project-dir dbt --profiles-dir dbt

clean: ## Remove caches, virtual environment, and Docker volumes
	rm -rf .venv .pytest_cache .ruff_cache
	docker compose down -v
