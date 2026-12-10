"""Hyperparameter search with Optuna, tracked in MLflow.

Writes the best parameters to reports/best_params.yaml (they are not applied automatically).

python -m churn.tune --trials 20
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from sklearn.model_selection import StratifiedKFold, cross_val_score

from churn.config import load_params
from churn.features import build_pipeline, split_xy


def suggest(trial: Any) -> dict[str, Any]:
    """The search space: the algorithm itself, then its own hyperparameters."""
    model = trial.suggest_categorical("model", ["logistic_regression", "random_forest"])
    if model == "logistic_regression":
        hyper = {"C": trial.suggest_float("C", 1e-3, 10.0, log=True)}
    else:
        hyper = {
            "n_estimators": trial.suggest_int("n_estimators", 50, 400, step=50),
            "max_depth": trial.suggest_int("max_depth", 3, 14),
            "min_samples_leaf": trial.suggest_int("min_samples_leaf", 1, 20),
        }
    return {"model": model, model: hyper}


def main() -> None:
    import mlflow
    import optuna

    parser = argparse.ArgumentParser()
    parser.add_argument("--trials", type=int, default=20)
    args = parser.parse_args()

    params = load_params()
    # Training set only: the test set stays unseen until the final evaluation.
    X, y = split_xy(pd.read_csv(Path(params["data"]["processed_dir"]) / "train.csv"))
    # Same folds for every trial, so trials are compared fairly.
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=params["seed"])

    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db"))
    mlflow.set_experiment(params["mlflow"]["experiment"] + "-tuning")

    def objective(trial: optuna.Trial) -> float:
        train_params = suggest(trial)
        with mlflow.start_run(run_name=f"trial-{trial.number}", nested=True):
            pipeline = build_pipeline(train_params, params["seed"])
            auc = cross_val_score(pipeline, X, y, cv=cv, scoring="roc_auc").mean()
            mlflow.log_params(trial.params)
            mlflow.log_metric("cv_roc_auc", auc)
        return auc

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    with mlflow.start_run(run_name="optuna-search"):
        sampler = optuna.samplers.TPESampler(seed=params["seed"])
        study = optuna.create_study(direction="maximize", sampler=sampler)
        study.optimize(objective, n_trials=args.trials)
        mlflow.log_params({f"best_{k}": v for k, v in study.best_params.items()})
        mlflow.log_metric("best_cv_roc_auc", study.best_value)

    best = dict(study.best_params)
    model = best.pop("model")
    result = {"model": model, model: best}
    Path("reports").mkdir(exist_ok=True)
    Path("reports/best_params.yaml").write_text(yaml.safe_dump({"train": result}))
    print(f"best cv_roc_auc={study.best_value:.4f} with {result}")


if __name__ == "__main__":
    main()
