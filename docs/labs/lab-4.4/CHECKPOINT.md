# Lab 4.4 checkpoint

- [x] **`churn_shadow_disagreements_total` shows the disagreement between v2 and v3.**
  ```
  churn_shadow_disagreements_total 174.0
  churn_shadow_abs_diff_count 600.0
  churn_shadow_abs_diff_sum 137.19856306589222
  churn_shadow_errors_total 0.0
  ```
  174 / 600 = 29 % of the customers get a different decision; mean probability gap 0.23.

- [x] **`uv run pytest tests/test_router.py` passes, and the router is committed.**
  ```
  7 passed, 1 warning in 6.07s        (whole suite: 66 passed)
  git commit -m "Add a canary router with sticky assignment and automatic rollback"
  ```

- [x] **The 25 % canary sent about a quarter of the customers to version 3.**
  ```
  churn_router_customers_total{variant="canary"} 246.0
  churn_router_customers_total{variant="champion"} 754.0
  ```

- [x] **Stopping the canary triggered the automatic rollback, without any error for the client.**
  ```
  sent 1500 customers (drift=1.0); predicted churners: 636 (42.4%); actual churn rate 31.1%   (exit 0)
  {"percent":0,"rolled_back":true,"reason":"canary error rate 9% over the last 22 calls",...}
  churn_router_calls_total{outcome="error",variant="canary"} 2.0
  churn_router_rollbacks_total 1.0
  ```

- [x] **Advanced: `READINESS.md` committed with evidence, AI Act levels justified.** Proof: `READINESS.md` (9 rows with evidence, 5 gaps listed, 3 scenarios classified and dated 2026-12-18).
  Steps 7 to 10 are homework and were not run, per the instructions for this lab. Their summary, a draft evidence
  table for the readiness review and the AI Act classification of the three scenarios (minimal / high / high
  risk, with reasons) are in ANSWERS.md, "Steps 7 to 10".

## Day 4 checkpoint
- [x] `make up` starts the API, Prometheus and Grafana; the dashboard shows live traffic (Lab 4.1, `docs/screenshots/lab-4.1-grafana-dashboard.png`).
- [x] An alert fires when drifted traffic is sent (`ChurnRateShift` firing at 0.40, Lab 4.1).
- [x] `uv run python -m churn.monitoring` produces a drift and performance report (Lab 4.2: weeks 7, 8, 9).
- [x] The registry shows a version 3 trained on the new data (`data-v2`) and promoted on recent labelled data (`labeled_8.csv`: 0.8942 vs 0.796, Lab 4.3).
- [x] The API serves version 3 after a rebuild (`/model` → `{"version":3`), and the drift report on recent data is clean (Lab 4.3).
