"""params.yaml is validated on load: bad values fail early with a clear message."""

import pytest
import yaml

from churn.config import load_params


def _write(tmp_path, mutate):
    params = load_params()
    mutate(params)
    path = tmp_path / "params.yaml"
    path.write_text(yaml.safe_dump(params), encoding="utf-8")
    return path


def test_repository_params_are_valid():
    assert load_params()["train"]["model"] in {"random_forest", "logistic_regression"}


def test_unknown_model_is_rejected(tmp_path):
    path = _write(tmp_path, lambda p: p["train"].update(model="xgboost"))
    with pytest.raises(ValueError, match="model"):
        load_params(path)


@pytest.mark.parametrize("bad", [0, 1, 1.5, -0.2])
def test_test_size_out_of_range_is_rejected(tmp_path, bad):
    path = _write(tmp_path, lambda p: p["data"].update(test_size=bad))
    with pytest.raises(ValueError, match="test_size"):
        load_params(path)


def test_typo_in_key_is_rejected(tmp_path):
    path = _write(tmp_path, lambda p: p["train"]["random_forest"].update(n_estimator=10))
    with pytest.raises(ValueError, match="n_estimator"):
        load_params(path)
