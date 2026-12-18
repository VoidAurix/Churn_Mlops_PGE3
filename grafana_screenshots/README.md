# Grafana screenshots

Dashboard: `Churn API - service and model` (`monitoring/grafana/dashboards/churn-api.json`), served by `docker compose up` (Grafana on http://localhost:3000).

| File | What it shows |
|---|---|
| `01-churn-api-dashboard-drift-v2.png` | Lab 4.1, model version 2. Normal traffic, then drifted traffic after 17:46: predicted churn rate 21 % -> 44 %, mean `monthly_charges` EUR 62 -> 76, latency p50 ~18 ms / p95 ~25 ms, a few 422 errors from invalid requests. |
| `02-prometheus-alerts-firing.png` | Lab 4.1, Prometheus alerts page: `ChurnRateShift` and `ApiDown` firing (rules in `monitoring/alerts.yml`). |
| `03-churn-api-dashboard-v3.png` | Final model, version 3 (champion). Normal traffic 15:08-15:10, then drifted traffic 15:10-15:17: predicted churn rate ~15 % -> ~27 %, mean predicted probability ~20 % -> ~30 %, mean `monthly_charges` EUR 62 -> 75, latency p50 ~18 ms / p95 ~25 ms. |
| `04-panel-predicted-churn-rate-v3.png` | Close-up of the "Predicted churn rate (5 min window)" panel during the same run (model version 3). |
| `05-panel-mean-churn-probability-v3.png` | Close-up of the "Mean predicted churn probability" panel during the same run (model version 3). |
| `06-panel-monthly-charges-drift-v3.png` | Close-up of the "Mean monthly_charges received (input drift)" panel during the same run (model version 3). |
