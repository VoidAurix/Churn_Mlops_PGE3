"""Evaluate the trained model on the test set.

Writes reports/metrics.json (read by ``dvc metrics``) and fails below the quality gate.

python -m churn.evaluate
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from churn.config import load_params
from churn.features import split_xy

REPORTS_DIR = Path("reports")


def compute_metrics(model, df: pd.DataFrame, threshold: float = 0.5) -> dict:
    X, y = split_xy(df)
    proba = model.predict_proba(X)[:, 1]
    pred = (proba >= threshold).astype(int)
    return {
        "roc_auc": round(roc_auc_score(y, proba), 4),
        "f1": round(f1_score(y, pred), 4),
        "precision": round(precision_score(y, pred, zero_division=0), 4),
        "recall": round(recall_score(y, pred), 4),
        "accuracy": round(accuracy_score(y, pred), 4),
    }


def main() -> None:
    params = load_params()
    test = pd.read_csv(Path(params["data"]["processed_dir"]) / "test.csv")
    model = joblib.load(Path("models") / "model.joblib")
    metrics = compute_metrics(model, test, params["evaluate"]["threshold"])

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    # newline="\n": same bytes on Windows and Linux, so Git and DVC agree on the hash
    (REPORTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", newline="\n")
    # ROC curve for "dvc plots": one row per threshold
    X, y = split_xy(test)
    fpr, tpr, _ = roc_curve(y, model.predict_proba(X)[:, 1])
    roc = pd.DataFrame({"fpr": fpr.round(4), "tpr": tpr.round(4)})
    roc.to_csv(REPORTS_DIR / "roc.csv", index=False, lineterminator="\n")
    print("evaluate: " + ", ".join(f"{k}={v}" for k, v in metrics.items()))

    gate = params["evaluate"]["min_roc_auc"]
    if metrics["roc_auc"] < gate:
        print(f"QUALITY GATE FAILED: roc_auc {metrics['roc_auc']} < {gate}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
