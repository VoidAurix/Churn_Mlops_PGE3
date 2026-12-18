# Grafana screenshots

Dashboard: `Churn API - service and model` (`monitoring/grafana/dashboards/churn-api.json`), served by `docker compose up` (Grafana on http://localhost:3000).

| File | What it shows |
|---|---|
| `01-churn-api-dashboard-drift-v2.png` | Lab 4.1, model version 2. Normal traffic, then drifted traffic after 17:46: predicted churn rate 21 % -> 44 %, mean `monthly_charges` EUR 62 -> 76, latency p50 ~18 ms / p95 ~25 ms, a few 422 errors from invalid requests. |
| `02-prometheus-alerts-firing.png` | Lab 4.1, Prometheus alerts page: `ChurnRateShift` and `ApiDown` firing (rules in `monitoring/alerts.yml`). |
