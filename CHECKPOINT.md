# Lab 4.3 checkpoint

- [x] **`uv run pytest` passes, monitoring tests included.**
  ```
  59 passed, 1 warning in 9.37s
  ```

- [x] **`data-v2` is tagged, pushed with Git, and its data pushed with DVC.**
  ```
  git commit -am "CRM export after the price increase (data v2)"  -> 7310346
  git tag data-v2                                                  (git tag --points-at 7310346 -> data-v2)
  uv run dvc push                                                  -> 4 files pushed
  uv run dvc status                                                -> Data and pipelines are up to date.
  ```
  The Git push of the tag runs at the end of Day 4 (`git push origin --tags`, see the final status).

- [x] **Version 3 is `@champion`, promoted on recent labelled data, and served by the API (`/model` says version 3).**
  ```
  on data\production\labeled_8.csv: champion v2 roc_auc=0.796, challenger v3 roc_auc=0.8942
  bootstrap: difference +0.0983, 95 % interval [+0.0624, +0.1367], P(challenger better) = 1.0
  PROMOTED: version 3 is now @champion
  exported churn-classifier v3 (@champion) to models\champion
  curl.exe -s localhost:8000/model  ->  {"version":3,"model_name":"churn-classifier","alias":"champion",...
  ```
  Rollback rehearsed: v3 → v2 in 27.9 s, then forward to v3 in 25.6 s (`{"version":3,...` at the end).

- [x] **The drift report on the week after the price increase is clean with version 3.**
  ```
  dataset drift: False (0% of features)
  roc_auc on current data: 0.8942 (offline: 0.8714) degraded: False
  RECOMMENDATION: no action needed
  ```

- [x] **`MODEL_CARD.md` describes version 3.**
  `# Model card: churn-classifier v3`: trained on `data-v2`, run `0609dd4d3656482293114f168417454f`, ROC AUC 0.871 (test of data-v2), 0.894 on week 8 (v2: 0.796), rollback command.

- [x] **Advanced: Step 3 (bootstrap) and Step 5 (training windows).** Outputs identical to the page; see ANSWERS.md.
