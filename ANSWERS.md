# Lab 4.2 answers: detect the drift, with and without labels

Environment: Windows 11, PowerShell 5.1, Docker Desktop, uv. Folder `lab4/lab-4.2`, copied from `lab4/lab-4.1`.
Starting point: `data/processed/train.csv` exists (4 000 rows), `reports/metrics.json` gives the offline ROC AUC 0.8571 (as on the page).
To save memory, only the `api` service was started (`docker compose up -d api`), because only the simulator needs
it. It was stopped right after Step 3. Prometheus and Grafana are not used in this lab.

## Step 1: The drift and performance report
```
uv add "scipy>=1.13"                  -> pyproject.toml: "scipy>=1.13" added to the dependencies
uv run pytest tests/test_monitoring.py
........                                                                 [100%]
8 passed in 4.36s
```
`src/churn/monitoring.py` and `tests/test_monitoring.py` were copied from the page, then `ruff format` was run (it only fixed blank lines). The tests use the existing session fixture `model` in `tests/conftest.py`.

## Step 2: A normal week (seed 7)
```
sent 600 customers (drift=0.0); predicted churners: 121 (20.2%); actual churn rate 28.7%
feature                PSI  drift
tenure_months        0.013  -
monthly_charges      0.026  -
total_charges        0.005  -
support_calls        0.006  -
contract             0.004  -
payment_method       0.002  -
internet_service     0.002  -
dataset drift: False (0% of features)
roc_auc on current data: 0.8458 (offline: 0.8571) degraded: False
RECOMMENDATION: no action needed
```
**Identical to the page.** The 0.011 gap with the offline score is sampling noise on 600 customers, inside the 0.05 tolerance.

On the prediction log (10 956 lines, Lab 4.1 traffic: normal and drifted mixed, plus this lab's weeks):
```
uv run python -m churn.monitoring --current logs/predictions.jsonl --out reports/drift-log.json
tenure_months        0.004  -
monthly_charges      0.197  -
total_charges        0.026  -
support_calls        0.163  -
contract             0.041  -
payment_method       0.000  -
internet_service     0.000  -
dataset drift: False (0% of features)
RECOMMENDATION: no action needed
```
There is no ROC AUC line, because the log has no labels. The normal traffic dilutes the drifted traffic, so
`monthly_charges` (0.197) stays just below 0.2. This is why a drift report must cover one window, not everything
since the start. The log was written by the container without any permission fix: on Windows, Docker Desktop
gives the container write access, as the page says.

## Step 3: After the price increase (seed 8)
```
sent 600 customers (drift=1.0); predicted churners: 266 (44.3%); actual churn rate 27.8%
tenure_months        0.006  -
monthly_charges      0.372  YES
total_charges        0.068  -
support_calls        0.433  YES
contract             0.157  -
payment_method       0.004  -
internet_service     0.003  -
dataset drift: True (29% of features)
roc_auc on current data: 0.796 (offline: 0.8571) degraded: True
RECOMMENDATION: retrain the model
```
**Identical to the page.** From `reports/drift-week8.json`:
```
reference_rows 4000, current_rows 600, drifted_features ["monthly_charges", "support_calls"]
"monthly_charges": {"type":"numeric","psi":0.3721,"ks_p_value":0.0,"reference_mean":60.801,"current_mean":74.887,"drift":true}
"contract":        {"type":"categorical","psi":0.1565,"chi2_p_value":0.0,"drift":false}
```
The mean bill went from 60.80 € to 74.89 €, which is +14.09 €.

### Exercise
1. **Which kinds of drift are present?**
   - **Data (covariate) drift:** the inputs changed. `monthly_charges` is about 14 € higher (PSI 0.37), there are
     more `support_calls` (PSI 0.43) and more month-to-month contracts (PSI 0.16).
   - **Concept drift:** the link between the inputs and churn changed. With the same model and code, the ROC AUC
     fell from 0.857 to 0.796. The model also flags 44.3 % of customers while only 27.8 % really churn, so its
     probabilities no longer mean what they did.
   - **Little prior (label) drift:** the actual churn rate is 27.8 %, against 28.7 % on the normal week.
2. **`contract` has a PSI of 0.157: what does it mean, and why is it not flagged?** A PSI between 0.1 and 0.2 is
   a moderate change: here, more month-to-month contracts (shares 0.504 → 0.690). The biggest term of the PSI is
   two-year, which halved (0.219 → 0.112). The PSI stays below the 0.2 threshold, so the feature is not counted
   as drifted, but it is worth watching because next week it may cross the threshold. Its chi-squared p-value of
   0.0 only says the difference is real. The PSI says how big it is, and the decision uses the PSI.
3. **Intermediate week (`--drift 0.6`, seed 9):**
   ```
   sent 600 customers (drift=0.6); predicted churners: 191 (31.8%); actual churn rate 30.3%
   tenure_months        0.023  -
   monthly_charges      0.230  YES
   total_charges        0.024  -
   support_calls        0.070  -
   contract             0.029  -
   payment_method       0.001  -
   internet_service     0.003  -
   dataset drift: False (14% of features)
   roc_auc on current data: 0.7699 (offline: 0.8571) degraded: True
   RECOMMENDATION: retrain the model
   ```
   **What is surprising:** only `monthly_charges` crosses the PSI threshold (1 feature of 7 = 14 %, below the
   25 % needed for a dataset drift). Yet the ROC AUC is already 0.770, which is **lower than on the fully drifted
   week (0.796)**. The report recommends retraining only because of the performance signal.
   **What it teaches:** input drift is an early but incomplete signal. Concept drift can hurt the model while
   most features look stable, so monitor both the inputs and the real performance, and get the labels as early as
   possible. The multivariate detector of Step 4 catches this week (AUC 0.689) where PSI does not.

Committed with the page's message (one commit for the lab):
```
uv run pytest      ->  59 passed, 1 warning in 13.88s
git commit -m "Add the drift and performance report"
```
`reports/drift-*.json` and `data/production/` are git-ignored, so they are not committed.

## Step 4 (advanced): Multivariate drift with the domain classifier
```
week 8: multivariate drift: True  (domain classifier AUC 0.8205, most telling features: monthly_charges, avg_monthly_spend, support_calls)
week 7: multivariate drift: False (domain classifier AUC 0.4834, most telling features: avg_monthly_spend, monthly_charges, total_charges)
```
**Identical to the page** (0.8205 and 0.4834). `avg_monthly_spend` is computed by `RatioFeatures`; it is not a column of the CSV.

**Exercise: does it flag the drift that PSI missed on week 9?**
```
week 9: dataset drift: False (14% of features)
        multivariate drift: True (domain classifier AUC 0.6889, most telling features: monthly_charges, avg_monthly_spend, calls_per_year)
        roc_auc on current data: 0.7699 (offline: 0.8571) degraded: True
```
Yes. The AUC of 0.689 is above the 0.6 alarm (page: 0.689), while PSI flags only one feature. The classifier
combines small shifts of several features into one strong signal.

## Step 5 (advanced): Estimate the performance before the labels arrive
```
estimated without labels: precision 0.6592, recall 0.4782, churn rate 0.278
roc_auc on current data: 0.8458 (offline: 0.8571) degraded: False
RECOMMENDATION: no action needed
estimated without labels: precision 0.7312, recall 0.72, churn rate 0.4502
roc_auc on current data: 0.796 (offline: 0.8571) degraded: True
RECOMMENDATION: retrain the model
```
Compared with reality (`performance.metrics.precision` and `performance.actual_churn_rate` in the JSON):

| Week | Estimated precision | Real precision | Estimated churn rate | Real churn rate |
|---|---|---|---|---|
| 7 (normal) | 0.659 | 0.661 | 27.8 % | 28.7 % |
| 8 (after the price increase) | 0.731 | **0.485** | 45.0 % | 27.8 % |

This is identical to the page. On the normal week the estimate is excellent. On the drifted week it is wrong in
the reassuring direction: it promises 0.73 when the real precision is 0.49. The model still trusts the old link
between support calls and churn, so its probabilities are wrong, and so is any estimate built on them. The
estimate is an early signal for data drift, never a substitute for labels under concept drift. Once the labels
arrive, the gap between estimated and real precision is itself a concept-drift metric.

Note: Step 5 overwrites `reports/drift-week7.json` and `drift-week8.json` (same `--out` as on the page), so the
final week 7 and week 8 files hold the drift, estimate and performance parts. `drift-week9.json` holds the multivariate part.

## Differences with the page
None in the numbers: every PSI, ROC AUC, domain-classifier AUC and estimate is identical. Two differences in
how I ran it:
- I started only the `api` container instead of the whole Lab 4.1 stack, to save memory. Prometheus and Grafana
  are not used in this lab.
- I ran `ruff format` on the two pasted files.
