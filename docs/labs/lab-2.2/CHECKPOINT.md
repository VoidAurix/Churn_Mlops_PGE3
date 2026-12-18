# Lab 2.2 - Checkpoint
- [x] `uv run dvc repro` creates an MLflow run with parameters, CV and test metrics, the dataset and the model. Proof: experiment `churn` in `mlflow.db` (5 runs), each with params, `cv_roc_auc`, test metrics, dataset input and logged model.
- [x] `models/metadata.json` contains the run id and the model URI, and is committed. Proof: `run_id 8ec6784b...`, `model_uri models:/m-60a5720d...`; tracked by Git.
- [x] The MLflow UI shows at least five runs, and I can say which is best and why. Proof: 5 runs; best = logistic regression (C=1.0): best CV ROC AUC 0.8243 and best test ROC AUC 0.8571. The deep forest has the lowest CV (0.795) because it overfits.
