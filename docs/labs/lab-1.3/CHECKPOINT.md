# Lab 1.3 - Checkpoint
- [x] `uv run pytest` passes (16 or more tests). Proof: `28 passed, 2 skipped` (2026-12-18).
- [x] `make test` passes and `make lint` reports nothing. Proof: `ruff check` -> `All checks passed!`, `ruff format --check` -> `5 files already formatted`.
- [x] `git commit` runs the pre-commit hooks. Proof: `.pre-commit-config.yaml` (whitespace, YAML, large files, ruff), installed with `uv run pre-commit install`.
- [x] Advanced: Hypothesis properties and coverage report. Proof: `tests/test_properties.py`, coverage 77 % (commit `39c8200`).
