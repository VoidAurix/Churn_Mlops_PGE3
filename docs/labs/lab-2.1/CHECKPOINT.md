# Lab 2.1 - Checkpoint
- [x] `uv run dvc repro` runs the three stages, then does nothing on a second call. Proof: second call prints `Data and pipelines are up to date.` (ANSWERS.md, Step 4).
- [x] `dvc.yaml`, `dvc.lock` and `reports/metrics.json` are committed. Proof: `git ls-files` lists all three; `metrics.json` = `roc_auc 0.8428, f1 0.5463, precision 0.6851, recall 0.4542, accuracy 0.794`.
- [x] Setting `min_roc_auc` above the score makes the pipeline fail. Proof: `QUALITY GATE FAILED: roc_auc 0.8428 < 0.9`, exit code 255; back to 0.75 -> exit code 0.
- [x] `uv run dvc exp show` lists at least three experiments. Proof: `rf-wide` 0.8415, `rf-deep` 0.8404, `lr` 0.8571 (+ baseline 0.8428).
