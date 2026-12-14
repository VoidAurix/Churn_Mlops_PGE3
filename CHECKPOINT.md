# Lab 3.2 – Checkpoint

- [x] **`make docker-build` builds the image; `make docker-run` serves predictions identical to `make serve`**
  ```
  $ make docker-build
  docker build --build-arg MODEL_DIR=models/champion -t churn-api:local .
  #21 naming to docker.io/library/churn-api:local done          (exit 0)
  $ docker images churn-api:local
  churn-api:local   7f845123ec21   684MB   156MB

  $ make serve            (Git Bash)  + 2 POST /predict
  {"model_version":"2","predictions":[{"customer_id":"C042-000123","churn_probability":0.9495,"churn":true}]}
  {"model_version":"2","predictions":[{"customer_id":null,"churn_probability":0.9664,"churn":true}]}
  $ make docker-run                   + the same 2 POST /predict
  {"model_version":"2","predictions":[{"customer_id":"C042-000123","churn_probability":0.9495,"churn":true}]}
  {"model_version":"2","predictions":[{"customer_id":null,"churn_probability":0.9664,"churn":true}]}
  $ diff pred-serve.txt pred-docker.txt
  IDENTICAL to make serve
  ```

- [x] **The container runs as `app`, is reported healthy, and contains no training tools**
  ```
  $ docker ps --format '{{.Image}} {{.Status}}'
  churn-api:local Up 6 seconds (healthy)
  $ docker exec churn whoami
  app
  $ docker exec churn ls -A /app
  .venv
  model
  $ docker exec churn python -c "import mlflow"
  ModuleNotFoundError: No module named 'mlflow'
  ```

- [x] **A code change rebuilds in seconds thanks to the cache**
  ```
  $ (edit the FastAPI title in src/churn/api.py) ; make docker-build
  rebuild after code change: exit=0 30.0s, 8 steps CACHED
  #12 [builder 5/8] RUN uv sync ... --no-install-project   CACHED
  #15 [builder 7/8] COPY src ./src
  #16 [builder 8/8] RUN --mount=type=cache,... uv sync --frozen --no-dev --no-editable   (~2.6 s)
  ```
  (Step 5 with the first Dockerfile: 28.9 s, of which 18.6 s is the image export, against 66.6 s after a dependency change and 71.3 s with `COPY . .`.)
  The edit was reverted (`git checkout -- src/churn/api.py`) and the image rebuilt.

Advanced steps 7, 8, 9 done: cache mount (`Prepared 4 packages in 299ms`), pip-audit (`No known vulnerabilities found`, 33 pins), Trivy (9 HIGH in the Debian base, all `fixed` upstream, risk accepted and recorded in ANSWERS.md), SBOM SPDX-2.3 with Syft (128 packages).
