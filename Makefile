.PHONY: setup start stop test lint dbt-build data-dictionary wiki-preview dashboard airflow-test clean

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
	. .venv/bin/activate && ruff check src tests scripts airflow dashboard
	. .venv/bin/activate && ruff format --check src tests scripts airflow dashboard

dbt-build: ## Load the sample data, check source freshness, build and test every dbt model, score anomalies, rebuild the anomaly mart (same steps as CI)
	. .venv/bin/activate && python scripts/ingest_sample_data.py
	. .venv/bin/activate && dbt source freshness --project-dir dbt --profiles-dir dbt --select source:raw --exclude source:raw.anomaly_scores
	. .venv/bin/activate && dbt build --project-dir dbt --profiles-dir dbt
	. .venv/bin/activate && python scripts/score_anomalies.py
	. .venv/bin/activate && dbt source freshness --project-dir dbt --profiles-dir dbt --select source:raw.anomaly_scores
	. .venv/bin/activate && dbt build --project-dir dbt --profiles-dir dbt --select stg_anomaly_scores+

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
	rm -rf .venv .venv-airflow .pytest_cache .ruff_cache .wiki-preview
	docker compose down -v
