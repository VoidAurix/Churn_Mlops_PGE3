"""Model registry: register, promote with evidence, export, roll back.

python -m churn.registry register            # new version + alias "challenger"
python -m churn.registry promote             # promote the challenger if it is better
python -m churn.registry promote --data data/production/labeled.csv
python -m churn.registry promote --bootstrap   # the gain must be statistically clear
python -m churn.registry export --alias champion --out models/champion
python -m churn.registry alias champion 1    # move an alias by hand (rollback)

The serving image is built from models:/churn-classifier@champion, so a rollback is
just moving the alias back to the previous version.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import joblib
import pandas as pd

from churn.config import load_params
from churn.evaluate import compute_metrics
from churn.features import split_xy
from churn.stats import paired_bootstrap

CHAMPION, CHALLENGER = "champion", "challenger"


def client():
    # MLflow is imported here, not at the top: the serving image does not ship it.
    import mlflow
    from mlflow import MlflowClient

    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db"))
    return MlflowClient()


def alias_version(c, name: str, alias: str):
    from mlflow.exceptions import MlflowException

    try:
        return c.get_model_version_by_alias(name, alias)
    except MlflowException:
        return None


def register(name: str) -> None:
    import mlflow

    metadata = json.loads(Path("models/metadata.json").read_text())
    metrics = json.loads(Path("reports/metrics.json").read_text())
    c = client()
    version = mlflow.register_model(metadata["model_uri"], name)
    for key, value in metrics.items():
        c.set_model_version_tag(name, version.version, f"test_{key}", str(value))
    c.set_model_version_tag(name, version.version, "git_commit", metadata["git_commit"])
    c.set_registered_model_alias(name, CHALLENGER, version.version)
    print(f"registered {name} version {version.version} as @{CHALLENGER}")


def promote(name: str, data: Path, min_delta: float, bootstrap: bool = False) -> None:
    import mlflow

    c = client()
    challenger = alias_version(c, name, CHALLENGER)
    if challenger is None:
        sys.exit("no @challenger version: run 'register' first")
    champion = alias_version(c, name, CHAMPION)
    if champion is None:
        c.set_registered_model_alias(name, CHAMPION, challenger.version)
        print(f"no champion yet: version {challenger.version} becomes @{CHAMPION}")
        return
    if champion.version == challenger.version:
        print(f"version {champion.version} is already @{CHAMPION}: nothing to do")
        return

    # Both models are scored on the same customers.
    df = pd.read_csv(data)
    X, y = split_xy(df)
    proba, scores = {}, {}
    for alias in (CHAMPION, CHALLENGER):
        model = mlflow.sklearn.load_model(f"models:/{name}@{alias}")
        proba[alias] = model.predict_proba(X)[:, 1]
        scores[alias] = compute_metrics(model, df)["roc_auc"]
    print(
        f"on {data}: champion v{champion.version} roc_auc={scores[CHAMPION]}, "
        f"challenger v{challenger.version} roc_auc={scores[CHALLENGER]}"
    )

    if bootstrap:
        test = paired_bootstrap(y, proba[CHAMPION], proba[CHALLENGER])
        print(
            f"bootstrap: difference {test['difference']:+.4f}, 95 % interval "
            f"[{test['ci_low']:+.4f}, {test['ci_high']:+.4f}], "
            f"P(challenger better) = {test['prob_b_better']}"
        )
        wins = test["ci_low"] > min_delta  # the whole interval must be above the margin
    else:
        wins = scores[CHALLENGER] >= scores[CHAMPION] + min_delta

    if wins:
        c.set_registered_model_alias(name, CHAMPION, challenger.version)
        c.set_model_version_tag(name, champion.version, "replaced_by", challenger.version)
        print(f"PROMOTED: version {challenger.version} is now @{CHAMPION}")
    else:
        print(f"KEPT: champion stays version {champion.version}")


def export(name: str, alias: str, out: Path) -> None:
    import mlflow

    c = client()
    version = alias_version(c, name, alias)
    if version is None:
        sys.exit(f"no @{alias} version of {name}")
    model = mlflow.sklearn.load_model(f"models:/{name}@{alias}")
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, out / "model.joblib")
    metadata = {
        "model_name": name,
        "version": version.version,
        "alias": alias,
        "run_id": version.run_id,
        "tags": version.tags,
    }
    (out / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", newline="\n")
    print(f"exported {name} v{version.version} (@{alias}) to {out}")


def set_alias(name: str, alias: str, version: str) -> None:
    c = client()
    previous = alias_version(c, name, alias)
    c.set_registered_model_alias(name, alias, version)
    was = f" (was version {previous.version})" if previous else ""
    print(f"@{alias} now points to version {version}{was}")


def main() -> None:
    params = load_params()
    name = params["mlflow"]["model_name"]

    parser = argparse.ArgumentParser(description="Model registry operations")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("register")
    p = sub.add_parser("promote")
    p.add_argument("--data", type=Path, default=Path(params["data"]["processed_dir"]) / "test.csv")
    p.add_argument("--min-delta", type=float, default=0.0)
    p.add_argument("--bootstrap", action="store_true", help="require a significant gain")
    e = sub.add_parser("export")
    e.add_argument("--alias", default=CHAMPION)
    e.add_argument("--out", type=Path, default=Path("models/champion"))
    a = sub.add_parser("alias")
    a.add_argument("alias")
    a.add_argument("version")

    args = parser.parse_args()
    if args.command == "register":
        register(name)
    elif args.command == "promote":
        promote(name, args.data, args.min_delta, args.bootstrap)
    elif args.command == "export":
        export(name, args.alias, args.out)
    else:
        set_alias(name, args.alias, args.version)


if __name__ == "__main__":
    main()
