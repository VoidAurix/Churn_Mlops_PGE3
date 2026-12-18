# Lab 2.3 – Tune, test and price the model

## Setup
Copied `lab2/lab-2.2` (without `.venv`), `uv sync --extra train`, `uv run pytest` → 27 passed, `dvc repro` → up to date, `mlflow.db` exists.

## Step 1 – Optuna (smoke test)
`uv add --optional train "optuna>=4.0"` (installed optuna 5.1.0). Wrote `src/churn/tune.py`.
`uv run python -m churn.tune --trials 5`:
```
best cv_roc_auc=0.8243 with {'model': 'logistic_regression', 'logistic_regression': {'C': 2.9154431891537547}}
```
Same as the page. The parent run `optuna-search` has 5 nested trial runs in the `churn-tuning` experiment.

## Step 2 – full search
`uv run python -m churn.tune --trials 20`:
```
best cv_roc_auc=0.8244 with {'model': 'logistic_regression', 'logistic_regression': {'C': 2.1902312868356515}}
```
`reports/best_params.yaml`:
```yaml
train:
  logistic_regression:
    C: 2.1902312868356515
  model: logistic_regression
```
**Q1: How many trials chose each algorithm? Why does TPE pick logistic regression more and more?**
14 logistic regression, 6 random forest (counted with `mlflow.search_runs` on `churn-tuning`).
Order: `RF LR RF LR RF RF RF LR LR RF LR LR LR LR LR LR LR LR LR LR`: after trial 10, only LR.
TPE samples more where good scores were found. LR scores are always higher (best 0.8244, mean 0.8231) than RF (best 0.8108, mean 0.8073), so TPE moves to LR.

**Q2: Best C ≈ 2.2 vs default C = 1.0 (0.8243). Worth changing?**
No. The gain is 0.0001, much smaller than the CV noise (std between folds ≈ 0.01). Keep the simple default value. The real finding is that logistic regression beats the forest.

## Step 3 – model tests
`tests/test_model.py` (quality gate, baseline, valid probabilities, invariance to customer id, direction for support calls and contract, robustness to missing `total_charges`).
`uv run pytest tests/test_model.py -v` → `7 passed`.

## Step 4 – catch a bug the metrics would hide
Removed `"contract"` from `CATEGORICAL_FEATURES`:
```
FAILED tests/test_model.py::test_model_beats_the_quality_gate - assert 0.7229...
FAILED tests/test_model.py::test_two_year_contract_lowers_churn_risk - assert...
2 failed, 5 passed
```
**Explanation:** the model no longer sees the contract type, its strongest signal. The quality gate only says "the model got worse" (0.72 < 0.75). The behavioural test says *why*: a two-year contract no longer lowers the risk, so we know contract is missing. Restored the file after.

## Step 5 – slice test
Added `test_no_large_gap_between_seniors_and_others` (ROC AUC gap between seniors and others must be under 0.10).
On the fixture: seniors (154 customers) 0.8077, others 0.8177 → gap ≈ −0.01, test passes.
The senior slice is small (~150 customers), so its AUC is noisy. For small slices we should look at confidence intervals (bootstrap), not one number.

Added the `tune` target to the Makefile. `uv run pytest` → `35 passed`.

## Advanced steps (skipped)
- **Step 2 extra (nested CV):** `nested.py` with GridSearchCV inside cross_val_score; the page expects `nested ROC AUC: 0.8235 +/- 0.015`, a fair estimate of the tuned model.
- **Step 6:** print the logistic regression coefficients (two-year contract −1.13, tenure −1.00, month-to-month +1.24) to see the direction behind each directional test.
- **Step 7:** equal-opportunity test: recall gap between senior and non-senior churners < 0.10.
- **Step 8:** `business.py`: calibration (Brier, ECE), profit curve and a call list limited by the team's capacity, written to `reports/business.json`.
- **Step 9:** `explain.py`: permutation importance (global) + SHAP for one customer.

## Checkpoint
- [x] `churn-tuning` has a parent run `optuna-search` with 20 nested trials
- [x] `reports/best_params.yaml` exists (git-ignored, like all reports except `metrics.json`)
- [x] `uv run pytest` passes with the model tests and my slice test
