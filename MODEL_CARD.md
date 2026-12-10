# Model card: churn-classifier v2

## Model details
- Logistic regression (C = 1.0) in one scikit-learn pipeline: ratio features (`avg_monthly_spend`, `calls_per_year`), scaling, one-hot encoding.
- Trained 2026-12-10. MLflow run `744563d55d1843988221f8fe69a8bb25`, Git commit `201af04`.
- Registry: `models:/churn-classifier@champion` = version 2 (replaced version 1, a random forest).
- Chosen from the Optuna search (Lab 2.3): logistic regression had the best cross-validated ROC AUC (0.8243).

## Intended use
Rank residential customers by churn risk every week, so the retention team can call the ~300 highest-risk customers (about 60 per 1 000).

## Out-of-scope uses
- Decisions about a single customer without a human (price changes, contract refusal).
- Business customers, or markets other than the CRM export it was trained on.
- Reading the probability as an exact churn rate without checking calibration first.

## Training data
CRM export of 5 025 rows (5 000 customers + duplicates), versioned with DVC (tag `data-v1`). Duplicates removed, then 80 % for training (4 000 customers). Churn rate 27.3 %.

## Evaluation data
The other 20 % (1 000 customers), stratified on churn, never used for training or model choice.

## Metrics
| Metric (test set, threshold 0.5) | Value |
|---|---|
| ROC AUC | 0.8571 (v1 random forest: 0.8428) |
| Cross-validated ROC AUC (train) | 0.8243 |
| Precision / recall | 0.6976 / 0.5238 |
| F1 / accuracy | 0.5983 / 0.808 |
| Gain over v1 (paired bootstrap, 1 000 resamples) | +0.0143, 95 % CI [+0.0057, +0.0231] |

Per slice (ROC AUC on the test set):
| Slice | Customers | ROC AUC |
|---|---|---|
| Seniors | 169 | 0.844 |
| Others | 831 | 0.859 |
| Month-to-month | 528 | 0.822 |
| One-year | 262 | 0.810 |
| Two-year | 210 | 0.888 |

## Limitations
- Trained on simulated CRM data; real customers may behave differently (drift is watched on Day 4).
- Small slices (169 seniors) give noisy AUC; the senior gap (−0.015) is inside the noise.
- At 60 calls per 1 000 customers, the old random forest finds about as many churners (precision at 60 is not significantly different: −0.033, CI [−0.10, +0.05]).

## Ethical considerations
- Uses `is_senior` as a feature. We checked the performance gap between seniors and others (test passes, gap < 0.10).
- Personal data (GDPR): customer ids are not features; reports with ids are not committed.

## Owners
- Model owner: churn-mlops student team (Aivancity MLOps course).
- Business owner: retention team lead. Contact: the course repository issues.
