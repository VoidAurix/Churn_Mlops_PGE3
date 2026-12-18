# Lab 4.3 answers: close the loop (retrain, promote, redeploy)

Environment: Windows 11, PowerShell 5.1, Docker Desktop, uv. Folder `lab4/lab-4.3`, copied from `lab4/lab-4.2`.

## Starting point
```
uv run python -m churn.monitoring --current data/production/labeled_8.csv --model models/champion/model.joblib
RECOMMENDATION: retrain the model
git status --short   ->  (empty: clean)
```

### Fix before starting: a self-contained MLflow registry
The `mlflow.db` copied down the labs (from Lab 2.2) stores **absolute** artifact paths. Experiment `churn` pointed
to `lab2/lab-2.2/mlruns/1`, and the v2 model files existed only there. Retraining here would have written the v3
artifacts into a finished lab folder. In `lab-4.3` only, I did two things:
1. I copied the missing artifacts from `lab2/lab-2.2/mlruns/1` into `lab-4.3/mlruns/1`. Lab 2 was only read.
2. I rewrote the paths of experiment 1 in this lab's `mlflow.db`: `experiments.artifact_location` (1 row),
   `runs.artifact_uri` (6), `logged_models.artifact_location` (6) and `model_versions.storage_location` (2), from
   `.../lab2/lab-2.2/mlruns/1` to `.../lab4/lab-4.3/mlruns/1`.

Check: `export --alias champion` → `exported churn-classifier v2 (@champion) to models\champion`. The v3 run
was written under `lab-4.3/mlruns/1`, and the newest file in `lab2/lab-2.2/mlruns/1/models` is still from 2026-12-10.
`mlflow.db` and `mlruns/` are git-ignored, so this change is local only.

Registry at the start: v1 and v2, `@champion` = `@challenger` = 2, the same as the page's table.

## Step 1: Retrain on the new data
```
uv run python -m churn.data --n 5000 --seed 2026 --drift 1.0 --out data/raw/customers.csv
Wrote 5025 customers to data\raw\customers.csv (churn rate 31.1%)
uv run dvc add data/raw/customers.csv
git commit -am "CRM export after the price increase (data v2)"   -> [main 7310346]
git tag data-v2
uv run dvc repro
prepare: 5025 raw rows, train 4000, test 1000
train: logistic_regression cv_roc_auc=0.8763 run_id=0609dd4d3656482293114f168417454f
evaluate: roc_auc=0.8714, f1=0.7057, precision=0.6775, recall=0.7363, accuracy=0.809
uv run dvc push                       ->  4 files pushed
uv run python -m churn.registry register
Created version '3' of model 'churn-classifier'.
registered churn-classifier version 3 as @challenger
```
The ROC AUC (0.8714) and the CV score (0.8763) are identical to the page. F1, precision, recall and accuracy
differ (page: 0.6633 / 0.6961 / 0.6334 / 0.8) because the 0.4 decision threshold of Lab 3.3 is merged; the page
expects this. `make register` was replaced by its `uv run` command, as in the page's PowerShell tab.

## Step 2: Promote on recent labelled data
```
uv run python -m churn.registry promote --data data/production/labeled_8.csv
on data\production\labeled_8.csv: champion v2 roc_auc=0.796, challenger v3 roc_auc=0.8942
PROMOTED: version 3 is now @champion
```
**Identical to the page.** Version 2 now has the registry tag `replaced_by: 3`. Nothing was deployed: only the alias moved.

## Step 3 (advanced): the same decision with a confidence interval
```
uv run python -m churn.registry alias champion 2      -> @champion now points to version 2 (was version 3)
uv run python -m churn.registry alias challenger 3    -> @challenger now points to version 3 (was version 3)
uv run python -m churn.registry promote --bootstrap --data data/production/labeled_8.csv
on data\production\labeled_8.csv: champion v2 roc_auc=0.796, challenger v3 roc_auc=0.8942
bootstrap: difference +0.0983, 95 % interval [+0.0624, +0.1367], P(challenger better) = 1.0
PROMOTED: version 3 is now @champion
```
**Identical to the page.** Even the low end of the interval (+0.062) is far above 0. In Lab 2.4 the same rule
refused a gain of 0.0006; after a real market change, 600 customers are enough evidence.

## Step 4: Ship it and check
```
uv run python -m churn.registry export --alias champion --out models/champion
exported churn-classifier v3 (@champion) to models\champion
docker compose up --build -d          (whole stack, so that Prometheus records the model version)
api Up 6 seconds (healthy) / grafana Up / prometheus Up
curl.exe -s localhost:8000/model  ->  {"version":3,"model_name":"churn-classifier","alias":"champion","run_id":"0609dd4d3656482293114f168417454f",...
```

### Exercise: rehearse the rollback (timed)
```
@champion now points to version 2 (was version 3)          alias: 8.7 s
exported churn-classifier v2 (@champion) to models\champion export: 9.1 s
docker compose up --build -d api                            build + restart: 5.8 s
/model answers                                              4.3 s
{"version":2,"model_name":"churn-classif
ROLLBACK TOTAL: 27.9 s
@champion now points to version 3 (was version 2)
exported churn-classifier v3 (@champion) to models\champion
{"version":3,"model_name":"churn-classif
FORWARD TOTAL: 25.6 s
```
1. **What do `alias` and `export` print?** `@champion now points to version 2 (was version 3)`, then
   `exported churn-classifier v2 (@champion) to models\champion`, and `/model` starts with `{"version":2`. The
   forward prints the same lines with 3 and 2 swapped. `(was version 3)` is the audit trail of the rollback.
2. **How long did it take, and which step was the longest?** 28 s for the rollback and 26 s for the forward,
   under a minute as the page says. On this machine, the two `uv run` registry commands (alias 8.7 s, export
   9.1 s) took longer than the build (5.8 s). They mostly start Python and import MLflow. The build was fast
   because every layer except the model comes from the cache. With one image tag per model version (Lab 3.3,
   Step 7), a rollback is just a deploy of the previous tag, with no export and no build.
3. **What did the "Model version served" panel show, and what happened to the counters?** The panel reads
   `churn_model_info`, and its history in Prometheus goes 3 → 2 → 3:
   ```
   version 3: 00:27:54 ..        (deploy)
   version 2: 00:28:44 .. 00:29:19  (rollback)
   version 3: .. 00:29:44        (forward)
   ```
   The API counters restarted from 0 at each restart: after the forward, `/metrics` showed only
   `churn_api_requests_total{endpoint="/model"} 1.0` and `{endpoint="/health"} 1.0`. `rate()` handles the reset
   (Lab 4.1). The data, the code and the training did not change: a rollback only moves a label and redeploys.

The stack was then stopped (`docker compose down`).

### Check that the problem is gone
```
uv run python -m churn.monitoring --current data/production/labeled_8.csv --model models/champion/model.joblib --out reports/drift-week8-v3.json
tenure_months        0.021  -
monthly_charges      0.013  -
total_charges        0.021  -
support_calls        0.005  -
contract             0.010  -
payment_method       0.013  -
internet_service     0.005  -
dataset drift: False (0% of features)
roc_auc on current data: 0.8942 (offline: 0.8714) degraded: False
RECOMMENDATION: no action needed
```
**Identical to the page** (last three lines). There is no drift on the same customers because the reference
changed: `dvc repro` rebuilt `data/processed/train.csv` from data-v2, and `reports/metrics.json` now holds the v3
offline score (0.8714).

### Model card
`MODEL_CARD.md` now describes version 3: the title, the model details (run `0609dd4d…`, commit `7310346`, tag
`data-v2`, why v2 was replaced, the rollback command), the training data (data-v2, 4 000 training customers,
churn 31.1 %), the evaluation data, the metrics (0.871 test, 0.894 on week 8 vs 0.796 for v2, the bootstrap
interval) and a limitation from Step 5. The v2 per-slice table was removed because it was not recomputed for v3.

### Exercise (automation): scheduled drift check
File `.github/workflows/drift-check.yml`: the page's solution, a weekly job that runs
`python -m churn.monitoring --fail-on-drift` and, when it fails (`if: failure()`), opens an issue
`Drift detected: retraining needed` with `gh issue create`. It does not retrain directly: a human decides.
- **What does it need access to?** Read access to the DVC remote (the reference `data/processed/train.csv`), the
  model registry (`models/champion`) and the production data (last week's labelled customers), all through
  secrets. It also needs `contents: read` to check out the code and `issues: write` to open the issue (least
  privilege, with `GH_TOKEN: github.token`).
- **Difference from the page:** I commented out the `schedule:` trigger and kept `workflow_dispatch`. Pushed
  as is, the workflow would really run every Monday on GitHub, fail (no access to the local remote and registry,
  as the page says) and open a new "Drift detected" issue each week. The design is unchanged and documented in
  the file.

### Save your work
```
git add .
git commit -m "Retrain and promote version 3 on post-increase data (data-v2)"
```
`git push` and `git push origin data-v2` are run once at the end of Day 4, as you asked (`git push origin main` and `git push origin --tags`, which includes `data-v2`).

The rollback note for the release: "v3 replaces v2; rollback: `uv run python -m churn.registry alias champion 2`, then `make export` and `docker compose up --build -d api`". It is also in the model card.

## Step 5 (advanced): Compare training windows
`compare_windows.py` was copied from the page's solution, run with `uv run python compare_windows.py`, then
moved out of the repository (a scratch script, not committed):
```
v1 only                new market 0.7964  old market 0.8452
v2 only                new market 0.8936  old market 0.7277
v1 + v2                new market 0.8781  old market 0.8011
v2 + last 1000 of v1   new market 0.8929  old market 0.7501
```
**Identical to the page.**

**Which window for version 4, and what would change my mind?** If the business confirms the price increase is
permanent, I would choose **v2 only**, or v2 plus the last 1 000 rows of v1 (0.893, almost the same). It is the
best on the market we will face, and adding recent v1 rows makes the old market less bad (0.75 vs 0.73). If the
change might be reverted (a temporary promotion, a competitor's move), **v1 + v2** loses only 0.016 on the new
market and stays robust on the old one (0.80). A new labelled week that looks like the old market would make me
switch to v1 + v2. The window should be a parameter in `params.yaml` (for example `data.window_months`), so that
DVC and MLflow track it.

## Differences with the page (summary)
| Item | Page | Mine | Why |
|---|---|---|---|
| MLflow artifact paths | n/a | repointed experiment 1 to `lab-4.3/mlruns/1` | absolute paths in the copied `mlflow.db` pointed to Lab 2.2 |
| evaluate F1 / precision / recall / accuracy | 0.6633 / 0.6961 / 0.6334 / 0.8 | 0.7057 / 0.6775 / 0.7363 / 0.809 | threshold 0.4 merged in Lab 3.3 (the page expects this) |
| Everything else (ROC AUC, promote, bootstrap, drift report, windows) | — | identical | — |
| Rollback, longest step | build and restart | registry commands (≈ 9 s each) | Python and MLflow start-up on Windows; build fully cached |
| `drift-check.yml` | `schedule` every Monday | schedule commented out, `workflow_dispatch` kept | avoids a failing run and a new issue every Monday on the real repo |
| Commits | 2 (data v2, then retrain) | the same 2 | `data-v2` must tag the data commit |
| `git push` in Step 4 | pushed here | pushed once at the end of Day 4 | your instruction |
