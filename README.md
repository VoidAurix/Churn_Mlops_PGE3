# churn-mlops

Predicts which telecom customers will cancel their subscription next month.
This repository rebuilds Kevin's notebook (`notebooks/churn_notebook.ipynb`) as an
installable, reproducible Python package: the same commands give the same ROC AUC on any machine.

## Quick start

Requirements: [uv](https://docs.astral.sh/uv/), Git and GNU Make.

```bash
make install data train
```

Expected output (identical on every run):

```text
Wrote 5025 customers to data/raw/customers.csv (churn rate 27.3%)
prepare: 5025 raw rows, train 4000, test 1000
train: model=random_forest roc_auc=0.8428 accuracy=0.7940 baseline_accuracy=0.7270 -> models/model.joblib
```

The model gets 79.4% accuracy, but a model that always predicts "stays" already gets
72.7%. ROC AUC (0.84) is the metric that matters: it measures how well customers are ranked by risk.

Run the tests with `make test`. Change hyperparameters in `params.yaml`, not in the code.

## Layout

| Path | Role |
|---|---|
| `params.yaml` | Every tunable value (seed, paths, split size, model, hyperparameters) |
| `src/churn/data.py` | Deterministic CRM simulator (from the starter kit) |
| `src/churn/config.py` | Loads `params.yaml` and validates it with Pydantic |
| `src/churn/features.py` | Feature lists and the scikit-learn pipeline (features + model) |
| `src/churn/prepare.py` | Removes duplicates and makes a stratified, seeded train/test split |
| `src/churn/train.py` | Fits on train, evaluates on test, saves `models/model.joblib` |
| `tests/` | Reproducibility and configuration-validation tests |

`data/` and `models/` are generated, so they are not committed.

## Audit of the original notebook

| # | Problem in the notebook | Category | Fixed by |
|---|---|---|---|
| 1 | Hard-coded personal path `/home/kevin/Downloads/customers (3).csv` | Reproducibility | Relative paths in `params.yaml` |
| 2 | No library versions pinned | Reproducibility | `pyproject.toml` + `uv.lock` |
| 3 | No `random_state` on the split or the forest | Reproducibility | One `seed` in `params.yaml` |
| 4 | Missing `total_charges` filled with the mean of the *whole* file, before the split | Data quality / leakage | Per-row rule inside the pipeline |
| 5 | Duplicate customers kept, so they can be in both train and test | Data quality / leakage | `prepare.clean` |
| 6 | No validation of the input data | Data quality | Next labs (data contract) |
| 7 | `get_dummies` outside the model: serving must re-implement it | Training/serving skew | `OneHotEncoder` in the pipeline |
| 8 | Only accuracy, on imbalanced classes | Evaluation | ROC AUC + baseline |
| 9 | Hyperparameters picked by hand ("300 / 10 was the best I think"), not recorded | Evaluation | `params.yaml` |
| 10 | One random split, no baseline | Evaluation | Seeded stratified split, baseline accuracy |
| 11 | Model pickled as `model_final_v2_REAL.pkl` | Packaging and delivery | `joblib` pipeline at a fixed path |
| 12 | Model sent to the backend team by email | Packaging and delivery | Next labs (registry) |
| 13 | Hidden notebook state: cells can run out of order | Reproducibility | Plain modules run with `python -m` |
| 14 | No tests | Testing | `tests/` |
| 15 | No monitoring once deployed | Operations | Day 4 |

**Top 3 by business risk**

1. **Leakage (#4, #5).** The test score is better than real performance. The business
   trusts a model that does worse in production.
2. **Training/serving skew (#7).** If the backend encodes categories differently, the
   model gets wrong inputs and fails silently.
3. **No monitoring (#15).** When customers or prices change, nobody notices that the model
   has degraded.
