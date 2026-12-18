# Lab 2.4 - Checkpoint
- [x] `churn-classifier` has at least two versions, and `@champion` is version 2. Proof: registry in `mlflow.db`: versions 1 (random forest) and 2 (logistic regression); aliases `champion -> 2`, `challenger -> 2`; v1 tagged `replaced_by: 2`.
- [x] `make promote` compares champion and challenger on the same data and explains its decision. Proof: paired bootstrap on the same test customers, ROC AUC 0.8571 vs 0.8428 (see ANSWERS.md).
- [x] I rolled back and forward with one command. Proof: `alias champion 1`, then `alias champion 2`.
- [x] `models/champion/model.joblib` and `metadata.json` exist, exported but not committed.
- [x] `MODEL_CARD.md` is committed.
