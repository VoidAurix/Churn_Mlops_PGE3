"""Tests of the data: generator, contract, cleaning, split, quarantine and batch checks."""

import pandas as pd
import pytest
from pandera.errors import SchemaError, SchemaErrors

from churn.data import generate_customers
from churn.features import FEATURES, ID_COLUMN, TARGET
from churn.prepare import clean, split
from churn.schema import RAW_SCHEMA, BatchError, check_batch, quarantine


def test_generator_is_deterministic():
    assert generate_customers(300, seed=5).equals(generate_customers(300, seed=5))


def test_cleaned_data_respects_the_contract(customers):
    RAW_SCHEMA.validate(clean(customers), lazy=True)


def test_raw_export_contains_duplicates_and_missing_totals(customers):
    assert customers[ID_COLUMN].duplicated().any()
    assert customers["total_charges"].isna().any()


def test_duplicated_ids_break_the_contract(customers):
    with pytest.raises(SchemaError):
        RAW_SCHEMA.validate(customers)


def test_churn_rate_is_realistic(customers):
    assert 0.15 < customers[TARGET].mean() < 0.40


def test_drift_raises_prices():
    before = generate_customers(2000, seed=3, drift=0.0)["monthly_charges"].mean()
    after = generate_customers(2000, seed=3, drift=1.0)["monthly_charges"].mean()
    assert after > before + 10


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("tenure_months", -1),
        ("contract", "weekly"),
        ("is_senior", 2),
        ("monthly_charges", -5.0),
    ],
)
def test_schema_rejects_invalid_values(customers, column, value):
    df = clean(customers).astype({column: object})
    df.loc[0, column] = value
    with pytest.raises(SchemaError):
        RAW_SCHEMA.validate(df)


def test_schema_rejects_inconsistent_total_charges(customers):
    df = clean(customers)
    row = df["total_charges"].notna().idxmax()
    df.loc[row, "total_charges"] = df.loc[row, "tenure_months"] * df.loc[row, "monthly_charges"] * 3
    with pytest.raises(SchemaError, match="total_charges_consistent"):
        RAW_SCHEMA.validate(df)


def test_clean_removes_duplicate_customers():
    base = generate_customers(1000, seed=3, duplicates=False)
    doubled = pd.concat([base, base.head(50)], ignore_index=True)
    assert len(doubled) - len(clean(doubled)) == 50
    assert not clean(doubled)[ID_COLUMN].duplicated().any()


def test_split_is_stratified(customers):
    train, test = split(clean(customers), test_size=0.2, seed=0)
    assert len(test) == 600
    assert abs(train[TARGET].mean() - test[TARGET].mean()) < 0.01
    assert set(train[ID_COLUMN]).isdisjoint(test[ID_COLUMN])


def _scoring_batch(n=200):
    week = generate_customers(n, seed=21, duplicates=False).drop(columns=TARGET)
    return week[[ID_COLUMN, *FEATURES]].astype({"contract": object})


def test_quarantine_keeps_good_rows_and_explains_bad_ones():
    week = _scoring_batch()
    week.loc[3, "contract"] = "weekly"
    week.loc[7, "tenure_months"] = -4
    valid, invalid = quarantine(week)
    assert len(valid) == 198
    assert list(invalid.index) == [3, 7]
    assert "contract" in invalid.loc[3, "reason"]
    assert "tenure_months" in invalid.loc[7, "reason"]


def test_a_missing_column_cannot_be_quarantined():
    with pytest.raises(SchemaErrors):
        quarantine(_scoring_batch().drop(columns="contract"))


def test_batch_checks_reject_a_truncated_export():
    week = _scoring_batch()
    with pytest.raises(BatchError, match="rows"):
        check_batch(week.head(10))
    with pytest.raises(BatchError, match="too empty"):
        check_batch(week.assign(support_calls=None))


def test_contract_accepts_any_seed_in_customer_ids():
    # IDs are "C{seed:03d}-{i:06d}": a 4-digit seed (e.g. 2025) is a valid export.
    RAW_SCHEMA.validate(clean(generate_customers(200, seed=2025)), lazy=True)
