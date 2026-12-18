# Lab 1.1 - From notebook to reproducible package

Run from this folder (PowerShell): `uv sync`, then
`uv run python -m churn.data --n 5000 --seed 42 --out data/raw/customers.csv`,
`uv run python -m churn.prepare`, `uv run python -m churn.train` (twice), `uv run pytest -q`.

## My results (verified 2026-11-28)
| Step | Output |
|---|---|
| data | `Wrote 5025 customers to data/raw/customers.csv (churn rate 27.3%)` |
| prepare | `prepare: 5025 raw rows, train 4000, test 1000` |
| train, run 1 and run 2 | `roc_auc=0.8428 accuracy=0.7940 baseline_accuracy=0.7270` (identical) |
| tests | 10 passed (`tests/test_config.py`, `tests/test_reproducibility.py`) |

## Step 1 - Notebook audit
| # | Problem in Kevin's notebook | Category |
|---|---|---|
| 1 | Hardcoded personal path `/home/kevin/Downloads/customers (3).csv` | Reproducibility |
| 2 | No pinned versions, no lock file | Reproducibility |
| 3 | No seed in `train_test_split` or in the forest | Reproducibility |
| 4 | `total_charges` filled with the mean of the whole file before the split (leakage) | Evaluation |
| 5 | Duplicated customers not removed (same customer in train and test) | Data quality |
| 6 | No input validation | Data quality |
| 7 | `get_dummies` outside the model: serving must redo it, a new category breaks it | Packaging / delivery |
| 8 | Only accuracy, no baseline | Evaluation |
| 9 | No tests | Testing |
| 10 | Model sent as a `.pkl` by email, no versioning, no monitoring | Operations |
| 11 | Hyperparameters chosen by hand and remembered in a comment | Reproducibility |

Top 3: (1) leakage + duplicates, the score is too optimistic; (2) no seeds / no pinned versions, nobody can reproduce it; (3) preprocessing outside the model + pickle by email, training and serving drift apart.

## Questions
- **uv.lock:** 25 packages. scikit-learn locked at 1.9.1; dependencies joblib, narwhals, numpy, scipy, threadpoolctl.
- **`max_depth: 4`:** only `params.yaml` changes (ROC AUC 0.8373, accuracy 0.7900). No Python code touched.
- **Why `split_xy` selects `FEATURES`:** the list is the model's contract; an extra column (id, target, new export column) cannot sneak in.
- **`handle_unknown="ignore"`:** a category never seen in training becomes all zeros instead of crashing the API.
- **Why fill `total_charges` in the pipeline:** same rule at training and serving (no skew), and it is per row (tenure x monthly), so it learns nothing from the test set.
- **Removing `random_state`:** split and forest become random (0.8428 then 0.8410): you cannot tell a real improvement from noise.
- **Baseline:** "nobody churns" already gets 0.727 accuracy, so 0.79 is only ~7 points better. With 27 % churners, ROC AUC is the better metric.
- **Fresh clone:** `make install data train` gives the same ROC AUC because data is seeded and versions are locked. Without `uv.lock`, newer packages could change results.

## Difference from the page
- Config validation (Step 10) is inside `config.py` with Pydantic instead of a separate `settings.py`. `test_size` accepts values below 1 here; the page limits it to below 0.5.
