# Lab 1.1 - Checkpoint
- [x] `make install && make data && make train` works and prints identical metrics twice. Proof: two runs gave `roc_auc=0.8428 accuracy=0.7940 baseline_accuracy=0.7270` (2026-11-28).
- [x] `git status` clean; `git ls-files` has no CSV, `.joblib` or `.venv`. Proof: `git ls-files` lists only code, config, notebook, tests, `uv.lock`.
- [x] `pyproject.toml`, `uv.lock`, `.python-version` committed. Proof: commit `e52c3e2`.
