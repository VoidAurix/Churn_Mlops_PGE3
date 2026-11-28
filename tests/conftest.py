"""Shared fixtures: built once per test session, so the suite stays fast."""

import json

import joblib
import pytest

from churn.data import generate_customers
from churn.features import build_pipeline, split_xy

# Small, fast model: the tests check behaviour, not performance.
PARAMS = {
    "seed": 0,
    "train": {
        "model": "random_forest",
        "random_forest": {"n_estimators": 60, "max_depth": 6, "min_samples_leaf": 5},
    },
}


@pytest.fixture(scope="session")
def customers():
    """A dirty export, like the real one: duplicates and missing totals included."""
    return generate_customers(3000, seed=1)


@pytest.fixture(scope="session")
def model(customers):
    X, y = split_xy(customers.iloc[:2000])
    return build_pipeline(PARAMS["train"], PARAMS["seed"]).fit(X, y)


@pytest.fixture(scope="session")
def model_file(model, tmp_path_factory):
    """The model saved to disk, with its metadata, as the API loads it."""
    folder = tmp_path_factory.mktemp("model")
    path = folder / "model.joblib"
    joblib.dump(model, path)
    (folder / "metadata.json").write_text(json.dumps({"version": "test"}), encoding="utf-8")
    return path
