# Entry points of the project. Run `make help` to list them.
# Recipe lines MUST start with a TAB, not spaces.
.PHONY: help install data pipeline mlflow-ui tune test lint format

help:
	@echo "make install  - create .venv and install the locked dependencies (uv sync --extra train)"
	@echo "make data     - generate data/raw/customers.csv (5000 customers, seed 42)"
	@echo "make pipeline - run the DVC pipeline (prepare, train, evaluate) and show the metrics"
	@echo "make mlflow-ui - open the MLflow UI on http://localhost:5000"
	@echo "make tune     - hyperparameter search with Optuna (20 trials)"
	@echo "make test     - run the test suite"
	@echo "make lint     - check style and formatting (ruff)"
	@echo "make format   - fix style and formatting (ruff)"

install: ## Create the virtual environment with every dependency
	uv sync --extra train
	uv run pre-commit install

data:
	uv run python -m churn.data --n 5000 --seed 42 --out data/raw/customers.csv

pipeline: ## Run the DVC pipeline: prepare, train and evaluate
	uv run dvc repro
	uv run dvc metrics show

mlflow-ui: ## Open the MLflow UI on http://localhost:5000
	uv run mlflow ui --backend-store-uri sqlite:///mlflow.db --port 5000

tune: ## Hyperparameter search with Optuna (20 trials)
	uv run python -m churn.tune --trials 20

test: ## Run the test suite
	uv run pytest

lint: ## Check style and formatting, change nothing
	uv run ruff check .
	uv run ruff format --check .

format: ## Fix style and formatting
	uv run ruff check --fix .
	uv run ruff format .
