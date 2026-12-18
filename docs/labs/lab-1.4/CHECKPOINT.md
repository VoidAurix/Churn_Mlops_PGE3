# Lab 1.4 / Day 1 - Checkpoint
- [x] Clean structure: `src/churn/`, `tests/`, `pyproject.toml`, `uv.lock`, `params.yaml`.
- [x] `churn.prepare` and `churn.train` run from a fresh clone and print the same ROC AUC twice (0.8428).
- [x] `uv run pytest` passes, including tests that reject invalid data (`test_schema_rejects_invalid_values`, `test_duplicated_ids_break_the_contract`).
- [x] `data/raw/customers.csv` tracked by DVC (md5 `b71192fb...`) and pushed to a DVC remote.
- [x] Git history has meaningful commits: `e52c3e2`, `1ea6de7`, `eef7ef9`, `586f577`, `e09a6d7`, `ade1633`, `93c864f`.
