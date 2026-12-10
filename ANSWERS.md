# Lab 3.1 – Serve the model with FastAPI

## Setup
Copied `lab2/lab-2.4` (without `.venv`, with `mlflow.db` and `models/champion/`), `uv sync --extra train`.
Starting check: `models/champion/model.joblib` and `metadata.json` exist (v2), `uv run pytest` → 35 passed.

## Step 1 – install
`uv add "fastapi>=0.115" "uvicorn>=0.30" "prometheus-client>=0.20"` → fastapi 0.166.0, uvicorn 0.56.0, prometheus-client 0.26.0 (main dependencies, because the serving container imports them). `httpx` was already a dev dependency.

## Step 2 – the API (`src/churn/api.py`)
**Q1: Where is the model loaded, and how many times?** In `lifespan`, once when the server starts. It is kept in `app.state.model`, never loaded per request.

**Q2: Why `def predict` and not `async def`?** Prediction is CPU work. FastAPI runs `def` endpoints in a thread pool, so the event loop keeps accepting other requests. With `async def`, the computation would block the whole server.

**Q3: The CRM sends `"tenure_month": 5` (typo). What happens?** A 422 with two errors (my real output):
```
{"type":"missing","loc":["body","customers",0,"tenure_months"],"msg":"Field required", ...}
{"type":"extra_forbidden","loc":["body","customers",0,"tenure_month"],"msg":"Extra inputs are not permitted","input":5}
```
The second error exists because of `extra="forbid"`: a typo fails loudly instead of being ignored.

**Q4: Why `create_app()` and not a module-level app?** Tests can build several apps with other models, log files and API keys, each with its own Prometheus registry (counters start at 0). `app = create_app()` at the bottom reads the env vars for production.

## Step 3 – run it
`MODEL_PATH=models/champion/model.joblib uv run uvicorn churn.api:app --port 8000` → `Uvicorn running on http://127.0.0.1:8000`. `/docs` returns 200.
```
GET /health  → {"status":"ok"}
GET /model   → {"version":2,"model_name":"churn-classifier","alias":"champion","run_id":"744563d55d1843988221f8fe69a8bb25","tags":{"test_roc_auc":"0.8571",...}}
POST /predict (docs example) → {"model_version":"2","predictions":[{"customer_id":"C042-000123","churn_probability":0.9495,"churn":true}]}
POST /predict (loyal two-year customer) → {"customer_id":null,"churn_probability":0.0033,"churn":false}
```
0.9495 is the same as the page.

**Exercise – invalid requests (real 422 messages):**
| Request | `loc` | `msg` |
|---|---|---|
| `tenure_months: -3` | `["body","customers",0,"tenure_months"]` | Input should be greater than or equal to 0 |
| `contract: "weekly"` | `[...,"contract"]` | Input should be 'month-to-month', 'one-year' or 'two-year' |
| no `support_calls` | `[...,"support_calls"]` | Field required |
| `customers: []` | `["body","customers"]` | List should have at least 1 item after validation, not 0 |
| 1 001 customers | `["body","customers"]` | List should have at most 1000 items after validation, not 1001 |

The category error is the most useful one: it lists the allowed values, so the CRM team can fix it without asking us.

## Step 4 – tests
`uv run pytest tests/test_api.py -v` → **15 passed** (12 functions, one parametrised 4 times), same as the page.

**Q1: Why a small fixture model and not `models/champion/model.joblib`?** The tests must run anywhere (CI), fast and always the same. `models/champion/` is git-ignored, so it does not exist in CI. The tests check the service, not the model quality.

**Q2 – break it on purpose: `le=72` → `le=100` for `tenure_months`.**
- With the original tests: **15 passed**. Nothing fails, because no test sends a tenure between 73 and 100. The bug is invisible.
- Fix: I added `("tenure_months", 80)` to `test_invalid_input_is_rejected`. With the bug still there: `FAILED tests/test_api.py::test_invalid_input_is_rejected[tenure_months-80]`.
- Restored `le=72` → **16 passed**. The new test case stays in the file.

**Schemathesis aside** (`uvx schemathesis run http://localhost:8000/openapi.json --max-examples 30`): 90 generated cases, **no 5xx**. It reported 4 findings, all gaps between the code and the OpenAPI docs, not crashes:
- ST105: `/metrics` returns `text/plain` (Prometheus format), but the docs say `application/json`.
- ST401 and ST201: `/predict` accepts any or no `X-API-Key`, because `CHURN_API_KEY` was not set in this run (key check off by design; see Step 8).
- ST103: a body of raw bytes gets a 400 (invalid JSON), which is not in the documented codes (200, 422).

I left the code as on the page and only recorded these findings.

## Step 5 – batch scoring
```
batch: 999 scored (reports\scores.csv), 1 quarantined (reports\quarantine.csv)
customer_id,churn_probability,model_version
C021-000516,0.9717,2
C021-000526,0.9218,2
C021-000523,0.9129,2
--- reports/quarantine.csv
C021-000005,2,58.77,116.05,0,weekly,card,dsl,0,"contract: isin(['month-to-month', 'one-year', 'two-year'])"
```
Same as the page (Windows prints `\` in paths).

**Exercise – 300 of 1 000 rows have an empty `support_calls`.** I tested it (rows 0–299 emptied):
```
churn.schema.BatchError: columns too empty: {'support_calls': 0.3}
```
Nothing was written. `check_batch` refuses a file where a column has more than 5 % missing values. That is correct: quarantining 30 % and calling the other 70 % would look normal, but the file is broken. It must fail loudly and be fixed upstream.

## Step 6 – latency (scratch `latency.py`, deleted afterwards)
| Customers per request | p50 | p95 | per customer (p50) |
|---|---|---|---|
| 1 (200 calls) | 13.6 ms | 16.8 ms | 13.6 ms |
| 100 (50 calls) | 13.7 ms | 17.4 ms | 0.14 ms |
| 1 000 (50 calls) | 33.9 ms | 115.1 ms | 0.03 ms |

Difference with the page: the page shows p50 ≈ 6 ms and ≈ 21 ms for 1 000. My laptop on Windows is about 2× slower, but the trend is the same: **batching makes the cost per customer drop a lot** (13.6 ms → 0.03 ms). The `max` of about 2 060 ms is only the first request: on Windows, `localhost` first tries IPv6 (`::1`) and waits ~2 s before falling back to 127.0.0.1.

## Step 7 – wrap up
`make serve` (Makefile target with `MODEL_PATH` and `PREDICTION_LOG`), `logs/` added to `.gitignore`.
```
{"status":"ok"}
{ "version": 2, "model_name": "churn-classifier", "alias": "champion", "run_id": "744563d55d1843988221f8fe69a8bb25", ...
```
One prediction wrote a line to `logs/predictions.jsonl` (timestamp, model_version "2", the inputs, churn_probability 0.9495).
`uv run pytest` → 51 passed. Commit: `Serve the champion model with a validated FastAPI service`.

## Step 8 (advanced) – trace and protect
API started with `CHURN_API_KEY=s3cret`:
```
401                                  # no key
HTTP/1.1 200 OK                      # with X-API-Key: s3cret
x-request-id: crm-7f3a               # our id is echoed back
```
Access log (server terminal):
```
{"request_id": "6fcccc0245bb4dfba85b164d1b39edc1", "method": "POST", "path": "/predict", "status": 401, "duration_ms": 1.5}
{"request_id": "crm-7f3a", "method": "POST", "path": "/predict", "status": 200, "duration_ms": 64.7}
```
Same as the page (only the durations and the random id differ). I unset the key afterwards so later labs don't get 401.

**Exercise – log the full request body "to debug faster"?** No. The body has customers' personal data (contract, charges, senior status). Putting it in access logs makes many copies in a system that many people can read and that keeps data for a long time. The GDPR does not allow that without a reason and a retention policy. Log only identifiers and metadata (request id, status, duration, model version). The detailed prediction log (Day 4) stays separate, with access control and a retention period.
