# Lab 3.3 – Checkpoint

Repository: https://github.com/VoidAurix/Churn_Mlops_PGE3 (private, free plan, during the labs; public since 2026-12-18)

- [x] **The `ci` workflow is green on main, with three jobs**
  ```
  $ gh run view 49347827174 --json conclusion,jobs   (push "Add the CI/CD workflow", 751a6bb)
  conclusion=success
  quality success · train success · image success
  $ gh run view 49349638119 ...                        (push of the merged PR #1, 03a57f0)
  conclusion=success sha=03a57f098f7484782d6777a1cf2844fab62217fe
  quality success · train success · image success
  ```

- [x] **A pull request shows the metrics and their change versus main**
  ```
  PR #1 https://github.com/VoidAurix/Churn_Mlops_PGE3/pull/1 (lower-threshold)
  $ gh pr checks 1
  image skipping · quality pass 26s · train pass 42s
  train steps: ✓ Publish the metrics in the job summary   ✓ Compare with main (pull requests only)
  ## Change vs main
  | reports\metrics.json | accuracy  | 0.808  | 0.794  | -0.014  |
  | reports\metrics.json | f1        | 0.5983 | 0.6411 | 0.0428  |
  | reports\metrics.json | precision | 0.6976 | 0.6113 | -0.0863 |
  | reports\metrics.json | recall    | 0.5238 | 0.674  | 0.1502  |
  ```

- [x] **main is protected: a failing quality gate blocks the merge** – **MET since 2026-12-18** (was not met while the repo was private; history kept below)
  ```
  $ gh api -X POST repos/VoidAurix/Churn_Mlops_PGE3/rulesets --input ruleset.json
    (default branch, pull request required, checks quality + train, non_fast_forward, enforcement active)
  {"message":"Upgrade to GitHub Pro or make this repository public to enable this feature.","status":"403"}
  $ gh api -X PUT repos/VoidAurix/Churn_Mlops_PGE3/branches/main/protection ...
  {"message":"Upgrade to GitHub Pro or make this repository public to enable this feature.","status":"403"}
  $ gh api repos/VoidAurix/Churn_Mlops_PGE3/rulesets          (verification)
  {"message":"Upgrade to GitHub Pro or make this repository public to enable this feature.","status":"403"}
  ```
  Private repository on a free account: decision to keep it private without Pro (see ANSWERS.md, Step 5).
  The gate itself works. PR #2 (`min_roc_auc: 0.95`):
  ```
  $ gh pr checks 2
  train fail 31s · image skipping · quality pass 27s
  QUALITY GATE FAILED: roc_auc 0.8571 < 0.95
  $ gh pr view 2 --json mergeable,mergeStateStatus
  MERGEABLE UNSTABLE        ← red, but not blocked: no rule can exist on this repo
  $ gh pr close 2 --delete-branch
  ✓ Closed pull request #2 · ✓ Deleted branch strict-gate
  ```
  To complete it: GitHub Pro (Student Pack) or a public repo, then the same `gh api -X POST .../rulesets` call.

  **Update 2026-12-18:** the repo was made public for the final submission, and the same call now succeeds:
  ```
  $ gh api -X POST repos/VoidAurix/Churn_Mlops_PGE3/rulesets --input ruleset.json
  {"enforcement":"active","id":29911505,"name":"protect-main"}
  $ gh api repos/VoidAurix/Churn_Mlops_PGE3/rules/branches/main          (verification)
  pull_request · required_status_checks: quality, train · non_fast_forward   (all from ruleset 29911505)
  ```
  A pull request with a red `quality` or `train` check can no longer be merged, and force pushes to `main` are refused.

- [x] **The image is in GitHub Packages and runs after `docker pull`**
  ```
  $ gh api user/packages/container/churn_mlops_pge3/versions -q '.[0].metadata.container.tags'
  ["03a57f098f7484782d6777a1cf2844fab62217fe","latest"]
  $ gh auth token | docker login ghcr.io -u VoidAurix --password-stdin
  Login Succeeded
  $ docker pull ghcr.io/voidaurix/churn_mlops_pge3:latest ; docker run --rm -d -p 8000:8000 --name churn-ci ...
  ghcr.io/voidaurix/churn_mlops_pge3:latest Up 6 seconds (healthy)
  $ curl -s localhost:8000/model
  {..."algorithm":"logistic_regression",...,"git_commit":"03a57f0","trained_at":"2026-12-14T17:36:41+00:00",...}
  $ git log -1 --format=%h origin/main
  03a57f0
  ```

Advanced step 7: `.github/workflows/release.yml` written and validated (lowercase image name and `env:` input fixes); its logic was run locally against `mlflow.db`: `exported churn-classifier v2 (@champion)` → image `churn_mlops_pge3:model-v2` serving `{"version":2,"alias":"champion"}`. It was not triggered on GitHub (no shared MLflow server).
