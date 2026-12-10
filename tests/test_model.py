"""Model tests: quality, valid outputs, invariance, direction, robustness, slices."""

import numpy as np
import pytest

from churn.evaluate import compute_metrics
from churn.features import FEATURES


@pytest.fixture
def test_set(customers):
    return customers.iloc[2000:]  # the 1 000 customers the model never saw


def test_model_beats_the_quality_gate(model, test_set):
    assert compute_metrics(model, test_set)["roc_auc"] > 0.75


def test_model_beats_a_trivial_baseline(model, test_set):
    always_stay_accuracy = 1 - test_set["churn"].mean()
    assert compute_metrics(model, test_set)["accuracy"] >= always_stay_accuracy


def test_probabilities_are_valid(model, test_set):
    proba = model.predict_proba(test_set[FEATURES])[:, 1]
    assert proba.shape == (len(test_set),)
    assert np.all((proba >= 0) & (proba <= 1))


def test_invariance_to_customer_id(model, test_set):
    rows = test_set.head(20).copy()
    before = model.predict_proba(rows[FEATURES])[:, 1]
    rows["customer_id"] = "SOMEONE-ELSE"
    after = model.predict_proba(rows[FEATURES])[:, 1]
    np.testing.assert_allclose(before, after)


def test_more_support_calls_increase_churn_risk(model, test_set):
    rows = test_set.head(200).copy()
    base = model.predict_proba(rows[FEATURES])[:, 1].mean()
    rows["support_calls"] += 5
    assert model.predict_proba(rows[FEATURES])[:, 1].mean() > base


def test_two_year_contract_lowers_churn_risk(model, test_set):
    rows = test_set.head(200).copy()
    rows["contract"] = "month-to-month"
    monthly = model.predict_proba(rows[FEATURES])[:, 1].mean()
    rows["contract"] = "two-year"
    assert model.predict_proba(rows[FEATURES])[:, 1].mean() < monthly


def test_missing_total_charges_is_handled(model, test_set):
    rows = test_set.head(5).copy()
    rows["total_charges"] = np.nan
    assert not np.isnan(model.predict_proba(rows[FEATURES])).any()


def test_no_large_gap_between_seniors_and_others(model, test_set):
    seniors = test_set[test_set["is_senior"] == 1]
    others = test_set[test_set["is_senior"] == 0]
    gap = compute_metrics(model, seniors)["roc_auc"] - compute_metrics(model, others)["roc_auc"]
    assert abs(gap) < 0.10
