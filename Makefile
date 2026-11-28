# Entry points of the project. Run `make help` to list them.
# Recipe lines MUST start with a TAB, not spaces.
.PHONY: help install data train test

help:
	@echo "make install  - create .venv and install the locked dependencies (uv sync)"
	@echo "make data     - generate data/raw/customers.csv (5000 customers, seed 42)"
	@echo "make train    - prepare the train/test split, then train and evaluate the model"
	@echo "make test     - run the test suite"

install:
	uv sync

data:
	uv run python -m churn.data --n 5000 --seed 42 --out data/raw/customers.csv

train:
	uv run python -m churn.prepare
	uv run python -m churn.train

test:
	uv run pytest -q
