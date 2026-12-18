# Lab 1.2 - Checkpoint
- [x] `churn.prepare` fails on corrupted data and passes on valid data. Proof: `SchemaErrors` report on the broken CSV, `prepare: 5025 raw rows, train 4000, test 1000` after `make data`.
- [x] `quarantine` returns 997 valid and 3 quarantined rows, each with a reason.
- [x] I can explain fail fast vs quarantine vs stopping the batch (see ANSWERS.md).
- [x] `git status` clean. Proof: commit `1ea6de7`.
