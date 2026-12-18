# Lab 2.3 - Checkpoint
- [x] The experiment `churn-tuning` contains a parent run with 20 nested trials. Proof: `mlflow.db` -> parent `optuna-search` with 20 child runs (plus a second 5-trial search from the nested CV / pruning steps).
- [x] `reports/best_params.yaml` exists. Proof: `model: logistic_regression`, `C: 2.19`.
- [x] `uv run pytest` passes with the model tests, including my slice test. Proof: `35 passed` (senior vs others ROC AUC gap < 0.10 in `tests/test_model.py`).
