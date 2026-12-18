# Lab 3.3 – CI/CD for machine learning

Repository: **https://github.com/VoidAurix/Churn_Mlops_PGE3** (private, free plan, during the labs; public since 2026-12-18). Image: `ghcr.io/voidaurix/churn_mlops_pge3`.

## Setup / Before you start
Copied `lab3/lab-3.2` to `lab3/lab-3.3` (with `.git`, `mlflow.db`, `models/champion/`; without `.venv`), then `uv sync --extra train`.
```
gh auth status → ✓ Logged in to github.com account VoidAurix (keyring); scopes: 'gist', 'read:org', 'repo'
uv run ruff check .          → All checks passed!
uv run ruff format --check . → 23 files already formatted
uv run pytest                → 51 passed
```
The token lacked `workflow` (needed to push `.github/workflows/*`) and `read:packages` (Step 6). The first push of `ci.yml` was refused: `! [remote rejected] main -> main (refusing to allow an OAuth App to create or update workflow .github/workflows/ci.yml without workflow scope)`. Fixed with `gh auth refresh -h github.com -s workflow,read:packages` → scopes `'gist', 'read:org', 'read:packages', 'repo', 'workflow'`.

Shell: Windows PowerShell 5.1 (no PowerShell 7). PS 5.1 breaks `gh ... -q '<jq with quotes>'` arguments, so I ran the `gh` JSON queries from Git Bash.

## Step 1 – put the repository on GitHub
```
git status                                                     → clean
git ls-files | Select-String -Pattern "\.(csv|joblib|db)$"    → (nothing)
```
I also scanned the tracked files for secrets (`.env`, keys, `ghp_`/`AKIA` tokens, `password=`…): none.
**Difference:** the local branch was `master` (inherited from Lab 1). The workflow triggers on `main`, so I renamed it before creating the repo (`git branch -m master main`, in lab-3.3 only).
```
gh repo create Churn_Mlops_PGE3 --private --source . --remote origin --push
https://github.com/VoidAurix/Churn_Mlops_PGE3
 * [new branch]      HEAD -> main
branch 'main' set up to track 'origin/main'.
```
Repository name chosen by me (the page uses `churn-mlops`). On GitHub: 55 files, no `.csv/.joblib/.db`, only `data/raw/customers.csv.dvc` and `dvc.lock`, as expected.

## Step 2 – the workflow
`.github/workflows/ci.yml` copied from the page.
`uvx check-jsonschema --builtin-schema vendor.github-workflows .github/workflows/ci.yml` → `ok -- validation done`.

**Q1: A pull request has a failing test. Which jobs run, which are skipped?** `quality` runs and fails. `train` is skipped (`needs: quality`). `image` is skipped too: it needs `train`, and its `if:` only allows a push on main. (I observed the same pattern with a failing gate in Step 5: quality ✓, train ✗, image *skipping*.)

**Q2: Why does `train` install the project again?** Every job gets a new, empty runner VM, so nothing installed by `quality` exists there. `enable-cache: true` (uv cache) makes the second install fast (train took 36–42 s in total).

**Q3: How does the model of `train` reach `image`?** As an artifact. `train` uploads `models/model.joblib`, `models/metadata.json` and `reports/metrics.json` (`actions/upload-artifact`, artifact `model`, 2 878 bytes in my run). `image` downloads it, then builds with `MODEL_DIR=models`.

**Q4: Three pushes within a minute on the branch of an open PR: how many runs complete?** Usually one. `concurrency: ci-<ref>` with `cancel-in-progress: true` cancels the older runs of the same ref, so only the last commit is fully tested. Without a PR, a push to a branch other than main starts no run at all (`push: branches: [main]`).

**Rehearsal in a clean container** (page's PowerShell block: `git clone . $HOME/ci-check` + `python:3.12-slim`): exit 0.
```
All checks passed!
51 passed, 1 warning in 17.66s
Running stage 'prepare' / 'train' / 'evaluate'
| Path                 | accuracy   | f1     | precision   | recall   | roc_auc   |
| reports/metrics.json | 0.808      | 0.5983 | 0.6976      | 0.5238   | 0.8571    |
```
Exactly the lab metrics (ROC AUC 0.8571, logistic regression): reproducible from committed files only. It was slow (~40 min) because the bind mount from the Windows disk into the Linux VM makes `uv sync` (thousands of small files) very slow. On GitHub, the same steps take under a minute.

## Step 3 – push and watch
```
git commit -m "Add the CI/CD workflow"   → 751a6bb
git push                                 → 7d98e1b..751a6bb  main -> main
gh run watch 49347827174 --exit-status   → exit 0
quality success (22 s) · train success (36 s) · image success (1 min 41 s)
```
- Train log: `evaluate: roc_auc=0.8571, f1=0.5983, precision=0.6976, recall=0.5238, accuracy=0.808`. Same metrics as local, and the summary shows the `dvc metrics show --md` table.
- Artifacts: `model` (2 878 bytes) and a buildx record.
- Package: `churn_mlops_pge3` (private), tags `latest` and `751a6bb65eda408a03d53832dc1b004596480084` (the commit SHA).
- Annotations, not errors: "Node.js 20 is deprecated … forced to run on Node.js 24" for setup-uv@v6, upload/download-artifact@v4, docker/*@v3/v6. Harmless today; newer majors of these actions will remove the warning.

## Step 4 – a pull request with metrics
```
git switch -c lower-threshold
(Get-Content params.yaml) -replace 'threshold: 0.5 ', 'threshold: 0.4 ' | Set-Content params.yaml
uv run dvc repro   → evaluate: roc_auc=0.8571, f1=0.6411, precision=0.6113, recall=0.674, accuracy=0.794
uv run dvc metrics diff
Path                  Metric     HEAD    workspace    Change
reports\metrics.json  accuracy   0.808   0.794        -0.014
reports\metrics.json  f1         0.5983  0.6411       0.0428
reports\metrics.json  precision  0.6976  0.6113       -0.0863
reports\metrics.json  recall     0.5238  0.674        0.1502
```
Identical to the page. (PS 5.1 `Set-Content` wrote CRLF line endings: the `.gitattributes` `eol=lf` rule normalises them on commit, and I also rewrote the file as LF.)
`git commit -am "Lower the decision threshold to 0.4 to increase recall"` → `90e1f32`; `git push -u origin lower-threshold`; `gh pr create --fill` → **PR #1** https://github.com/VoidAurix/Churn_Mlops_PGE3/pull/1
```
gh pr checks 1
image    skipping
quality  pass   26s
train    pass   42s
```
The train job's steps include "Publish the metrics in the job summary ✓" and "Compare with main (pull requests only) ✓" (`git fetch --depth=1 origin main` → `* [new branch] main -> origin/main`, no error). The summary text has no API, so I re-ran the same commands locally on the same commits:
```
## Change vs main
| Path                 | Metric    | origin/main   | workspace   | Change   |
| reports\metrics.json | accuracy  | 0.808         | 0.794       | -0.014   |
| reports\metrics.json | f1        | 0.5983        | 0.6411      | 0.0428   |
| reports\metrics.json | precision | 0.6976        | 0.6113      | -0.0863  |
| reports\metrics.json | recall    | 0.5238        | 0.674       | 0.1502   |
```
Same four rows as the page: recall up, precision down, ROC AUC absent (it does not depend on the threshold).

## Step 5 – make the pipeline mandatory
**Not possible at first (free account, private repo; Pro and a public repo were both declined by choice). Enforced since 2026-12-18, when the repo was made public: see the update at the end of this step.**
I tried the rule the page asks for (default branch, require a pull request, required checks `quality` + `train`, block force pushes, enforcement `active`) in both forms:
```
gh api -X POST repos/VoidAurix/Churn_Mlops_PGE3/rulesets --input ruleset.json
{"message":"Upgrade to GitHub Pro or make this repository public to enable this feature.", ..., "status":"403"}  (HTTP 403)
gh api -X PUT repos/VoidAurix/Churn_Mlops_PGE3/branches/main/protection ...   (classic protection)
{"message":"Upgrade to GitHub Pro or make this repository public to enable this feature.", ..., "status":"403"}  (HTTP 403)
gh api repos/VoidAurix/Churn_Mlops_PGE3/rulesets   (verification: even listing is refused)
{"message":"Upgrade to GitHub Pro or make this repository public to enable this feature.", ..., "status":"403"}  (HTTP 403)
```
(Tried twice, the second time on 2026-12-14 at your request; same 403.) The page describes this case: the web UI lets you save a rule with "Your rules won't be enforced", while the API refuses outright. To enforce it: activate GitHub Pro (Student Developer Pack) or make the repo public, then re-run the same call with this payload (`gh api -X POST repos/VoidAurix/Churn_Mlops_PGE3/rulesets --input ruleset.json`):
```json
{"name":"protect-main","target":"branch","enforcement":"active",
 "conditions":{"ref_name":{"include":["~DEFAULT_BRANCH"],"exclude":[]}},
 "rules":[
  {"type":"pull_request","parameters":{"required_approving_review_count":0,"dismiss_stale_reviews_on_push":false,"require_code_owner_review":false,"require_last_push_approval":false,"required_review_thread_resolution":false}},
  {"type":"required_status_checks","parameters":{"strict_required_status_checks_policy":false,"required_status_checks":[{"context":"quality"},{"context":"train"}]}},
  {"type":"non_fast_forward"}]}
```
Verification would then be `gh api repos/VoidAurix/Churn_Mlops_PGE3/rulesets` and `gh api repos/VoidAurix/Churn_Mlops_PGE3/rules/branches/main`.

**Update 2026-12-18: branch protection is now enforced.** For the final submission the repository was made public (`gh repo edit VoidAurix/Churn_Mlops_PGE3 --visibility public --accept-visibility-change-consequences`), and the same call with the payload above succeeded:
```
gh api -X POST repos/VoidAurix/Churn_Mlops_PGE3/rulesets --input ruleset.json
{"enforcement":"active","id":29911505,"name":"protect-main"}
gh api repos/VoidAurix/Churn_Mlops_PGE3/rulesets
{"enforcement":"active","id":29911505,"name":"protect-main","target":"branch"}
gh api repos/VoidAurix/Churn_Mlops_PGE3/rules/branches/main
pull_request (ruleset 29911505) · required_status_checks: quality, train · non_fast_forward
```
From now on, `main` only changes through a pull request whose `quality` and `train` checks pass, and force pushes are refused. This update itself was merged through a pull request.

**Exercise – `min_roc_auc: 0.95` (done anyway, "check the red train check yourself"):**
```
git switch -c strict-gate ; min_roc_auc: 0.75 → 0.95
git commit -am "Raise the quality gate to a ROC AUC of 0.95" ; git push -u origin strict-gate ; gh pr create --fill → PR #2
gh pr checks 2
train    fail   31s
image    skipping
quality  pass   27s
train log:
QUALITY GATE FAILED: roc_auc 0.8571 < 0.95
ERROR: failed to reproduce 'evaluate': failed to run: python -m churn.evaluate, exited with 1
gh pr view 2 --json mergeable,mergeStateStatus → MERGEABLE UNSTABLE
```
- *What happens?* The gate fails exactly as on the page, and the image job never runs, so no image is built from a model that failed the gate.
- *Can you merge?* **Yes, on this repo.** GitHub only marks the PR `UNSTABLE` (red check) without blocking it, because the rule cannot exist here. With the rule (Pro or a public repo), `train` would be a required check and the Merge button would be blocked. I did **not** merge it.
Clean-up: `gh pr close 2 --delete-branch` → `✓ Closed pull request #2`, `✓ Deleted branch strict-gate`; `git switch main`.

**Question for the team – merge the 0.4 threshold?** (my numbers are identical to the page's; 1 000 test customers, 273 churners)
- Threshold 0.5: recall 0.5238 → 0.5238 × 273 = **143 churners**, precision 0.6976 → 143 / 0.6976 = **205 flagged**. Threshold 0.4: 0.674 × 273 = **184 churners**, 184 / 0.6113 = **301 flagged**.
- Profit = churners × 0.3 × 300 € − calls × 5 €: 0.5 → 143×90 − 205×5 = **11 845 €**; 0.4 → 184×90 − 301×5 = **15 055 €**. But capacity is 300 calls/week for 5 000 customers, i.e. **60 per 1 000**: both thresholds flag 3–5× more customers than the team can call.
- *Does the threshold matter?* Not under this capacity. The team calls the 60 highest probabilities whatever the threshold. What changes the list is the ranking quality (ROC AUC, unchanged at 0.8571) or more capacity. Merging is harmless but brings no value. I merged it because the page asks for it and the following steps use it, and noted that it would only matter if capacity grows.
```
gh pr merge 1 --squash --delete-branch ; git switch main ; git pull
03a57f0 Lower the decision threshold to 0.4 to increase recall (#1)
CI on main: quality success · train success · image success; package tags ["03a57f0…", "latest"]
```

## Step 6 – pull and run the published image
```
gh auth token | docker login ghcr.io -u "$(gh api user -q .login)" --password-stdin   → Login Succeeded
IMAGE=ghcr.io/voidaurix/churn_mlops_pge3:latest      (login lower-cased; the repo name too)
docker pull "$IMAGE" ; docker run --rm -d -p 8000:8000 --name churn-ci "$IMAGE"
docker ps → ghcr.io/voidaurix/churn_mlops_pge3:latest Up 6 seconds (healthy)
curl -s localhost:8000/model
{"version":"847c484bb1a1464f924a22b1c2739388","model_name":"churn-classifier","algorithm":"logistic_regression","run_id":"847c484bb1a1464f924a22b1c2739388","model_uri":"models:/m-a2cb8c50802a48f1b12fc5a61c49668f","cv_roc_auc":0.8243,"train_rows":4000,"git_commit":"03a57f0","trained_at":"2026-12-14T17:36:41+00:00",...}
git log -1 --format=%h origin/main → 03a57f0
POST /predict (docs example) → {"model_version":"847c484b…","predictions":[{"customer_id":"C042-000123","churn_probability":0.9495,"churn":true}]}
```
`git_commit` = `origin/main`: the image traces back to its exact code. Same probability as before (0.9495): the threshold only changes the yes/no label, not the probability.

**Exercise – CI model vs `@champion`:** the `/model` output above shows the difference. The CI image's `version` is an MLflow **run id**, with no `alias`. The local champion image shows `"version":2,"alias":"champion"`. CI trains from committed code, params and data, so its model is reproducible and passed the gate. But it never went through the registry: no comparison with the current champion, no approval, no version number. With a shared MLflow server:
1. CI registers its model as `@challenger` (`python -m churn.registry register`, `MLFLOW_TRACKING_URI` as a repo variable and the token as a secret);
2. promotion runs (`registry promote`, automatic if better, or after a human approval through a GitHub environment with required reviewers);
3. a release workflow, triggered by the promotion, runs `registry export --alias champion` and builds with `MODEL_DIR=models/champion`, tagged with the model version.
The registry stays the single source of truth, and every image contains a promoted model.

## Step 7 (advanced) – release workflow driven by the registry
Added `.github/workflows/release.yml` (the page's sketch), validated: `check-jsonschema ... release.yml ci.yml → ok -- validation done`. Two corrections to the sketch:
- **Lowercase image name.** The sketch tags `ghcr.io/${{ github.repository }}:…` = `ghcr.io/VoidAurix/Churn_Mlops_PGE3`, which ghcr.io rejects (`repository name must be lowercase`). I reused ci.yml's `IMAGE=ghcr.io/${GITHUB_REPOSITORY,,}` step.
- **`inputs.alias` through `env: ALIAS`**, not pasted into `run:`. This prevents script injection from the input field.

It is **not triggered on GitHub**: it needs a shared MLflow server (`vars.MLFLOW_TRACKING_URI`, `secrets.MLFLOW_TRACKING_TOKEN`) that this course does not have (the registry is the local `mlflow.db`). Triggering it would fail at the export step. I ran its logic locally against the real registry instead:
```
uv run python -m churn.registry export --alias champion --out models/release
exported churn-classifier v2 (@champion) to models\release
v = (metadata.json).version  → 2
docker build --build-arg MODEL_DIR=models/release -t churn_mlops_pge3:model-v2 .
churn_mlops_pge3:model-v2   b4a407c0f1e3   684MB   156MB
docker run … ; curl /model → {"version":2,"model_name":"churn-classifier","alias":"champion","run_id":"744563…"}
```
`models/release/` was added to `.gitignore` (an exported model must never be committed, like `models/champion/`).

## Delivery of these files
Committed on the branch `lab-3.3-answers` (`.gitignore`, `release.yml`, `ANSWERS.md`, `CHECKPOINT.md`), opened as a PR, CI green, squash-merged, then tag `lab-3.3` on main and `dvc push`.
