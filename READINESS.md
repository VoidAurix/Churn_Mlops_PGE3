# Production readiness review: churn-classifier

Lab 4.4, Steps 8 and 9. Reviewed on 2026-12-18 against the code in this repository (tag `lab-4.4`) and model version 3 (`models:/churn-classifier@champion`).
Rule used for the Evidence column: every row points to something you can check (a file, a command and its output, or a CI run). `none` marks a gap. The gaps are the risks to fix in the capstone.

## Readiness checklist

| Area | Question | Where in the project | Evidence |
|---|---|---|---|
| Reproducibility | Can anyone rebuild this exact model from a commit? | Git, `uv.lock`, DVC, `dvc.lock` | `uv.lock` and `dvc.lock` are committed; data versions are tagged `data-v1` and `data-v2`. `dvc repro` on tag `data-v2` rebuilt v3 with the same numbers (CV ROC AUC 0.8763, test ROC AUC 0.8714, Lab 4.3). CI job `train` re-runs the pipeline from committed files on every push (ci run #9, commit `f15c1cf`, green). |
| Data | Is the input validated? Is the data versioned and documented? | pandera, Pydantic, DVC, case study | pandera contract in `src/churn/schema.py` stops training on bad data (Lab 1.2: 997 valid / 3 quarantined on the corrupted week). The API validates every request with Pydantic (`Customer`, `PredictRequest` in `src/churn/api.py`): `tenure_months: -5` returns 422 (Lab 4.1). Raw data is tracked by DVC (`data/raw/customers.csv.dvc`) and pushed to the remote. Documentation: training data section of `MODEL_CARD.md`. |
| Quality | Does it pass a quality gate, beat a baseline, behave sensibly on slices? | `evaluate`, model tests | Gate `min_roc_auc: 0.75` in `params.yaml`, enforced by `churn.evaluate` (the impossible 0.95 gate failed the `train` check in PR #2, Lab 3.3). Baseline: "nobody churns" accuracy is reported by `train`. Slice test: senior vs non-senior gap < 0.10 in `tests/test_model.py`. 55 test functions in `tests/`. |
| Lineage | From a prediction, can we find the model, run, data and code? | Model version in responses, registry tags, MLflow | `GET /model` returns the version and metadata of the served model; Prometheus metric `churn_model_info{version=...}`. Registry tags on v3: `git_commit`, data tag `data-v2`, MLflow run `0609dd4d3656482293114f168417454f`; v2 is tagged `replaced_by: 3`. **Gap:** single prediction responses do not carry a request id stored with the input. |
| Delivery | Is it built, tested and published automatically? Can we roll back in minutes? | CI/CD, image tags, aliases | `.github/workflows/ci.yml`: jobs `quality`, `train`, image published to `ghcr.io/voidaurix/churn_mlops_pge3` (all main runs green, #1 to #9). Rollback rehearsed in 28 s by moving the `@champion` alias back to v2 (Lab 4.3). Canary router with automatic rollback at 9 % errors over 22 calls (Lab 4.4). Branch protection on `main` enforced since 2026-12-18 (ruleset `protect-main`: pull request required, checks `quality` + `train`, no force push), after the repo was made public. |
| Operations | Do we see latency, errors, inputs, predictions? Who is alerted? | Prometheus, Grafana, alerts | `monitoring/prometheus.yml`, Grafana dashboard (`docs/screenshots/lab-4.1-grafana-dashboard.png`). Alerts in `monitoring/alerts.yml`: `ApiDown` fired after ~40 s and `ChurnRateShift` fired at 0.40 in Lab 4.1 (`docs/screenshots/lab-4.1-prometheus-alerts.png`); `HighLatencyP95` defined. **Who is alerted: none.** There is no Alertmanager, so an alert is only visible if someone opens Prometheus. |
| Drift | Will we notice when it degrades? Is retraining defined? | Drift report, retraining loop | `churn.monitoring` produces PSI per feature, a domain classifier and real performance per week (`reports/drift-week7/8/9.json`, Lab 4.2: ROC AUC 0.8458 / 0.796 / 0.7699). Retraining loop done once in Lab 4.3 (v3 promoted: 0.8942 vs 0.796 on week 8, bootstrap CI [+0.0624, +0.1367]). **Gap:** `.github/workflows/drift-check.yml` is written, but its weekly schedule is commented out, so nothing runs automatically. |
| Documentation | Is there a model card with intended and out-of-scope uses? | `MODEL_CARD.md` | `MODEL_CARD.md` (v3): intended use, out-of-scope uses, training and evaluation data, metrics, limitations, ethics, owners. **Gap:** the per-slice table was not recomputed for v3. |
| Responsibility | Are risks for people assessed? Is there human oversight? | AI Act assessment (Step 9) | Assessment below, dated 2026-12-18. Human oversight: the model only ranks customers; the retention team decides whom to call. Senior slice is checked in tests. **Gap:** not reviewed by a legal or compliance team (course project). |

### Gaps to fix (capstone risks)
1. No one receives alerts: add Alertmanager (or a webhook to email or Slack).
2. Drift check is not scheduled: enable the cron in `drift-check.yml` once a shared MLflow server and labelled data exist.
3. ~~Branch protection not enforced~~: fixed on 2026-12-18 (repo made public, ruleset `protect-main` active).
4. Per-slice metrics missing for v3: recompute and add them to the model card.
5. No legal review of the AI Act assessment.

## AI Act assessment (Step 9)

Date: 2026-12-18. Status: draft, to be reviewed by legal or compliance and revisited when the model, the data or the regulation's guidance changes.

### 1. TelcoNova churn ranking (this project)
- **Use:** rank customers by churn risk so the retention team can call the ~60 highest-risk customers per 1,000.
- **Deployment of the next version:** canary with sticky assignment (as in Lab 4.4); shadow mode first if the feature set changes.
- **Guardrails:** error rate and p95 latency (automatic rollback); share of predicted churners vs the champion (alarm above 15 points, human review); retention rate of called customers against a control group that is not called.
- **Risk level: minimal risk.** It is not in the high-risk list of Annex III: it is marketing analytics, it does not decide access to a service, and a human decides each call.
- **Why not higher:** no decision about credit, employment or access to essential services is taken by the model.
- **Governance anyway:** GDPR applies fully (purpose limitation, data minimisation, retention period; customer ids are not features). Check that seniors (`is_senior`) are not treated less favourably: slice test in CI, and the senior gap is reported in the model card.

### 2. TelcoNova credit check (phone on a 24-month instalment plan)
- **Use:** decide whether a new customer may pay a phone in instalments.
- **Deployment:** shadow mode against the current rule-based decision first, then a canary with human review of every refusal. Never a direct switch.
- **Guardrails:** refusal rate per group, agreement with the current rules, appeal rate, default rate after 6 and 12 months.
- **Risk level: high risk.** Evaluating the creditworthiness of natural persons is listed in Annex III of the AI Act.
- **Governance:** risk-management system, data governance (representative data, bias checks), technical documentation, automatic logging of each decision, human oversight with the power to override, clear explanation to the applicant. GDPR Article 22: no decision based solely on automated processing without safeguards (human intervention, right to contest).

### 3. Recruiting start-up ranking CVs (top 10 % invited to interview)
- **Use:** rank applicants; only the top 10 % get an interview.
- **Deployment:** shadow mode only, with a fairness audit per protected group, before any real use. Human review of every rejection. Deciding not to deploy is an acceptable result.
- **Guardrails:** selection rate per group (four-fifths rule as an alarm), recall per group, drift in applicant profiles.
- **Risk level: high risk.** Employment and recruitment (selecting candidates) is listed in Annex III.
- **Why it is risky:** historical hiring data often encodes past discrimination, and the model would repeat it at scale.
- **Governance:** same obligations as the credit case, plus transparency to candidates that an AI system is used, and continuous monitoring of selection rates per group.

## Steps 7 and 10 (no file to commit)
- **Step 7 (move the canary):** after a rollback the router stays at 0 % until a human resumes it with `PUT /router/canary {"percent": 5}`. Answers to the exercise questions are in `ANSWERS.md` (bucket logic 5 → 25 → 5, same model across replicas thanks to the SHA-256 bucket, business guardrail on the predicted churn rate).
- **Step 10 (MLflow tracing):** ran the scratch `trace_demo.py` (not committed, as the page says): `@mlflow.trace` on `answer` (parent) and `retrieve` (`span_type="RETRIEVER"`), experiment `retention-assistant`. Output: `Suggested offer for C042-000001: 10% off the next 6 months`, then one trace with `state OK`, `execution_duration 94` ms (page: 25 ms; machine-dependent). With MLflow 3.18, `search_traces` takes `locations=[experiment_id]` instead of `experiment_names`.
