"""Train the churn pipeline and evaluate it on the held-out test set.

    python -m churn.train
"""

from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, roc_auc_score

from churn.config import load_params
from churn.features import build_pipeline, split_xy

MODEL_PATH = Path("models/model.joblib")


def main() -> None:
    params = load_params()
    processed = Path(params["data"]["processed_dir"])
    X_train, y_train = split_xy(pd.read_csv(processed / "train.csv"))
    X_test, y_test = split_xy(pd.read_csv(processed / "test.csv"))

    pipeline = build_pipeline(params["train"], params["seed"])
    pipeline.fit(X_train, y_train)  # training data only: the test set stays unseen

    proba = pipeline.predict_proba(X_test)[:, 1]
    roc_auc = roc_auc_score(y_test, proba)  # ranking quality, robust to class imbalance
    accuracy = accuracy_score(y_test, pipeline.predict(X_test))
    baseline = accuracy_score(y_test, [0] * len(y_test))  # always predict "stays"

    # The whole pipeline (preprocessing + model) is saved: serving reuses it as is.
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, MODEL_PATH)
    print(
        f"train: model={params['train']['model']} roc_auc={roc_auc:.4f} "
        f"accuracy={accuracy:.4f} baseline_accuracy={baseline:.4f} -> {MODEL_PATH}"
    )


if __name__ == "__main__":
    main()
