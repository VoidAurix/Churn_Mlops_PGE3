"""Same data + same params + same seed must give exactly the same model."""

import numpy as np
import pytest

from churn.config import load_params
from churn.data import generate_customers
from churn.features import build_pipeline, split_xy
from churn.prepare import clean


@pytest.mark.parametrize("model", ["random_forest", "logistic_regression"])
def test_training_is_deterministic(model):
    params = load_params()
    params["train"]["model"] = model
    X, y = split_xy(clean(generate_customers(500, seed=0)))

    first = build_pipeline(params["train"], params["seed"]).fit(X, y)
    second = build_pipeline(params["train"], params["seed"]).fit(X, y)

    # Predicted classes must be exactly identical.
    np.testing.assert_array_equal(first.predict(X), second.predict(X))
    # Probabilities too, up to float rounding: with n_jobs=-1 the forest sums its trees
    # on several threads in a varying order, which changes the last bit (~1e-16).
    np.testing.assert_allclose(first.predict_proba(X), second.predict_proba(X), rtol=0, atol=1e-12)


def test_data_generator_is_deterministic():
    assert generate_customers(200, seed=1).equals(generate_customers(200, seed=1))
