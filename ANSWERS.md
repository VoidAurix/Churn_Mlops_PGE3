# Lab 2.2 – Track, compare and reload with MLflow

## Setup
Copied `lab2/lab-2.1` (without `.venv`), `uv sync --extra train`, `uv run pytest` → 27 passed, `dvc status` → up to date.

## Step 1 – install MLflow
`uv add --optional train "mlflow>=3.18"` → `uv run mlflow --version`: `mlflow, version 3.18.1`.
I also added an `MlflowParams` class to `config.py`, because the strict config rejects unknown sections like the new `mlflow:` one.

## Steps 2–4 – tracked training run
`uv run dvc repro`:
```
train: random_forest cv_roc_auc=0.8085 run_id=8ec6784b45044949b95ee3a72061da33
evaluate: roc_auc=0.8428, f1=0.5463, precision=0.6851, recall=0.4542, accuracy=0.794
```
Same metrics as Lab 2.1 (tracking only observes, it does not change results). Only the run id is different from the page, which is normal.

`models/metadata.json` (committed):
```json
"run_id": "8ec6784b45044949b95ee3a72061da33",
"model_uri": "models:/m-60a5720d04b44d8c9f32495f21b9deae",
"cv_roc_auc": 0.8085, "train_rows": 4000, "git_commit": "cc384bb"
```
Check with `mlflow.search_runs` (training and test metrics are in ONE run):
```
 params.model  metrics.cv_roc_auc  metrics.test_roc_auc  metrics.test_f1
random_forest              0.8085                0.8428           0.5463
```

## Step 5 – MLflow UI
`make mlflow-ui` (= `uv run mlflow ui --backend-store-uri sqlite:///mlflow.db --port 5000`), then http://localhost:5000 → **Model training** → experiment **churn**. In a run you can see the params (`model`, `seed`, `n_estimators`...), the metrics (`cv_roc_auc`, `test_*`), the tags (`git_commit`, `mlflow.source.*`), the `train` dataset (digest + schema), and the logged model (`MLmodel` with the signature, `requirements.txt`).

## Step 6 – compare runs
The 4 `dvc exp run` commands from the page. All 5 runs (from `mlflow.search_runs`, sorted by CV):
```
       params.model C    max_depth min_samples_leaf  cv_roc_auc  test_roc_auc
logistic_regression 1.0  -         -                 0.8243      0.8571
logistic_regression 0.1  -         -                 0.8239      0.8569
      random_forest -    8         5                 0.8085      0.8428
      random_forest -    4         5                 0.8074      0.8373
      random_forest -    12        2                 0.7948      0.8341
```
**Q1: Best `cv_roc_auc`, and is it also best on test?** Logistic regression (C=1.0): 0.8243 CV, and it is also the best on test (0.8571). The deep forest (max_depth=12, min_samples_leaf=2) has the lowest CV (0.795): it overfits (it fits its own training data very well but generalises worse).

**Q2: Search bar:** `metrics.cv_roc_auc > 0.82` → only the 2 logistic regressions. `params.model = 'random_forest'` → the 3 forests.

**Q3: Same in Python:**
```python
runs = mlflow.search_runs(experiment_names=["churn"], filter_string="metrics.cv_roc_auc > 0.82",
                          order_by=["metrics.cv_roc_auc DESC"])
```
```
                          run_id        params.model params.C  cv_roc_auc  test_roc_auc
0b82cf2e612a4af09396dbf82211b857 logistic_regression      1.0      0.8243        0.8571
3fda2d45ab194b1ab3e943868c5dd64a logistic_regression      0.1      0.8239        0.8569
```
Best run = the first row (logistic regression, C=1.0).

## Step 7 – load a logged model
Loaded `models:/m-60a5720d04b44d8c9f32495f21b9deae` with `mlflow.sklearn.load_model`:
```
[0.434 0.144 0.385 0.759 0.213]
```
Same as the page and as `models/model.joblib`. Added the `mlflow-ui` target to the Makefile.

## Notes
- The page's commit order is kept: "Track training runs with MLflow" (Step 4) then "Add the mlflow-ui target" (Step 7). The Step 4 commit had to happen before Step 6, because `git restore .` between experiments would otherwise delete the uncommitted code.
- For `dvc exp run` I set `MLFLOW_TRACKING_URI` to an absolute `sqlite:///.../mlflow.db` path, as the page's warning says.
- `mlflow.db` is git-ignored, so the runs stay local.

## Advanced steps (skipped)
- **Step 8:** add matplotlib, then log a ROC curve figure and the 50 worst errors as a table to the current run.
- **Step 9:** a `leaderboard.py` scratch script that groups finished runs by `params.model` (count, max, mean of `cv_roc_auc`).

## Checkpoint
- [x] `dvc repro` creates a run with params, CV + test metrics, dataset and model
- [x] `models/metadata.json` holds the run id and model URI, and is committed
- [x] 5 runs; the best is the logistic regression (best CV, and also best test)
