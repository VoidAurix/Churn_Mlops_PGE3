"""Data contract of the CRM export.

Three levels of defence:
- fail fast:   ``RAW_SCHEMA`` stops training on invalid data (in ``churn.prepare``);
- quarantine:  ``quarantine()`` sets invalid rows aside at scoring time, with a reason;
- stop batch:  ``check_batch()`` rejects a whole file that is obviously broken.
"""

from __future__ import annotations

import pandas as pd
import pandera.pandas as pa
from pandera.errors import SchemaErrors

from churn.data import CONTRACTS, INTERNET_SERVICES, PAYMENT_METHODS


class BatchError(ValueError):
    """The whole batch is unusable: a problem with the file, not with single rows."""


def _total_charges_consistent(df: pd.DataFrame) -> pd.Series:
    """Cross-column rule, one boolean per row.

    - a missing total is only allowed for new customers (tenure 0, not billed yet);
    - otherwise the total cannot exceed tenure x monthly price (+6 % for past prices).
    A negative tenure gives a negative ceiling, so the row fails here too.
    """
    total, tenure, monthly = df["total_charges"], df["tenure_months"], df["monthly_charges"]
    new_customer = total.isna() & tenure.eq(0)
    billed = total.notna() & (total <= tenure * monthly * 1.06 + 0.01)
    return new_customer | billed


_COLUMNS = {
    "customer_id": pa.Column(str, pa.Check.str_matches(r"^C\d{3,}-\d{6}$"), unique=True),
    "tenure_months": pa.Column(int, pa.Check.in_range(0, 72)),
    "monthly_charges": pa.Column(float, pa.Check.in_range(0, 500)),
    "total_charges": pa.Column(float, pa.Check.ge(0), nullable=True),
    "contract": pa.Column(str, pa.Check.isin(CONTRACTS)),
    "payment_method": pa.Column(str, pa.Check.isin(PAYMENT_METHODS)),
    "internet_service": pa.Column(str, pa.Check.isin(INTERNET_SERVICES)),
    "support_calls": pa.Column(int, pa.Check.ge(0)),
    "is_senior": pa.Column(int, pa.Check.isin([0, 1])),
    "churn": pa.Column(int, pa.Check.isin([0, 1])),
}

RAW_SCHEMA = pa.DataFrameSchema(
    _COLUMNS,
    checks=[pa.Check(_total_charges_consistent, name="total_charges_consistent")],
    coerce=True,  # "33" read as text becomes 33; "abc" fails instead of passing silently
    strict=True,  # an unexpected column is an error, not a silent new feature
)

# At scoring time the label does not exist yet.
SCORING_SCHEMA = RAW_SCHEMA.remove_columns(["churn"])


def check_batch(df: pd.DataFrame, min_rows: int = 100, max_missing: float = 0.05) -> None:
    """Reject the whole file when it is obviously broken (raises ``BatchError``)."""
    if len(df) < min_rows:
        raise BatchError(f"only {len(df)} rows (minimum {min_rows}): incomplete export?")
    missing = df.isna().mean()
    too_empty = missing[missing > max_missing]
    if not too_empty.empty:
        raise BatchError(f"columns too empty: {too_empty.round(3).to_dict()}")


def quarantine(
    df: pd.DataFrame, schema: pa.DataFrameSchema = SCORING_SCHEMA
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split a batch into ``(valid, invalid)``; invalid rows get a ``reason`` column.

    A table-level failure (missing column, wrong column set) has no row index:
    no single row can be set aside, so the error is raised.
    """
    try:
        return schema.validate(df, lazy=True), df.iloc[0:0].assign(reason=pd.Series(dtype=str))
    except SchemaErrors as err:
        cases = err.failure_cases
        if cases["index"].isna().any():
            raise
        # A row-level check reports one failure per column: label it "row" once.
        row_level = cases["schema_context"].eq("DataFrameSchema")
        column = cases["column"].astype(str).where(~row_level, "row")
        cases = cases.assign(what=column + ": " + cases["check"].astype(str))
        reasons = cases.groupby("index")["what"].agg(lambda s: "; ".join(sorted(set(s))))
        bad = df.index.isin(reasons.index)
        invalid = df[bad].assign(reason=reasons)
        valid = schema.validate(df[~bad], lazy=True)
        return valid, invalid
