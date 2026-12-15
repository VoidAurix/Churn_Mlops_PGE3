# Model card: churn-classifier v3

## Model details
- Logistic regression (C = 1.0) in one scikit-learn pipeline: ratio features (`avg_monthly_spend`, `calls_per_year`), scaling, one-hot encoding.
- Retrained 2026-12-16 on data-v2 (Lab 4.3), same algorithm and hyperparameters as v2. MLflow run `0609dd4d3656482293114f168417454f`, Git commit `7310346` (tag `data-v2`).
- Registry: `models:/churn-classifier@champion` = version 3. It replaced version 2 (registry tag `replaced_by: 3` on v2) after the drift reports of Lab 4.2 (PSI of `monthly_charges` 0.37, `support_calls` 0.43, ROC AUC of v2 down to 0.796 on the week after the price increase).
- Rollback: `uv run python -m churn.registry alias champion 2`, then `make export` and `docker compose up --build -d api` (rehearsed: 28 s).
- Decision threshold 0.4 (Lab 3.3), set in `params.yaml`.

## Intended use
Rank residential customers by churn risk every week, so the retention team can call the ~300 highest-risk customers (about 60 per 1 000).

## Out-of-scope uses
- Decisions about a single customer without a human (price changes, contract refusal).
- Business customers, or markets other than the CRM export it was trained on.
- Reading the probability as an exact churn rate without checking calibration first.

## Training data
CRM export of 5 000 customers after the price increase (DVC tag `data-v2`, 5 025 rows with 25 duplicates), 80 % for training after removing duplicates (4 000 customers). Churn rate 31.1 % in the export. Version 2 was trained on `data-v1`, the market before the price increase.

## Evaluation data
The other 20 % of data-v2 (1 000 customers), stratified on churn, never used for training. The promotion decision used another sample: the 600 labelled customers of the week after the price increase (`data/production/labeled_8.csv`), scored by both v2 and v3.

## Metrics
| Metric | Value |
|---|---|
| ROC AUC (test set of data-v2) | 0.871 (0.8714) |
| ROC AUC on the week after the price increase (600 customers) | 0.894 (v2: 0.796) |
| Gain over v2 on that week (bootstrap) | +0.0983, 95 % CI [+0.0624, +0.1367], P(better) = 1.0 |
| Cross-validated ROC AUC (train) | 0.8763 |
| Precision / recall (test set, threshold 0.4) | 0.6775 / 0.7363 |
| F1 / accuracy (test set, threshold 0.4) | 0.7057 / 0.809 |

The per-slice table of version 2 (data-v1) has not been recomputed for version 3.

## Limitations
- Trained on simulated CRM data; real customers may behave differently (drift is watched on Day 4).
- Trained on the new market only: on a normal week of the old market (`labeled_7.csv`) a v2-only model scores about 0.73 (Lab 4.3, Step 5). If the price increase is reverted, retrain on v1 + v2.
- Small slices (169 seniors) give noisy AUC; the senior gap (−0.015) is inside the noise.
- At 60 calls per 1 000 customers, the old random forest finds about as many churners (precision at 60 is not significantly different: −0.033, CI [−0.10, +0.05]).

## Ethical considerations
- Uses `is_senior` as a feature. We checked the performance gap between seniors and others (test passes, gap < 0.10).
- Personal data (GDPR): customer ids are not features; reports with ids are not committed.

## Owners
- Model owner: churn-mlops student team (Aivancity MLOps course).
- Business owner: retention team lead. Contact: the course repository issues.
