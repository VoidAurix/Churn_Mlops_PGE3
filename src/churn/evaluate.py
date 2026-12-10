"""Stage 3 of the pipeline: evaluate the model on the test set.

Writes reports/metrics.json (read by ``dvc metrics``), logs the test metrics to the
training run in MLflow, and fails when ROC AUC is below the quality gate.

python -m churn.evaluate
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from churn.config import load_params
from churn.features import split_xy

REPORTS_DIR = Path("reports")


def compute_metrics(model: Any, df: pd.DataFrame, threshold: float = 0.5) -> dict[str, float]:
    """Test metrics of a fitted pipeline (reused by the registry and monitoring)."""
    X, y = split_xy(df)
    proba = model.predict_proba(X)[:, 1]
    pred = (proba >= threshold).astype(int)
    return {
        "roc_auc": round(float(roc_auc_score(y, proba)), 4),
        "f1": round(float(f1_score(y, pred)), 4),
        "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y, pred)), 4),
        "accuracy": round(float(accuracy_score(y, pred)), 4),
    }


def log_to_mlflow(run_id: str, metrics: dict[str, float]) -> None:
    import mlflow

    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db"))
    with mlflow.start_run(run_id=run_id):  # re-open the training run
        mlflow.log_metrics({f"test_{name}": value for name, value in metrics.items()})


def main() -> None:
    params = load_params()
    test = pd.read_csv(Path(params["data"]["processed_dir"]) / "test.csv")
    model = joblib.load("models/model.joblib")
    metrics = compute_metrics(model, test, params["evaluate"]["threshold"])

    REPORTS_DIR.mkdir(exist_ok=True)
    # newline="\n": same bytes on Windows and Linux, so Git and DVC agree on the hash
    (REPORTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", newline="\n")
    metadata = json.loads(Path("models/metadata.json").read_text())
    log_to_mlflow(metadata["run_id"], metrics)
    print("evaluate:", ", ".join(f"{k}={v}" for k, v in metrics.items()))

    gate = params["evaluate"]["min_roc_auc"]  # 0.75 in params.yaml
    if metrics["roc_auc"] < gate:
        print(f"QUALITY GATE FAILED: roc_auc {metrics['roc_auc']} < {gate}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
