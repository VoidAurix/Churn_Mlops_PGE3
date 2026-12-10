"""Stage 2 of the pipeline: train the model and track the run with MLflow.

python -m churn.train
"""

from __future__ import annotations

import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline

from churn.config import load_params
from churn.features import FEATURES, build_pipeline, split_xy

MODEL_DIR = Path("models")
# skops refuses to load types it does not know: our own transformer and the tree
# structure of the random forest must be declared as trusted.
TRUSTED_TYPES = ["churn.features.RatioFeatures", "sklearn.tree._tree.Tree"]


def train_model(train: pd.DataFrame, params: dict[str, Any]) -> tuple[Pipeline, float]:
    """Cross-validate on the training set only, then fit on all of it."""
    X, y = split_xy(train)
    pipeline = build_pipeline(params["train"], params["seed"])
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=params["seed"])
    cv_auc = cross_val_score(pipeline, X, y, cv=cv, scoring="roc_auc").mean()
    pipeline.fit(X, y)
    return pipeline, float(cv_auc)


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main() -> None:
    import mlflow
    from mlflow.models import infer_signature

    params = load_params()
    train_path = Path(params["data"]["processed_dir"]) / "train.csv"
    train = pd.read_csv(train_path)

    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db"))
    mlflow.set_experiment(params["mlflow"]["experiment"])
    model_name = params["train"]["model"]

    with mlflow.start_run(run_name=model_name) as run:
        pipeline, cv_auc = train_model(train, params)
        mlflow.log_params(
            {"model": model_name, "seed": params["seed"], **params["train"].get(model_name, {})}
        )
        mlflow.log_metric("cv_roc_auc", cv_auc)
        mlflow.set_tags({"git_commit": git_commit(), "stage": "train"})

        dataset = mlflow.data.from_pandas(
            train, source=str(train_path), targets="churn", name="train"
        )
        mlflow.log_input(dataset, context="training")

        X = train[FEATURES]
        signature = infer_signature(X, pipeline.predict_proba(X)[:, 1])
        info = mlflow.sklearn.log_model(
            pipeline,
            name="model",
            signature=signature,
            input_example=X.head(3),
            skops_trusted_types=TRUSTED_TYPES,
        )

    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump(pipeline, MODEL_DIR / "model.joblib")
    metadata = {
        "model_name": params["mlflow"]["model_name"],
        "algorithm": model_name,
        "run_id": run.info.run_id,
        "model_uri": info.model_uri,
        "cv_roc_auc": round(cv_auc, 4),
        "train_rows": len(train),
        "git_commit": git_commit(),
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "features": FEATURES,
    }
    # newline="\n": same bytes on Windows and Linux (the file is tracked by Git)
    (MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", newline="\n")
    print(f"train: {model_name} cv_roc_auc={cv_auc:.4f} run_id={run.info.run_id}")


if __name__ == "__main__":
    main()
