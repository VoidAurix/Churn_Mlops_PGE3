# Lab 4.1 checkpoint

- [x] **`make up` starts three containers; the Prometheus target is UP.**
  ```
  make up
  ...
   Image churn-api:local Built
   Container lab-41-api-1 Running
   Container lab-41-prometheus-1 Running
   Container lab-41-grafana-1 Running
  docker compose ps
  SERVICE      STATUS
  api          Up About a minute (healthy)
  grafana      Up 15 minutes
  prometheus   Up 15 minutes
  curl.exe -s localhost:9090/api/v1/targets  ->  "health":"up"
  ```
  Met after a fix to the page's Makefile (GNU Make on Windows runs recipes in `cmd.exe`: no `mkdir -p`, no inline comments); see ANSWERS.md, "Save your work".

- [x] **The Grafana dashboard shows requests, latency, predicted churn rate, mean probability, mean `monthly_charges` and the model version.**
  Screenshot `docs/screenshots/lab-4.1-grafana-dashboard.png` (dashboard "Churn API - service and model", folder "MLOps course"). The panel queries, run through Grafana during the drift:
  ```
  Requests per second   -> status=200 0.436, status=422 0
  Latency p50 / p95     -> 0.0175 s / 0.02425 s
  Predicted churn rate  -> 0.4077
  Mean probability      -> 0.4271
  Mean monthly_charges  -> 73.91
  Model version served  -> churn_model_info{version="2"} 1
  ```

- [x] **You wrote the four PromQL queries.**
  ```
  sum(rate(churn_api_requests_total{endpoint="/predict"}[1m]))                                                -> 0.224 (0.38 during the loop)
  histogram_quantile(0.95, sum by (le) (rate(churn_api_request_latency_seconds_bucket{endpoint="/predict"}[5m]))) -> 0.0245
  sum(rate(churn_predictions_total{label="churn"}[5m])) / sum(rate(churn_predictions_total[5m]))              -> 0.206 (page 0.205)
  sum(increase(churn_api_requests_total{endpoint="/predict", status="422"}[1h]))                              -> 3.64  (page 3.36)
  ```

- [x] **`ChurnRateShift` fired during the drifted traffic.**
  ```
  0s    17:46:43 state=inactive share=0.206
  151s  17:49:13 state=pending  share=0.35
  211s  17:50:14 state=firing   share=0.399
  ```
  Screenshot `docs/screenshots/lab-4.1-prometheus-alerts.png` (ChurnRateShift FIRING (1)).

- [x] **Advanced (Step 6): recording rules loaded.**
  ```
  promtool check rules /etc/prometheus/alerts.yml  ->  SUCCESS: 5 rules found
  churn:predicted_churn_share:rate5m = 0.33555555555555555  (query 3 = 0.33555555555555555)
  churn:predict_latency_p95:rate5m   = 0.030
  ```

- [x] **Committed.**
  ```
  git log --oneline -3
  5d74959 Add recording rules for the predicted churn share and the p95 latency
  06215fd Add the monitoring stack: Prometheus, alerts and a Grafana dashboard
  04fc70b Add the Lab 3.4 answers and checkpoint
  ```
