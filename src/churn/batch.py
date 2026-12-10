"""Batch scoring with a data contract: valid rows are scored, invalid rows quarantined.

python -m churn.batch --input data/production/week.csv --output reports/scores.csv
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd

from churn.features import FEATURES
from churn.schema import check_batch, quarantine


def score(model, customers: pd.DataFrame, version: str | None) -> pd.DataFrame:
    """Highest risk first: the retention team calls from the top of the file."""
    return (
        customers[["customer_id"]]
        .assign(
            churn_probability=model.predict_proba(customers[FEATURES])[:, 1].round(4),
            model_version=version,
        )
        .sort_values("churn_probability", ascending=False)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--quarantine", type=Path, default=Path("reports/quarantine.csv"))
    parser.add_argument("--model", type=Path, default=Path("models/champion/model.joblib"))
    args = parser.parse_args()

    raw = pd.read_csv(args.input)
    check_batch(raw)  # the whole file is unusable: stop loudly
    valid, invalid = quarantine(raw[["customer_id", *FEATURES]])  # bad rows set aside

    model = joblib.load(args.model)
    meta = args.model.with_name("metadata.json")
    version = json.loads(meta.read_text()).get("version") if meta.exists() else None

    args.output.parent.mkdir(parents=True, exist_ok=True)
    score(model, valid, version).to_csv(args.output, index=False)
    args.quarantine.parent.mkdir(parents=True, exist_ok=True)
    invalid.to_csv(args.quarantine, index=False)
    print(
        f"batch: {len(valid)} scored ({args.output}), "
        f"{len(invalid)} quarantined ({args.quarantine})"
    )


if __name__ == "__main__":
    main()
