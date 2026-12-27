.PHONY: help setup test lint format clean download bronze check-hashes silver history smoke docker-build docker-smoke

help: ## List the available commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  %-8s %s\n", $$1, $$2}'

setup: .venv/.installed ## Create .venv and install the pinned dependencies (only when requirements.txt changed)

.venv/.installed: requirements.txt
	python3 -m venv .venv
	. .venv/bin/activate && pip install --upgrade pip
	. .venv/bin/activate && pip install -r requirements.txt
	touch $@

test: setup ## Run the test suite
	. .venv/bin/activate && pytest -v

lint: setup ## Run Ruff static analysis and format check
	. .venv/bin/activate && ruff check src tests scripts
	. .venv/bin/activate && ruff format --check src tests scripts

format: setup ## Format the code with Ruff
	. .venv/bin/activate && ruff format src tests scripts

download: setup ## Download the BAAC files 2019-2025 into data/raw, verified by size and SHA-1
	. .venv/bin/activate && python scripts/download_baac.py

bronze: setup ## Copy the downloaded CSV files into the bronze layer (Parquet, partitioned by year)
	. .venv/bin/activate && python scripts/ingest_bronze.py

check-hashes: setup ## Compare the SHA-1 kept in bronze (_source_sha1) with sources/baac-manifest.csv
	. .venv/bin/activate && python scripts/check_bronze_hashes.py

silver: setup ## Build the typed and cleaned silver layer from bronze (Delta tables, partitioned by year)
	. .venv/bin/activate && python scripts/build_silver.py

history: setup ## Show the Delta history of the silver tables (VACUUM: make history ARGS=--vacuum)
	. .venv/bin/activate && python scripts/delta_history.py $(ARGS)

smoke: setup ## Start Spark locally, aggregate and round-trip a small Parquet file
	. .venv/bin/activate && python scripts/smoke_spark.py

docker-build: ## Build the Docker image (Java 21 + Python + pinned PySpark)
	docker build -t lakehouse-spark:dev .

docker-smoke: docker-build ## Run the smoke test and the test suite inside the container
	docker run --rm lakehouse-spark:dev
	docker run --rm lakehouse-spark:dev pytest -q

clean: ## Remove generated data and caches (keeps .venv)
	find data -mindepth 1 ! -name .gitkeep -exec rm -rf {} +
	rm -rf .pytest_cache .ruff_cache spark-warehouse metastore_db derby.log
