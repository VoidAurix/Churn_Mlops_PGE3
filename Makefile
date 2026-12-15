# Entry points of the project. Run `make help` to list them.
# Recipe lines MUST start with a TAB, not spaces.
.PHONY: help install data pipeline serve mlflow-ui tune register promote export test lint format docker-build docker-run up down

help:
	@echo "make install  - create .venv and install the locked dependencies (uv sync --extra train)"
	@echo "make data     - generate data/raw/customers.csv (5000 customers, seed 42)"
	@echo "make pipeline - run the DVC pipeline (prepare, train, evaluate) and show the metrics"
	@echo "make serve    - run the API locally on http://localhost:8000/docs"
	@echo "make mlflow-ui - open the MLflow UI on http://localhost:5000"
	@echo "make tune     - hyperparameter search with Optuna (20 trials)"
	@echo "make register - register the last trained model as @challenger"
	@echo "make promote  - promote @challenger to @champion if it is better"
	@echo "make export   - export @champion to models/champion"
	@echo "make test     - run the test suite"
	@echo "make lint     - check style and formatting (ruff)"
	@echo "make format   - fix style and formatting (ruff)"
	@echo "make docker-build - build the serving image churn-api:local (champion model)"
	@echo "make docker-run   - run the serving image on http://localhost:8000"
	@echo "make up       - start API + Prometheus + Grafana"
	@echo "make down     - stop the stack"

install: ## Create the virtual environment with every dependency
	uv sync --extra train
	uv run pre-commit install

data:
	uv run python -m churn.data --n 5000 --seed 42 --out data/raw/customers.csv

pipeline: ## Run the DVC pipeline: prepare, train and evaluate
	uv run dvc repro
	uv run dvc metrics show

serve: ## Run the API locally with auto-reload on http://localhost:8000/docs
	MODEL_PATH=models/champion/model.joblib PREDICTION_LOG=logs/predictions.jsonl \
	uv run uvicorn churn.api:app --reload --port 8000

mlflow-ui: ## Open the MLflow UI on http://localhost:5000
	uv run mlflow ui --backend-store-uri sqlite:///mlflow.db --port 5000

tune: ## Hyperparameter search with Optuna (20 trials)
	uv run python -m churn.tune --trials 20

# The life of a model: register (challenger), promote (champion), export (serving).
register: ## Register the last trained model as @challenger
	uv run python -m churn.registry register

promote: ## Promote @challenger to @champion if it is better
	uv run python -m churn.registry promote

export: ## Export @champion to models/champion for the serving image
	# models/champion/ is git-ignored: the serving image is built from it
	uv run python -m churn.registry export --alias champion --out models/champion

test: ## Run the test suite
	uv run pytest

lint: ## Check style and formatting, change nothing
	uv run ruff check .
	uv run ruff format --check .

format: ## Fix style and formatting
	uv run ruff check --fix .
	uv run ruff format .

# The tag "local" is the one the Kubernetes manifests use (Lab 3.4).
docker-build: ## Build the serving image with the champion model
	docker build --build-arg MODEL_DIR=models/champion -t churn-api:local .

docker-run: ## Run the serving image on port 8000
	docker run --rm -p 8000:8000 churn-api:local

# logs/ must exist before the bind mount of docker-compose.yml.
# Order-only prerequisite instead of "mkdir -p logs": on Windows, GNU Make runs recipes
# in cmd.exe, where "mkdir -p" fails when the folder exists. Make creates logs/ only if missing.
# Rebuild the API image if needed, run in the background. (No comment at the end of a
# recipe line: cmd.exe would pass it to docker compose as arguments.)
up: | logs ## Start API + Prometheus + Grafana
	docker compose up --build -d

# Stop and remove the containers (the data of logs/ stays).
down: ## Stop the stack
	docker compose down

logs:
	mkdir logs
