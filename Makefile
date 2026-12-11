.PHONY: demo setup start stop test coverage lint dbt-build measure data-dictionary wiki-preview dashboard airflow-test clean

# Set NO_DOCKER=1 to run the demo against a PostgreSQL you already run
# yourself (same POSTGRES_* variables as the pipeline).
NO_DOCKER ?= 0

demo: setup ## One command: start PostgreSQL, install dependencies if needed, run the whole pipeline with its checks (same steps as CI)
ifeq ($(NO_DOCKER),0)
	docker compose up -d --wait --wait-timeout 120 postgres
endif
	. .venv/bin/activate && python scripts/wait_for_postgres.py --timeout 60
	$(MAKE) dbt-build
	@echo ""
	@echo "Demo ready: raw data ingested, sources fresh, marts built and tested, anomalies scored."
	@echo "Open the dashboard with: make dashboard   (http://localhost:8501)"
	@echo "Stop PostgreSQL with:    make stop"

setup: .venv/.installed ## Install Python dependencies in a local virtual environment (only when requirements.txt changed)

.venv/.installed: requirements.txt
	python3 -m venv .venv
	. .venv/bin/activate && pip install --upgrade pip
	. .venv/bin/activate && pip install -r requirements.txt
	touch $@

start: ## Start local services defined in docker-compose.yml
	docker compose up -d

stop: ## Stop local services
	docker compose down

test: ## Run the Python test suite
	. .venv/bin/activate && pytest -v

coverage: ## Run the Python test suite with branch coverage of src/factoryflow (fails under the threshold in pyproject.toml)
	. .venv/bin/activate && pytest --cov --cov-report=term-missing:skip-covered

lint: ## Run Ruff static analysis and format check
	. .venv/bin/activate && ruff check src tests scripts airflow dashboard
	. .venv/bin/activate && ruff format --check src tests scripts airflow dashboard

dbt-build: ## Load the sample data, check source freshness, build and test every dbt model, score anomalies, rebuild the anomaly mart (same steps as CI)
	. .venv/bin/activate && python scripts/ingest_sample_data.py
	. .venv/bin/activate && dbt source freshness --project-dir dbt --profiles-dir dbt --select source:raw --exclude source:raw.anomaly_scores
	. .venv/bin/activate && dbt build --project-dir dbt --profiles-dir dbt
	. .venv/bin/activate && python scripts/score_anomalies.py
	. .venv/bin/activate && dbt source freshness --project-dir dbt --profiles-dir dbt --select source:raw.anomaly_scores
	. .venv/bin/activate && dbt build --project-dir dbt --profiles-dir dbt --select stg_anomaly_scores+

measure: ## Run the pipeline again and print measured durations, dbt node counts, row counts and pytest totals (docs/results.md)
	. .venv/bin/activate && python scripts/measure_pipeline.py --pytest

data-dictionary: ## Regenerate docs/data-dictionary.md from the dbt artifacts (run dbt-build first)
	. .venv/bin/activate && dbt docs generate --project-dir dbt --profiles-dir dbt
	. .venv/bin/activate && python scripts/build_data_dictionary.py

wiki-preview: ## Generate the GitHub wiki pages from docs/wiki/ into .wiki-preview/ (what the Wiki workflow publishes)
	. .venv/bin/activate && python scripts/build_wiki.py .wiki-preview --repo chicwww/factoryflow-data-platform

dashboard: ## Open the Streamlit dashboard on http://localhost:8501 (reads the marts only; run dbt-build first)
	. .venv/bin/activate && streamlit run dashboard/app.py

PYTHON_MINOR := $(shell python3 -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
AIRFLOW_CONSTRAINTS = https://raw.githubusercontent.com/apache/airflow/constraints-3.4.0/constraints-$(PYTHON_MINOR).txt

airflow-test: ## Install Airflow 3.4.0 in .venv-airflow and run the DAG loading tests (same as CI)
	python3 -m venv .venv-airflow
	. .venv-airflow/bin/activate && pip install -r requirements-airflow.txt --constraint $(AIRFLOW_CONSTRAINTS)
	. .venv-airflow/bin/activate && python airflow/dags/factoryflow_pipeline.py
	. .venv-airflow/bin/activate && pytest -v tests/test_airflow_dag.py

clean: ## Remove caches, virtual environment, and Docker volumes
	rm -rf .venv .venv-airflow .pytest_cache .ruff_cache .wiki-preview .coverage
	docker compose down -v
