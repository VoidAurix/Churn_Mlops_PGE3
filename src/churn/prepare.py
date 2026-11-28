"""Clean the raw export and split it into train and test sets.

    python -m churn.prepare
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

from churn.config import load_params
from churn.features import ID_COLUMN, TARGET
from churn.schema import RAW_SCHEMA


def clean(df: pd.DataFrame) -> pd.DataFrame:
    # A customer exported twice could land in both train and test (leakage).
    return df.drop_duplicates(subset=ID_COLUMN).reset_index(drop=True)


def split(df: pd.DataFrame, test_size: float, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    # Stratified: train and test keep the same churn rate. Seeded: same split everywhere.
    return train_test_split(df, test_size=test_size, random_state=seed, stratify=df[TARGET])


def main() -> None:
    params = load_params()
    raw = pd.read_csv(params["data"]["raw_path"])
    # Fail fast: the contract is checked on the cleaned data, before anything is trained.
    # lazy=True collects every failure into one report instead of stopping at the first.
    df = RAW_SCHEMA.validate(clean(raw), lazy=True)
    train, test = split(df, params["data"]["test_size"], params["seed"])

    out = Path(params["data"]["processed_dir"])
    out.mkdir(parents=True, exist_ok=True)
    train.to_csv(out / "train.csv", index=False)
    test.to_csv(out / "test.csv", index=False)
    print(f"prepare: {len(raw)} raw rows, train {len(train)}, test {len(test)}")


if __name__ == "__main__":
    main()
