# Lab 3.2 – A small, cached, audited image

## Setup
Copied `lab3/lab-3.1` to `lab3/lab-3.2` (with `.git`, `mlflow.db`, `models/champion/`; without `.venv`), then `uv sync --extra train`.
DVC remote unchanged and still valid (`../../../dvc-storage` → `MLopS\dvc-storage`), `.gitattributes` LF fix kept.

Environment notes (differences from the page):
- **Shell**: PowerShell 7 (`pwsh`) is not installed on this machine, so the PowerShell commands ran in Windows PowerShell 5.1. Two side effects:
  - PS 5.1 strips the inner `"` of a single-quoted JSON argument passed to a native exe. The page's inline `curl.exe ... -d '{ "customers": ... }'` therefore returns `{"detail":[{"type":"json_invalid",...,"msg":"JSON decode error",...}]}`. I sent the same body from a file instead (`curl.exe ... --data-binary "@req.json"`). PS 7.3+ passes it unchanged.
  - Docker writes progress to stderr, which PS 5.1 shows as red `NativeCommandError` records; I redirected build logs to files.
- **make** (ezwinports) uses `cmd.exe` when started from PowerShell, so `make serve` (POSIX `VAR=value cmd`) runs from Git Bash, as in Lab 3.1. `docker-build` and `docker-run` work in both shells.
- Docker Desktop 29.10.1 uses the **containerd image store**: `docker images` shows `DISK USAGE` and `CONTENT SIZE` columns, and `docker image inspect --format '{{.Size}}'` returns the unpacked size, not the compressed size (see Step 3).

Smoke checks: `docker run --rm hello-world` → `Hello from Docker!`; `ls models/champion/model.joblib` → 4865 bytes.

## Step 1 – `.dockerignore`
Created as on the page. Build log: `#8 transferring context: 584.40kB 0.1s done`, i.e. a few hundred kB, as the page expects (the `.venv`, `data`, `mlflow.db` and `.git` are not sent).

## Step 2 – the Dockerfile (two stages, non-root, HEALTHCHECK)
Created as on the page (`uv` pinned at `ghcr.io/astral-sh/uv:0.10.11`). `README.md` exists (declared as `readme` in `pyproject.toml`).

**Q1: Why is `COPY pyproject.toml uv.lock ./` separated from `COPY src ./src`?** For layer caching. The expensive `uv sync --no-install-project` depends only on those two files. While they are unchanged, its layer is reused, and a code change re-runs only `COPY src` and the fast last `uv sync` (measured in Step 5: 2.6 s instead of about 26 s for the dependencies).

**Q2: What do `--no-dev` and `--no-editable` do?** `--no-dev` skips the `dev` dependency group (pytest, ruff, pre-commit, httpx). Extras such as `train` (dvc, mlflow, optuna) are not requested either. `--no-editable` installs `churn` as a normal package inside `.venv/lib/.../site-packages`, not as a link to `src/`, so the runtime stage needs only the venv.

**Q3: Which project files end up in the final image?** Only the virtual environment (third-party libraries + the `churn` package) and `models/champion/model.joblib` + `metadata.json`. No `src/`, tests, data, `.git` or lock file. Verified in Step 4: `ls -A /app` → `.venv`, `model`.

## Step 3 – build and run
```
docker build --build-arg MODEL_DIR=models/champion -t churn-api:v2 .     → exit 0, 92 s (first build, base images pulled)
docker images churn-api
IMAGE          ID             DISK USAGE   CONTENT SIZE
churn-api:v2   1dbc7df75fa8        684MB          156MB
docker run --rm -d -p 8000:8000 --name churn churn-api:v2
docker ps  → churn-api:v2  "uvicorn churn.api:a…"  Up 14 seconds (healthy)  0.0.0.0:8000->8000/tcp  churn
curl.exe -s localhost:8000/model (first 200 chars)
{"version":2,"model_name":"churn-classifier","alias":"champion","run_id":"744563d55d1843988221f8fe69a8bb25","tags":{"test_roc_auc":"0.8571","test_f1":"0.5983","test_precision":"0.6976","test_recall":"
```
Image size (page → mine):

| Measure | Page | Mine |
|---|---|---|
| `docker images` (disk) | ~690 MB | **684 MB** |
| `docker image inspect --format '{{.Size}}'` | ~160 MB (compressed) | **683 799 823 (684 MB)**; the compressed size **156 MB** is the `CONTENT SIZE` column of `docker images` |
| `du -sh /app/.venv` | ~380 MB | **376M** |

The `.Size` difference comes from Docker 29's containerd image store, where `.Size` is the unpacked size; the compressed (push) size is now shown as `CONTENT SIZE`. Both numbers match the page; only the field that holds each one changed.

Prediction (example customer from Lab 3.1):
```
{"model_version":"2","predictions":[{"customer_id":"C042-000123","churn_probability":0.9495,"churn":true}]}
```
Same as Lab 3.1 and the page, to the last digit: 0.9495, `model_version "2"`.
Bind-mount warning: the project is on drive E:, not in my home folder, but the bind mount works (Step 5 exercise): Docker Desktop with the WSL2 backend shares every drive.

## Step 4 – inspect the container
| Command | Mine | Proves |
|---|---|---|
| `docker exec churn whoami` | `app` | not root (USER 1000) |
| `docker exec churn ls -A /app` | `.venv`, `model` | no source, tests, data, .git |
| `docker exec churn python -c "import mlflow"` | `ModuleNotFoundError: No module named 'mlflow'` (exit 1) | training tools stayed out |
| `docker logs churn` | uvicorn start lines, `{"request_id": "bfa84f9b…", "method": "POST", "path": "/predict", "status": 200, "duration_ms": 24.1}`, `INFO: … "GET /health HTTP/1.1" 200 OK` (healthcheck) | logs go to stdout |
| `docker history churn-api:v2` | biggest layer `COPY /app/.venv /app/.venv # buildkit  394MB`; model COPY 24.6kB; ENV/USER/EXPOSE/HEALTHCHECK/CMD 0B; base image (`savedAptMark…` 41.4MB) at the bottom | size comes from the venv |

(The 422 in the logs is the page's inline curl that PS 5.1 broke, see Setup.)

## Step 5 – the cache at work
Title changed to `"Churn prediction API (TelcoNova)"`, then rebuilt: **28.9 s** total.
```
#10 [builder 2/8] COPY --from=ghcr.io/astral-sh/uv:0.10.11 /uv /bin/uv   CACHED
#11 [builder 4/8] COPY pyproject.toml uv.lock ./                          CACHED
#12 [builder 5/8] RUN uv sync --frozen --no-dev --no-install-project      CACHED
#15 [builder 7/8] COPY src ./src                                          DONE 0.0s
#16 [builder 8/8] RUN uv sync --frozen --no-dev --no-editable             DONE 2.6s
#19 [runtime 4/5] COPY --from=builder /app/.venv /app/.venv               DONE 4.0s
#21 exporting / naming to churn-api:v2                                    DONE 18.6s
```
This matches the page: only the code, the package install (about 3 s) and the venv copy re-run, and most of the time is the export of the 394 MB venv layer (page: about 20 s).

`uv add rich` then rebuild: **66.6 s**, and the dependency layer is **not** cached: `#13 [builder 5/8] RUN uv sync ... --no-install-project` → `Prepared 35 packages in 26.04s`, `Installed 35 packages in 2.40s`. This is about as long as the first build (92 s, which also included pulling the base images).
Restored: `uv remove rich`, `uv sync --extra train` (mlflow + dvc import again), title put back. `git status`: only the new `.dockerignore`/`Dockerfile`. I rebuilt `churn-api:v2` without rich (684 MB, `rich installed: False`).

**Exercise – `COPY . .` (tested with a scratch Dockerfile, `-f`, never committed):**
- *Does the image still work?* Yes, it built (exit 0) with the same packages.
- *Build time after a one-line change of `api.py`?* **71.3 s** instead of 28.9 s. `COPY . .` changes whenever any file changes, so the `uv sync` after it re-runs: `Prepared 32 packages in 26.65s`, `Installed 32 packages`. All dependencies were downloaded again for a one-line edit.
- *What else could end up in the image?* Built with `--target builder`, `ls -A /app` showed: `.dvc .dvcignore .hypothesis .pytest_cache .ruff_cache ANSWERS.md CHECKPOINT.md Dockerfile MODEL_CARD.md Makefile models notebooks params.yaml dvc.yaml dvc.lock build …`. A `.env` with secrets, notebooks with customer data, or any model would land in a builder layer (and in the build cache). Only `.dockerignore` stands between them and the image, and it does not list `.env` or `notebooks`. Copying file by file is faster and safer.

**Exercise – prediction log with a bind mount:**
```
New-Item -ItemType Directory -Force logs
docker run --rm -d -p 8000:8000 --name churn -e PREDICTION_LOG=/app/logs/predictions.jsonl -v "${PWD}/logs:/app/logs" churn-api:v2
2 × POST /predict → {"model_version":"2","predictions":[{"customer_id":null,"churn_probability":0.9664,"churn":true}]}
logs/predictions.jsonl: 1 line before → 3 lines after
{"timestamp": "2026-12-14T16:14:20+00:00", "model_version": "2", "customer_id": null, "tenure_months": 2, "monthly_charges": 99.0, "total_charges": null, "contract": "month-to-month", ..., "churn_probability": 0.9664}
```
Written inside the container, read on the host. No permission problem on Windows (Docker Desktop), as the page says.

## Step 6 – tags, Makefile, commit
```
docker tag churn-api:v2 "churn-api:model-v2-$(git rev-parse --short HEAD)"
churn-api:model-v2-32587b2   df9b5935e0a1   684MB   156MB
churn-api:v2                 df9b5935e0a1   684MB   156MB
docker image inspect --format '{{.Id}}' (both) → sha256:df9b5935e0a1a33c2d5ad42d87bb6dd643884392a164aa928655f4403b2b2e52 (twice)
```
Same IMAGE ID: a tag is just a name. Makefile: `docker-build` (tag `churn-api:local`) and `docker-run`, plus `.PHONY` and `make help` lines.
Commit (page's message): `0cfcf9d Package the API in a multi-stage, non-root container image` (pre-commit hooks passed).

## Step 7 (advanced) – cache mount
Both `uv sync` lines now use `RUN --mount=type=cache,target=/root/.cache/uv`. I built once to fill the cache (`Prepared 31 packages in 25.12s`), then ran `uv add rich` and the page's `--progress=plain` build:
```
#13 0.783 Prepared 4 packages in 299ms      ← only rich, markdown-it-py, mdurl, pygments downloaded
#13 3.056 Installed 35 packages in 2.27s    ← the venv is still filled with every package
```
Same as the page. Clean-up: `uv remove rich; uv sync --extra train`. Rebuilt without rich: still **684 MB**, venv layer 394 MB, so the cache is not in the image (`/root/.cache` is not even readable by `app`). This change is in the final Lab 3.2 commit.

## Step 8 (advanced) – dependency audit
```
uv export --frozen --no-dev --no-hashes --no-emit-project -o $env:TEMP/requirements.txt   → 33 pinned lines
uvx pip-audit -r $env:TEMP/requirements.txt
No known vulnerabilities found
```
Same as the page (33 pinned packages). The image installs 31 packages because numpy and scipy each have two lines (`python_full_version < '3.12'` / `>= '3.12'`).

## Step 9 (advanced) – Trivy scan and SBOM
```
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.58.1 image --severity HIGH,CRITICAL --ignore-unfixed churn-api:v2
churn-api:v2 (debian 13.8)
Total: 9 (HIGH: 9, CRITICAL: 0)
│ libc-bin                │ CVE-2026-136270 │ HIGH │ fixed │ 2.41-12+deb13u5 │ 2.41-12+deb13u6      │ glibc: Privilege escalation in AT_SECURE programs
│ libssl3t64              │ CVE-2026-107494 │      │       │ 3.5.9-1~deb13u1 │ 3.5.10-1~deb13u1     │ OpenSSL DoS via unbounded QUIC frame
│                         │ CVE-2026-124709 │      │       │                 │                      │ OpenSSL DoS via memory leak in QUIC
│ libzstd1                │ CVE-2026-124851 │      │       │ 1.5.7+dfsg-1    │ 1.5.7+dfsg-1+deb13u1 │ zstd information disclosure
│ openssl                 │ CVE-2026-107494, CVE-2026-124709 (same as above)
│ openssl-provider-legacy │ CVE-2026-107494, CVE-2026-124709 (same as above)
```
Full report: `reports/trivy-churn-api-v2.txt` (git-ignored like the other reports).
**Difference from the page:** 9 HIGH, not 1. The page's `libzstd1 / CVE-2026-124851` is there, plus glibc and three OpenSSL packages. All 9 are Debian base-image packages marked `fixed`. **The Python packages have no findings**, as on the page. The extra ones are advisories published after the page was written, against the same `python:3.12-slim` (built 2026-11-24, digest `5b5fe805…`).

Checking the page's two options:
- `docker pull python:3.12-slim` → same digest `5b5fe805…`: `--pull` does not help today, as the page says.
- A scratch variant with `RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*` in the runtime stage → Trivy **`Total: 0 (HIGH: 0, CRITICAL: 0)`**, image 725 MB (+41 MB), less reproducible.

**Decision (recorded):** keep the reproducible Dockerfile from the page and rebuild weekly with `--pull` until `python:3.12-slim` is rebuilt (the usual policy). Accepted risk, to review on 2026-12-21: glibc CVE-2026-136270 needs a setuid program, and the container runs as uid 1000 with no setuid binaries in use. The OpenSSL issues concern QUIC, which the API (plain HTTP behind uvicorn) does not use. The zstd issue is local information disclosure. If the base image is still not rebuilt by then, switch to the `apt-get upgrade` variant.

SBOM: `docker sbom` **no longer exists** in Docker 29.10.1 (`unknown flag: --format`: the deprecated `docker sbom` plugin was removed). I used the page's alternative, Syft, in a container:
```
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock anchore/syft:latest churn-api:v2 -o spdx-json > reports/sbom.json
spdxVersion=SPDX-2.3  packages=128  (fastapi 0.166.0, pandas 3.1.1, scikit-learn 1.9.1, libzstd1 1.5.7+dfsg-1, …)
```

**Exercise – what makes the image heavy?**
```
docker run --rm churn-api:v2 sh -c 'du -sh /app/.venv/lib/python3.12/site-packages/* | sort -h | tail -5'
30M  scipy.libs
43M  numpy
49M  sklearn
81M  pandas
109M scipy
(+ numpy.libs 23M, pandera 6.1M)
```
Identical to the page's figures. SciPy cannot go (scikit-learn needs it), and pandera (6 MB) is not worth moving. pandas is the first one I would try to remove from the *serving* path: the API could build the input array with NumPy and the pipeline's own encoders. The cheaper levers are removing `tests/` folders and `__pycache__` from site-packages in the builder stage, or a distroless base image.

## Final state
`uv run pytest` → **51 passed**; `uv run ruff check .` → All checks passed; `dvc status` → up to date.
