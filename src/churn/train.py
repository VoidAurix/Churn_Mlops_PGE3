"""Train the churn pipeline on the training set and save it.

Evaluation on the test set lives in ``churn.evaluate`` (a separate DVC stage).
Experiment tracking is added in Lab 2.2.

python -m churn.train
"""

from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline

from churn.config import load_params
from churn.features import build_pipeline, split_xy

MODEL_DIR = Path("models")


def train_model(train: pd.DataFrame, params: dict) -> tuple[Pipeline, float]:
    """Cross-validate on the training set only, then fit on all of it."""
    X, y = split_xy(train)
    pipeline = build_pipeline(params["train"], params["seed"])
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=params["seed"])
    cv_auc = cross_val_score(pipeline, X, y, cv=cv, scoring="roc_auc").mean()
    pipeline.fit(X, y)
    return pipeline, float(cv_auc)


def main() -> None:
    params = load_params()
    train = pd.read_csv(Path(params["data"]["processed_dir"]) / "train.csv")
    pipeline, cv_auc = train_model(train, params)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, MODEL_DIR / "model.joblib")
    print(f"train: {params['train']['model']} cv_roc_auc={cv_auc:.4f}")


if __name__ == "__main__":
    main()
