# Lab 4.4 answers: shadow, canary, audit and govern

Environment: Windows 11, PowerShell 5.1, uv. Folder `lab4/lab-4.4`, copied from `lab4/lab-4.3`. The APIs and the
router ran with `uvicorn` directly (no Docker in this lab), one background process each, and were all stopped at
the end (ports 8000–8002 free).

## Starting point
```
docker compose ps                         -> (nothing running)
Test-Path models/champion/model.joblib    -> True   (version 3, Lab 4.3)
uv run python -m churn.registry --help    -> usage: registry.py [-h] {register,promote,export,alias} ...
```
Same fix as in Lab 4.3: the experiment-1 paths in this lab's `mlflow.db` were repointed from `lab-4.3/mlruns/1`
to `lab-4.4/mlruns/1`, so the registry reads and writes inside this folder only. Both files are git-ignored.

## Step 1: Shadow mode in the churn API
`_shadow_scores` in `src/churn/api.py`: when `SHADOW_MODEL_PATH` is set, every request is also scored by the
shadow model. The `try ... except` counts a shadow failure (`churn_shadow_errors_total`) and swallows it, so the
client always gets the served model's answer. `churn_shadow_abs_diff` observes |p_shadow − p_served| for each
customer, and `churn_shadow_disagreements_total` counts the customers whose decisions differ at the threshold.
The shadow probabilities go to the prediction log only, never to the client.

## Step 2: Shadow the retrained model
```
uv run python -m churn.registry alias legacy 2                         -> @legacy now points to version 2
uv run python -m churn.registry export --alias legacy --out models/legacy  -> exported churn-classifier v2 (@legacy) to models\legacy
```
**Mismatch fixed:** `models/legacy/` was not git-ignored. Only `models/champion/` and `models/release/` were, so
the page's `git add .` in Step 6 would have committed a model binary. I added `models/legacy/` to `.gitignore`;
the model lives in the registry.

API started with `MODEL_PATH=models/legacy/model.joblib`, `SHADOW_MODEL_PATH=models/champion/model.joblib`,
`PREDICTION_LOG=logs/shadow.jsonl`, then:
```
uv run python -m churn.simulate --n 600 --drift 1.0 --seed 8
sent 600 customers (drift=1.0); predicted churners: 266 (44.3%); actual churn rate 27.8%
churn_shadow_disagreements_total 174.0
churn_shadow_abs_diff_count 600.0
churn_shadow_abs_diff_sum 137.19856306589222
churn_shadow_errors_total 0.0
Get-Content logs/shadow.jsonl -Tail 1
{"timestamp": "2026-12-15T23:35:31+00:00", "model_version": "2", "customer_id": "C008-000599", ..., "churn_probability": 0.4389, "shadow_probability": 0.2302}
```
**Identical to the page** (174, 600, 137.1986, 0). The mean difference is 137.2 / 600 = 0.23, and the models
disagree on 174 / 600 = 29 % of the customers. The labels (`labeled_8.csv`) show that v3 is right: ROC AUC
0.894 vs 0.796 (Lab 4.3).

### Exercise: the latency cost of the shadow
`latency.py` of Lab 3.1 was a deleted scratch file, so I recreated a minimal one outside the repository: 200
calls of one customer to `http://127.0.0.1:8000/predict` after 5 warm-up calls, reporting p50 and p95.
| API | p50 | p95 |
|---|---|---|
| v2 + v3 in shadow | 25.3 ms | 46.7 ms |
| v2 alone (restarted without `SHADOW_MODEL_PATH`) | 14.8 ms | 34.5 ms |

The shadow adds about 10 ms at p50: the second `predict_proba` plus the extra log and metric work, done inline.
Lab 3.1 measured a 13.6 ms p50 for one model on this laptop, and these numbers are consistent with it.

**How to avoid the cost in production:** score the shadow asynchronously. Return the response first and score
the shadow in a background task, or replay the prediction log offline against the challenger. Mirroring at the
load balancer (Istio, KServe) sends a copy of the traffic to a separate shadow deployment, which takes the cost
off the serving path entirely.

## Step 3: Design the shadow panels
```
# 1. Share of customers on which the two models disagree, over 5 minutes (0.29 in Step 2)
rate(churn_shadow_disagreements_total[5m]) / rate(churn_shadow_abs_diff_count[5m])
# 2. Mean absolute difference of probability, over 5 minutes (0.23 in Step 2)
rate(churn_shadow_abs_diff_sum[5m]) / rate(churn_shadow_abs_diff_count[5m])
```
`_count` grows by one per customer scored and `_sum` by that customer's difference, so a ratio of their rates
is a share or a mean. To show them, the API container of the stack must run with `SHADOW_MODEL_PATH` (shadow
model copied into the image), and two panels with these queries are added to `churn-api.json`.

## Step 4: The canary router
`src/churn/router.py` and `tests/test_router.py` were copied from the page, then `ruff format` was run.
```
uv add "httpx>=0.27"            -> "httpx>=0.27" added to [project] dependencies (it was only a dev dependency)
uv run pytest tests/test_router.py -v
======================== 7 passed, 1 warning in 6.07s =========================
```
`7 passed`, including `test_a_failing_canary_is_hidden_from_clients_then_rolled_back`.

## Step 5: Run a 25 % canary
Three processes: champion v2 on 8001 (`MODEL_PATH=models/legacy/model.joblib`, no shadow variables), canary v3 on
8002 (`MODEL_PATH=models/champion/model.joblib`), and router on 8000 (`CANARY_PERCENT=25`). Checks:
`8001 /model -> {"version":2`, `8002 /model -> {"version":3`,
`/router -> {"percent":25,"rolled_back":false,...}`.
```
uv run python -m churn.simulate --n 1000 --drift 1.0 --seed 8
sent 1000 customers (drift=1.0); predicted churners: 405 (40.5%); actual churn rate 31.4%
churn_router_customers_total{variant="canary"} 246.0
churn_router_customers_total{variant="champion"} 754.0
churn_router_predicted_churners_total{variant="canary"} 74.0
churn_router_predicted_churners_total{variant="champion"} 331.0
```
**Identical to the page.** 24.6 % of the customers went to the canary. The canary flags 74 / 246 = 30 % as
churners and the champion 331 / 754 = 44 %, for a real churn rate of 31.4 %: the canary is much closer to reality.

### Exercise: which model answers this customer?
```
C042-000123 79
C042-000124 23
C000-000001 13
```
(The same in a second, separate process.)
1. **At 25 %:** C042-000124 (23) and C000-000001 (13) go to the canary, C042-000123 (79) does not. **At 5 %:**
   none of them. **At 100 %:** all three. A customer is in the canary when its bucket is below the percentage.
2. **Do the buckets change when run again elsewhere?** No. SHA-256 of the id gives the same number in every
   process and on every machine, so the assignment is sticky across restarts and replicas. Python's `hash()` is
   randomised per process and would not be.
3. **246, not 250: is the router wrong?** No. Each customer is like a roll of a 100-sided die. The standard
   deviation of the share over 1 000 customers is √(0.25 × 0.75 / 1000) ≈ 1.4 points, and 24.6 % is well within it.

## Step 6: Break the canary, automatic rollback
Canary API (8002) stopped; champion and router left running:
```
uv run python -m churn.simulate --n 1500 --drift 1.0 --seed 9
sent 1500 customers (drift=1.0); predicted churners: 636 (42.4%); actual churn rate 31.1%     (exit=0, no error)
{"percent":0,"rolled_back":true,"reason":"canary error rate 9% over the last 22 calls","canary_error_rate":0.091,"canary_calls_watched":22}
churn_router_calls_total{outcome="ok",variant="canary"} 20.0
churn_router_calls_total{outcome="ok",variant="champion"} 50.0
churn_router_calls_total{outcome="error",variant="canary"} 2.0
churn_router_canary_percent 0.0
churn_router_rollbacks_total 1.0
```
**Identical to the page.** In Step 5 the canary answered 20 calls (one per batch of 50). The first two calls of
this step failed, and those customers were re-sent to the champion, so the client saw no error. With 2 errors in
22 calls (9 % > 5 %, at least 20 calls watched), the guardrail set the canary to 0 % by itself. All 2 500
customers of Steps 5 and 6 got a prediction. `churn_router_rollbacks_total` going up is what should page someone.

```
uv run pytest      -> 66 passed, 1 warning in 10.14s
git add .
git commit -m "Add a canary router with sticky assignment and automatic rollback"
```

## Steps 7 to 10: homework (not run, as instructed)
### Step 7: Move the canary, step by step (summary)
Restart the canary API, then `PUT /router/canary {"percent": 5}` to resume after the rollback. The expected
answer is `{"percent":5,"rolled_back":false,"reason":null,...}`. The router stays at 0 % after a rollback until
a human decides. The exercise answers, from the router's code:
- **5 → 25 keeps a customer in the canary, 25 → 5 does not.** In the canary means bucket < percent. Buckets 0–4
  are below both values. Going down to 5 sends buckets 5–24 back to the champion, which is why rollouts only move
  upwards.
- **3 router replicas:** a customer still always sees the same model, because the SHA-256 bucket is the same on
  every replica and after every restart. With `random.random() < 0.25`, the same customer would flip between
  models from one call to the next, and the per-variant metrics would mix the same customers.
- **A business guardrail:** the canary's predicted churn rate against the champion's on the same window, with an
  alarm above 15 points (here 30 % vs 44 %, a 14-point gap explained by the drift and confirmed by the labels).
  Business guardrails go to human review; technical ones (errors, latency) can act automatically.
- **Promote after the canary, not before:** the registry alias stays on the old champion until 100 % has held
  through a full business cycle.

### Step 8: Production readiness review (summary)
`READINESS.md` would copy the 9-row checklist and add an Evidence column. The evidence I would write from this
repository, with "none" marking the capstone risks:

| Area | Evidence available in this repo |
|---|---|
| Reproducibility | `uv.lock`, `dvc.lock`, tags `data-v1` / `data-v2`; `dvc repro` rebuilt v3 identically (cv 0.8763, ROC AUC 0.8714) |
| Data | pandera contract and Pydantic `PredictRequest` (422 on `tenure_months: -5`, Lab 4.1); data versioned in DVC |
| Quality | quality gate `min_roc_auc: 0.75` in `params.yaml`; baseline in `train`; slice tests (seniors gap < 0.10) |
| Lineage | `/model` returns version and run id; registry tags `git_commit`, `replaced_by`; MLflow run `0609dd4d…` |
| Delivery | `ci.yml` and `release.yml` (Lab 3.3); rollback rehearsed in 28 s (Lab 4.3); canary router with automatic rollback |
| Operations | `monitoring/alerts.yml`: `ChurnRateShift` and `ApiDown` fired in Lab 4.1; **nobody is alerted (no Alertmanager)** |
| Drift | `churn.monitoring` reports (Lab 4.2), retraining loop (Lab 4.3); `drift-check.yml` is a design only, **not scheduled** |
| Documentation | `MODEL_CARD.md` v3 with intended and out-of-scope uses; **per-slice metrics not recomputed for v3** |
| Responsibility | AI Act assessment below (Step 9), **not reviewed by a legal team** |

### Step 9: Classify use cases under the AI Act (summary)
| Scenario | Deployment and guardrails | AI Act level and governance |
|---|---|---|
| TelcoNova churn ranking (our case) | Canary (shadow first for a new feature set); error rate, latency, predicted-churner share, retention of called customers vs a control group | **Minimal risk** (marketing analytics, a human makes the call). GDPR applies fully: purpose, minimisation, retention, and a check that seniors are not treated less favourably |
| TelcoNova credit check (24-month instalment plan) | Shadow against the current rules, then a canary with human review of every refusal | **High risk** (creditworthiness of natural persons). Risk management, data governance, technical documentation, decision logging, human oversight, explanations to applicants, GDPR Art. 22 safeguards (human intervention, right to contest) |
| Recruiting start-up ranking CVs (top 10 % interviewed) | Shadow with a fairness audit per protected group before any use, human review of every rejection, monitoring of selection rates per group | **High risk** (employment). Historical hiring data often encodes discrimination; transparency to candidates; deciding not to deploy is a valid outcome |

The assessment should be dated (2026-12-16), reasoned and reviewed by legal or compliance, then revisited as the regulation's guidance changes.

### Step 10: Trace an LLM-style application with MLflow (summary)
The scratch `trace_demo.py` decorates `retrieve` (`span_type="RETRIEVER"`) and `answer` with `@mlflow.trace`,
logs to the experiment `retention-assistant` in `sqlite:///mlflow.db`, then calls `mlflow.search_traces`.
Expected: one trace in state `OK` with its duration. In the MLflow UI (GenAI view), it shows a parent span
`answer` with the child `retrieve`, and their inputs, outputs and durations. `mlflow.openai.autolog()` would trace
real LLM calls (prompt, tokens, cost).

## Differences with the page (summary)
| Item | Page | Mine | Why |
|---|---|---|---|
| `models/legacy/` | not mentioned | added to `.gitignore` | otherwise `git add .` commits a model binary |
| MLflow paths | n/a | repointed to `lab-4.4/mlruns/1` | registry self-contained per lab folder |
| Shadow latency cost | "a few milliseconds" | +10.5 ms at p50 (25.3 vs 14.8 ms) | Windows laptop about 2× slower (as in Lab 3.1) |
| Processes | 4 terminals | background `uvicorn` processes, stopped at the end | same commands |
| Shadow, canary, rollback, buckets | — | identical numbers | — |
| Steps 7–10 | advanced | not run, summarised above | homework, per your instruction |
