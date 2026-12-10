# Lab 3.1 – Checkpoint

- [x] **`make serve` starts the API and `/docs` shows the documented schema**
  ```
  $ make serve
  MODEL_PATH=models/champion/model.joblib PREDICTION_LOG=logs/predictions.jsonl \
  uv run uvicorn churn.api:app --reload --port 8000
  INFO:     Uvicorn running on http://127.0.0.1:8000
  $ curl -s -o /dev/null -w "%{http_code}\n" localhost:8000/docs
  200
  $ curl -s localhost:8000/health
  {"status":"ok"}
  ```

- [x] **`/predict` returns probabilities and the model version; invalid inputs get a 422**
  ```
  $ curl -s -X POST localhost:8000/predict -H "Content-Type: application/json" -d '{"customers":[{ docs example }]}'
  {"model_version":"2","predictions":[{"customer_id":"C042-000123","churn_probability":0.9495,"churn":true}]}
  $ ... contract "weekly"
  {"detail":[{"type":"literal_error","loc":["body","customers",0,"contract"],"msg":"Input should be 'month-to-month', 'one-year' or 'two-year'", ...}]}
  ```

- [x] **`uv run pytest` passes, API tests included**
  ```
  $ uv run pytest tests/test_api.py -q
  16 passed            (15 from the page + the tenure_months=80 case from the exercise)
  $ uv run pytest -q
  51 passed
  ```

- [x] **`src/churn/batch.py` produces a sorted CSV of scores**
  ```
  $ uv run python -m churn.batch --input data/production/week.csv --output reports/scores.csv
  batch: 999 scored (reports\scores.csv), 1 quarantined (reports\quarantine.csv)
  $ head -4 reports/scores.csv
  customer_id,churn_probability,model_version
  C021-000516,0.9717,2
  C021-000526,0.9218,2
  C021-000523,0.9129,2
  ```
