# Entry points of the project. Run `make help` to list them.
# Recipe lines MUST start with a TAB, not spaces.
.PHONY: help install data train test lint format

help:
	@echo "make install  - create .venv and install the locked dependencies (uv sync --extra train)"
	@echo "make data     - generate data/raw/customers.csv (5000 customers, seed 42)"
	@echo "make train    - prepare the train/test split, then train and evaluate the model"
	@echo "make test     - run the test suite"
	@echo "make lint     - check style and formatting (ruff)"
	@echo "make format   - fix style and formatting (ruff)"

install: ## Create the virtual environment with every dependency
	uv sync --extra train
	uv run pre-commit install

data:
	uv run python -m churn.data --n 5000 --seed 42 --out data/raw/customers.csv

train:
	uv run python -m churn.prepare
	uv run python -m churn.train

test: ## Run the test suite
	uv run pytest

lint: ## Check style and formatting, change nothing
	uv run ruff check .
	uv run ruff format --check .

format: ## Fix style and formatting
	uv run ruff check --fix .
	uv run ruff format .
