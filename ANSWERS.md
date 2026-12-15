# Lab 4.1 answers: metrics, dashboards and alerts that matter

Environment: Windows 11, PowerShell 5.1, Docker Desktop (Compose v5.8.1), GNU Make 4.4.1, uv.
Folder `lab4/lab-4.1`, copied from `lab3/lab-3.4` (same Git history). Champion served: registry version 2.

## Starting point
```
Test-Path models/champion/model.joblib   ->  True
docker compose version                   ->  Docker Compose version v5.8.1
```

## Step 1: Read the instrumentation
The four parts are in `src/churn/api.py`: the `Metrics` class (line 109, six metrics plus the three
`churn_shadow_*` for Lab 4.4, and the `for label in ("churn", "stay")` loop that creates both
prediction counters at 0), the `observe` middleware (line 194, skips `/metrics`), the counter and
histogram updates in `predict`, and `GET /metrics` (line 270).

API run locally with `uv run uvicorn churn.api:app --port 8000` (MODEL_PATH and PREDICTION_LOG set), one
customer sent, then `/metrics` filtered:
```
churn_api_requests_total{endpoint="/health",status="200"} 1.0
churn_api_requests_total{endpoint="/predict",status="200"} 1.0
churn_api_requests_created{endpoint="/health",status="200"} 1.7973527448532355e+09
churn_api_requests_created{endpoint="/predict",status="200"} 1.7973527479101944e+09
churn_predictions_total{label="churn"} 1.0
churn_predictions_total{label="stay"} 0.0
churn_predictions_created{label="churn"} 1.7973527434126308e+09
churn_predictions_created{label="stay"} 1.7973527434126308e+09
churn_model_info{version="2"} 1.0
```
Same as the page. The extra `/health` lines come from my readiness check (`curl /health` before sending).

PowerShell 5.1 note: the page's `-d '{"customers": ...}'` loses its inner double quotes when passed to
`curl.exe` (PS 5.1 strips them for native programs), which gives a 422. I escaped them as `\"`.

## Step 2: Configure Prometheus and Grafana
Created, verbatim from the page: `monitoring/prometheus.yml`, `monitoring/alerts.yml`,
`monitoring/grafana/provisioning/datasources/prometheus.yml`,
`monitoring/grafana/provisioning/dashboards/dashboards.yml`, `monitoring/grafana/dashboards/churn-api.json`
(`python -m json.tool` OK).

## Step 3: Start the stack
```
docker compose ps
NAME                  IMAGE                    SERVICE      STATUS                    PORTS
lab-41-api-1          churn-api:local          api          Up 16 seconds (healthy)   0.0.0.0:8000->8000/tcp
lab-41-grafana-1      grafana/grafana:12.1.0   grafana      Up 15 seconds             0.0.0.0:3000->3000/tcp
lab-41-prometheus-1   prom/prometheus:v3.5.0   prometheus   Up 16 seconds             0.0.0.0:9090->9090/tcp

curl.exe -s localhost:9090/api/v1/targets | Select-String ...   ->  "health":"up"

promtool check config  ->  SUCCESS: 1 rule files found / SUCCESS: ... is valid prometheus config file syntax
promtool check rules   ->  SUCCESS: 3 rules found
```
- `/targets`: `churn-api` UP. `/alerts`: ApiDown, HighLatencyP95 and ChurnRateShift all inactive.
- Grafana `/api/search?query=Churn`: `"title":"Churn API - service and model"`, `"folderTitle":"MLOps course"`; data source `Prometheus` provisioned.
- The container names start with `lab-41-` because Compose names the project after the folder (`lab-4.1`).

## Step 4: Send traffic and query it
12 runs of `uv run python -m churn.simulate --n 150 --drift 0.0 --seed (10 + $i)`, 5 s apart (17:44:16 → 17:45:53):
```
sent 150 customers (drift=0.0); predicted churners: 31 (20.7%); actual churn rate 28.7%
sent 150 customers (drift=0.0); predicted churners: 34 (22.7%); actual churn rate 30.7%
sent 150 customers (drift=0.0); predicted churners: 29 (19.3%); actual churn rate 29.3%
sent 150 customers (drift=0.0); predicted churners: 31 (20.7%); actual churn rate 29.3%
sent 150 customers (drift=0.0); predicted churners: 31 (20.7%); actual churn rate 26.7%
sent 150 customers (drift=0.0); predicted churners: 30 (20.0%); actual churn rate 22.0%
sent 150 customers (drift=0.0); predicted churners: 28 (18.7%); actual churn rate 21.3%
sent 150 customers (drift=0.0); predicted churners: 38 (25.3%); actual churn rate 30.7%
sent 150 customers (drift=0.0); predicted churners: 25 (16.7%); actual churn rate 30.7%
sent 150 customers (drift=0.0); predicted churners: 25 (16.7%); actual churn rate 21.3%
sent 150 customers (drift=0.0); predicted churners: 29 (19.3%); actual churn rate 20.7%
sent 150 customers (drift=0.0); predicted churners: 38 (25.3%); actual churn rate 30.7%
```
Peak `/predict` rate during the loop: 0.38 req/s (page: about 0.4). Predicted churn about 20 %, latency p50 ≈ 18 ms, p95 ≈ 24 ms.

The simulator prints an actual churn rate (20–31 %) above the predicted one (≈ 20 %). The champion (v2)
flags fewer customers than really churn in these batches. The page's example (`31 (20.7%); actual 19.3%`) is only illustrative.

### PromQL exercise: my four queries
```
# 1. /predict requests per second over the last minute
sum(rate(churn_api_requests_total{endpoint="/predict"}[1m]))
# 2. p95 latency of /predict over 5 minutes
histogram_quantile(0.95, sum by (le) (rate(churn_api_request_latency_seconds_bucket{endpoint="/predict"}[5m])))
# 3. share of predicted churners over 5 minutes
sum(rate(churn_predictions_total{label="churn"}[5m])) / sum(rate(churn_predictions_total[5m]))
# 4. 422 responses in the last hour
sum(increase(churn_api_requests_total{endpoint="/predict", status="422"}[1h]))
```
Invalid request (`tenure_months: -5`) sent once, then 10 s later three more times: each printed `422`.
Results (17:46:30, via `/api/v1/query`):
| Query | Mine | Page (reference stack) |
|---|---|---|
| 1 requests/s | 0.224 (37 s after the loop ended; peak 0.38 during the loop) | ~0.4 |
| 2 p95 latency | 0.0245 s | a few tens of ms |
| 3 churn share | **0.206** | 0.205 |
| 4 422 in 1 h | **3.64** | 3.36 |

Query 4 is above 3 because `increase()` extrapolates to the edges of the window. The first request is not counted: it creates the `status="422"` series.

## Step 5: Fire an alert
24 runs of `--n 300 --drift 1.0 --seed (100 + $i)`, 10 s apart (17:46:43 → 17:54:28), 37–48 % predicted churners
per batch (actual churn 25–35 %). State of `ChurnRateShift`, polled every 5 s from `/api/v1/rules`:
```
0s    17:46:43 state=inactive share=0.206
151s  17:49:13 state=pending  share=0.35
211s  17:50:14 state=firing   share=0.399
value=3.994444444444444e-01 activeAt=2026-12-15T16:49:13Z
```
Page: pending after about 2 min 20 s, firing one minute later, share 0.37–0.38. Mine: pending after 2 min 31 s,
firing at 3 min 31 s, value 0.40. The few extra seconds come from my 1 min 50 s spent on the PromQL step (the
normal traffic was still in the window) and from Windows runs taking ~10 s longer per loop (starting `uv run`).
My batches were also slightly more drifted (≈ 43 % vs 44 %, so a value of 0.40 instead of 0.38 at the end).

Screenshots, taken with headless Edge while the alert fired: `docs/screenshots/lab-4.1-grafana-dashboard.png`
(six panels: requests/s, p50/p95, churn share 20 % → 44 %, mean probability 27 % → 45 %, mean
`monthly_charges` 62 € → 76 €, model "version 2") and `docs/screenshots/lab-4.1-prometheus-alerts.png`
(churn-api: FIRING (1), INACTIVE (2); ChurnRateShift FIRING).

Each panel query, run through Grafana's data-source proxy during the drift (all return data):
```
Requests per second [{{status}}]   -> status=200 0.436  status=422 0
Latency p50 / p95                  -> 0.0175 / 0.02425
Predicted churn rate (5 min)       -> 0.4077
Mean predicted churn probability   -> 0.4271
Mean monthly_charges               -> 73.91
Model version served               -> churn_model_info{version="2"} 1
```

Observed difference: Prometheus took no scrape for 153 s after 17:51:17. There was no error, `up` never went to 0
and the API kept answering the simulator. This shows as a short gap in the panels around 17:52. The likely cause
is the Docker Desktop VM stalling under load on this laptop. It did not affect the alert, which had already fired.

### Exercise: questions on ChurnRateShift
1. **Does the alert prove the model is wrong?** No. More predicted churners can mean that more customers really
   are at risk (the price increase), or that the inputs moved into a region where the model is wrong. It is a
   symptom that something changed, not a diagnosis. In my run, the actual churn rate of the drifted batches
   (≈ 30 %) also stayed far below the predicted share (≈ 43 %), which hints at the model over-reacting. Only
   labels can confirm that.
2. **What would you check first, and with which data?** First the inputs: which features moved (the dashboard
   already shows `monthly_charges` going from 62 € to 76 €; the Lab 4.2 drift report checks every feature from
   `logs/predictions.jsonl`). Then the real performance once the labels arrive (`data/production/labeled_<seed>.csv`).
   Also ask the business whether there was a price change, a campaign or a new offer.
3. **Where to send it in production, and which component?** To the on-call team that owns the model, through a
   channel they watch (chat or incident tool), with a link to the dashboard and a runbook. Prometheus only
   evaluates the rules. **Alertmanager** sends the notifications, groups them and silences them.

### Exercise: fire ApiDown on purpose
```
docker compose stop api     17:55:12
  0s state=inactive
 10s state=pending
 40s state=firing
target health=down lastError=Get "http://api:8000/metrics": context deadline exceeded
docker compose start api    17:55:53
 14s after start: state=inactive
churn_predictions_total{label="churn"} 0.0   (after the restart)
churn_predictions_total{label="stay"} 0.0
```
1. **How long does it take to fire, and why not at once?** 40 s here (page: about 35 s). The next scrape fails
   (≤ 5 s, plus the scrape timeout), so `up` becomes 0 and the alert goes pending. It fires once the condition
   has held for the 30 s of `for`. The delay tolerates one missed scrape without paging anyone. It went back to
   inactive 14 s after `start` (page: within 5 s), because the container first loads the model (≈ 10 s) before
   `/metrics` answers.
2. **What does /targets say?** The `churn-api` target is DOWN, with the error of the last scrape. Mine is
   `context deadline exceeded`: on Docker Desktop the scrape timed out instead of being refused (page: refused
   connection or no such host). The meaning is the same: Prometheus cannot read `/metrics`.
3. **What happens to the counters, and does it break `rate()`?** They restart from 0 (shown above). `rate()` and
   `increase()` detect the drop as a counter reset, not a negative rate, so the queries and dashboards stay
   correct. That is why `rate()` is always applied to a counter. `ApiDown` checks the scrape, not the quality of
   the answers: an API that answers 500 to everything is still "up".

### Save your work: Makefile up / down
**Mismatch with the page, fixed:** from PowerShell, GNU Make on Windows runs the recipes in `cmd.exe`:
```
make up
mkdir -p logs
A subdirectory or file logs already exists.      (cmd's mkdir has no -p)
...
docker compose up --build -d   # rebuild the API image ...
no such service: #                               (cmd has no inline comments)
```
Fix in the `Makefile`:
- `logs/` became an order-only prerequisite (`up: | logs`, with the rule `logs: mkdir logs`). Make creates the
  folder only when it is missing, and the command works in both `sh` and `cmd`.
- The comments at the end of recipe lines moved to their own Makefile comment lines.

Then `make up` ends with `Image churn-api:local Built`, the three containers `Running`, `api (healthy)` and target `"health":"up"`.
```
git commit -m "Add the monitoring stack: Prometheus, alerts and a Grafana dashboard"   -> 06215fd
```
`logs/` and `data/production/` are ignored by `.gitignore` (checked with `git status`: not listed).

## Step 6 (advanced): recording rules
Added the `churn-recording` group (two spaces, same level as `churn-api`) at the end of `monitoring/alerts.yml`.
```
promtool check rules /etc/prometheus/alerts.yml  ->  SUCCESS: 5 rules found
docker compose restart prometheus                ->  Container lab-41-prometheus-1 Started
(6 normal batches sent so that the 5-minute window is not empty)
churn:predicted_churn_share:rate5m = 0.33555555555555555
query 3                            = 0.33555555555555555
churn:predict_latency_p95:rate5m   = 0.02999999999999994
p95 query over 5m                  = 0.02999999999999992
groups: churn-api: 3 rules, churn-recording: 2 rules
```
The recorded series give the same value as query 3 under the new name, as expected. The share is 0.34 instead of
0.2 because the 5-minute window still holds the end of the drifted traffic.
The page gives no commit message for Step 6, so I used:
`git commit -m "Add recording rules for the predicted churn share and the p95 latency"` -> 5d74959.

## Differences with the page (summary)
| Item | Page | Mine | Why |
|---|---|---|---|
| curl JSON body in PowerShell | `-d '{"customers": ...}'` | `-d '{\"customers\": ...}'` | PS 5.1 strips inner quotes of native-exe arguments |
| Step 1 metrics | 3 metric families | + `/health` lines | my readiness check before sending |
| Container names | `churn-mlops-api-1` | `lab-41-api-1` | Compose project = folder name |
| Normal rate | ~0.4 req/s | 0.38 req/s peak | same |
| Query 3 / Query 4 | 0.205 / 3.36 | 0.206 / 3.64 | extrapolation of `increase()` |
| ChurnRateShift | pending ≈ 2:20, firing +1 min, 0.37–0.38 | pending 2:31, firing 3:31, 0.40 | slower loops on Windows, slightly more drifted batches |
| ApiDown | ~35 s to fire, refused connection | 40 s, `context deadline exceeded` | scrape timeout (5 s at most) + `for: 30s`; Docker Desktop network times out instead of refusing |
| Scrapes | continuous | one 153 s gap at 17:51 | Docker Desktop VM stall under load; no error, `up` stayed 1 |
| `make up` | `mkdir -p logs` + inline comments | order-only `logs` prerequisite, comments on own lines | GNU Make on Windows runs recipes in `cmd.exe` |
| Step 6 commit | none given | "Add recording rules for the predicted churn share and the p95 latency" | — |
