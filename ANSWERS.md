# Lab 2.4 – Register, promote with evidence, roll back

## Setup
Copied `lab2/lab-2.3` (without `.venv`, with `mlflow.db`), `uv sync --extra train`. Starting check: `uv run pytest` → 35 passed, `reports/best_params.yaml` exists (logistic regression).

## Step 1 – registry code
Wrote `src/churn/stats.py` (paired bootstrap), `src/churn/registry.py` (register / promote / export / alias), 3 Makefile targets, and 2 `.gitignore` entries (`models/champion/`, `data/production/`).
```
usage: registry.py [-h] {register,promote,export,alias} ...

Model registry operations
```

## Step 2 – first champion (random forest)
```
registered churn-classifier version 1 as @challenger
no champion yet: version 1 becomes @champion
```

## Step 3 – challenger (logistic regression)
`params.yaml`: `model: logistic_regression    # was: random_forest`, then `dvc repro`:
```
train: logistic_regression cv_roc_auc=0.8243 run_id=744563d55d1843988221f8fe69a8bb25
reports\metrics.json  roc_auc    0.8428  0.8571       0.0143
reports\metrics.json  f1         0.5463  0.5983       0.052
registered churn-classifier version 2 as @challenger
on data\processed\test.csv: champion v1 roc_auc=0.8428, challenger v2 roc_auc=0.8571
PROMOTED: version 2 is now @champion
```
After the promotion I added the tags `promoted_by` and `evidence` (the bootstrap CI) to version 2, as the page suggests.

**Ex 3.1: run `make promote` again. What happens?** `version 2 is already @champion: nothing to do`. Champion and challenger are the same version, so promotion is idempotent (running it twice changes nothing).

**Ex 3.2: `promote --min-delta 0.02`?** Same message, because both aliases point to v2. With two different versions, the challenger would need +0.02 ROC AUC to win. Here v2 has only +0.0143, so it would be KEPT. A margin stops us from replacing a model because of noise.

## Step 4 – rollback
```
@champion now points to version 1 (was version 2)
champion is version 1
@champion now points to version 2 (was version 1)
```
Rollback is one command: moving the alias. No retraining and no new build of the model.

## Step 5 – export
```
exported churn-classifier v2 (@champion) to models\champion
```
`models/champion/` has `model.joblib` and `metadata.json` (version 2, run `744563d5…`, tags test_roc_auc 0.8571, git_commit 201af04). The folder is git-ignored.

## Step 6 – model card
See `MODEL_CARD.md` (v2: details, intended use, out-of-scope uses, data, metrics overall and per slice, limitations, ethics, owners). Metrics are copied from `reports/metrics.json`, MLflow and a slice computation on the test set (seniors 0.844 vs others 0.859).

## Step 7 (advanced) – promotion with the bootstrap rule
v1 set back to champion, v2 as challenger:
```
on data\production\labeled_7.csv: champion v1 roc_auc=0.8452, challenger v2 roc_auc=0.8458
bootstrap: difference +0.0006, 95 % interval [-0.0123, +0.0130], P(challenger better) = 0.519
KEPT: champion stays version 1
on data\processed\test.csv: champion v1 roc_auc=0.8428, challenger v2 roc_auc=0.8571
bootstrap: difference +0.0143, 95 % interval [+0.0057, +0.0231], P(challenger better) = 0.999
PROMOTED: version 2 is now @champion
```
Same as the page. On 600 production customers the interval contains 0, so we can't tell the models apart → KEPT. On the 1 000 test customers the gain is small but the whole interval is above 0 → PROMOTED. The rule is: the lower bound of the CI must be above `--min-delta`. The seed is fixed (0), so the decision is reproducible.

**Ex 9.1: RF vs LR on precision at 60 calls (test set):**
```
{'difference': -0.0333, 'ci_low': -0.1, 'ci_high': 0.05, 'prob_b_better': 0.243}
```
LR finds about 2 fewer churners out of 60 (−0.033), but the interval [−0.10, +0.05] contains 0. On the metric the business cares about (capacity = 60 calls), the data can't separate the two models. Better ROC AUC does not mean better at the top 60. The metric must be agreed with the business owner *before* looking at results. (The scratch script `compare_at_capacity.py` was deleted, not committed.)

## Final state
- Registry: `churn-classifier` v1 (random forest, tag `replaced_by=2`) and v2 (logistic regression, **@champion**, @challenger).
- `params.yaml` now trains the logistic regression; `dvc.lock`, `reports/metrics.json` and `models/metadata.json` updated.
- Commits: the page has 3 commits (2 in Step 3, 1 in Step 6). As asked, I made one commit at the end, with the Step 6 message. Because of that, the `git_commit` tag on v2 is `201af04` (the Lab 2.3 commit), not a Step 3 commit.

## Checkpoint
- [x] 2 versions, @champion = v2
- [x] `promote` compares both on the same data and prints its decision
- [x] rolled back and forward with one command
- [x] `models/champion/model.joblib` + `metadata.json` exported, not committed
- [x] `MODEL_CARD.md` committed
