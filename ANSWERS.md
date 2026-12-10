# Lab 2.1 – A cached DAG with a quality gate

## Setup
- Copied `lab1/lab-1.4` (without `.venv`), ran `uv sync --extra train`, `uv run pytest` → 27 passed, `uv run dvc status` → up to date.
- Changed the DVC remote to `MLopS/dvc-storage` (relative path, stored in `.dvc/config` as `../../../dvc-storage`) and pushed.

## Step 2 – train / evaluate split
```
prepare: 5025 raw rows, train 4000, test 1000
train: random_forest cv_roc_auc=0.8085
```
Same as the page. CV AUC (0.8085) is lower than the test AUC (0.8428) because 5-fold CV on 4000 rows is more pessimistic and more stable than one split of 1000 rows.

I also had to add an `EvaluateParams` class to `config.py`, because the config is strict (`extra="forbid"`) and rejected the new `evaluate:` section.

## Step 3 – the pipeline
`uv run dvc repro`:
```
prepare: 5025 raw rows, train 4000, test 1000
train: random_forest cv_roc_auc=0.8085
evaluate: roc_auc=0.8428, f1=0.5463, precision=0.6851, recall=0.4542, accuracy=0.794
```
The second `dvc repro` prints `Data and pipelines are up to date.`

`uv run dvc metrics show`:
```
Path                  accuracy    f1      precision    recall    roc_auc
reports\metrics.json  0.794       0.5463  0.6851       0.4542    0.8428
```

**Windows problem I hit:** after `git restore .`, Git rewrote the `.py` files with CRLF, so DVC saw new hashes and re-ran `train` for no reason. Fix: a `.gitattributes` with `* text=auto eol=lf`, and `evaluate.py` writes `metrics.json` with `newline="\n"`. After that, all results match the page.

## Step 4 – Exercise: which stages re-run?
| Change | My prediction | Real result |
|---|---|---|
| `evaluate.threshold: 0.4` | only evaluate | only evaluate: `roc_auc=0.8428, f1=0.6105, precision=0.6245, recall=0.5971, accuracy=0.792` (more recall, less precision) |
| `max_depth: 10` | train + evaluate | train + evaluate: `cv_roc_auc=0.8057`, `roc_auc=0.8418` |
| comment in `schema.py` | prepare only, then the rest skipped | prepare re-ran (or came from the run cache), its outputs had the same hash, so train and evaluate were skipped |
| comment in `README.md` | nothing | `Data and pipelines are up to date.` (README is not a dependency) |

`dvc params diff` / `dvc metrics diff` after change 2:
```
params.yaml  train.random_forest.max_depth  8       10
reports\metrics.json  roc_auc    0.8428  0.8418       -0.001
reports\metrics.json  precision  0.6851  0.6703       -0.0148
```
Note: when I repeat a change, DVC says `Stage 'x' is cached - skipping run, checking out outputs`: the run cache already has that result.

## Step 5 – quality gate
With `min_roc_auc: 0.9`:
```
QUALITY GATE FAILED: roc_auc 0.8428 < 0.9
ERROR: failed to reproduce 'evaluate': failed to run: python -m churn.evaluate, exited with 1
exit code: 255
```
Back at 0.75 → `exit code: 0`. Only evaluate re-runs when the gate changes. `dvc exp run -S evaluate.min_roc_auc=0.9` fails the same way, without editing the file.

## Step 6 – experiments
```
| Experiment        | roc_auc | f1     | precision | recall | accuracy | train.model         |
| master            | 0.8428  | 0.5463 | 0.6851    | 0.4542 | 0.794    | random_forest       |
| 891cc9a [rf-wide] | 0.8415  | 0.5286 | 0.663     | 0.4396 | 0.786    | random_forest       |
| 1257021 [rf-deep] | 0.8404  | 0.5486 | 0.6684    | 0.4652 | 0.791    | random_forest       |
| 6e4f44c [lr]      | 0.8571  | 0.5983 | 0.6976    | 0.5238 | 0.808    | logistic_regression |
```
(`lr` cv_roc_auc=0.8243, rf-deep 0.8026, rf-wide 0.8081.) The numbers match the page.
On Windows, `dvc exp show` crashed with a `charmap` error; `PYTHONIOENCODING=utf-8` + `--md` fixes it.

**Q: Which experiment is best on test ROC AUC?** Logistic regression (0.857 vs 0.843). So we should always try a simple baseline.

**Q: Is it fair to pick the final model by looking at many test scores?** No. If we pick with the test set, the test set becomes part of training (we overfit it), so the score is too optimistic. We should pick with `cv_roc_auc` on the training data and use the test set only once at the end (done in Lab 2.3). `params.yaml` stays on `random_forest` for now.

## Step 7 – Makefile
`make pipeline` (nothing changed):
```
Stage 'prepare' didn't change, skipping
Stage 'train' didn't change, skipping
Stage 'evaluate' didn't change, skipping
Data and pipelines are up to date.
Path                  accuracy    f1      precision    recall    roc_auc
reports\metrics.json  0.794       0.5463  0.6851       0.4542    0.8428
```

## Advanced steps
- **Step 8 (queue), done:** `dvc queue start -j 2` started workers that died at once on Windows (0 active). I ran a worker in the foreground (`dvc exp queue-worker`) instead. Result: depth 6 best `0.8439`, depth 10 `0.8418`, depth 4 worst `0.8373`, same as the page.
- **Step 9 (matrix), not run:** design exercise only. A `matrix:` stage with `slice: [all, seniors, fiber]` would make 3 stages `evaluate_slice@all/@seniors/@fiber`, each writing `reports/metrics-<slice>.json`. `evaluate.py` would need a `--slice` option.
- **Step 10 (plots), done on branch `roc-plot`:** added `reports/roc.csv` as a DVC plot, then set max_depth to 4 (`roc_auc=0.8373`) and ran `dvc plots diff roc-plot` → wrote `dvc_plots/index.html`. Back on master; `dvc_plots/` added to `.gitignore`.

## Checkpoint
- [x] `dvc repro` runs 3 stages, then does nothing the second time
- [x] `dvc.yaml`, `dvc.lock`, `reports/metrics.json` committed
- [x] `min_roc_auc` above the score makes the pipeline fail
- [x] `dvc exp show` lists at least 3 experiments
