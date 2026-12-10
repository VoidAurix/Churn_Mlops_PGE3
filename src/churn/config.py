"""Load and validate ``params.yaml``, the single source of every tunable value."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

# Relative on purpose: commands run from the repository root, on any machine.
PARAMS_FILE = Path("params.yaml")


class _Strict(BaseModel):
    # A typo such as `n_estimator` must fail loudly, not be silently ignored.
    model_config = ConfigDict(extra="forbid")


class DataParams(_Strict):
    raw_path: str
    processed_dir: str
    test_size: float = Field(gt=0, lt=1)


class LogisticRegressionParams(_Strict):
    C: float = Field(gt=0)


class RandomForestParams(_Strict):
    n_estimators: int = Field(ge=1)
    max_depth: int | None = Field(default=None, ge=1)
    min_samples_leaf: int = Field(ge=1)


class TrainParams(_Strict):
    model: Literal["random_forest", "logistic_regression"]
    logistic_regression: LogisticRegressionParams
    random_forest: RandomForestParams


class EvaluateParams(_Strict):
    threshold: float = Field(gt=0, lt=1)
    min_roc_auc: float = Field(ge=0, le=1)


class MlflowParams(_Strict):
    experiment: str
    model_name: str


class Params(_Strict):
    seed: int
    data: DataParams
    train: TrainParams
    evaluate: EvaluateParams
    mlflow: MlflowParams


def load_params(path: Path = PARAMS_FILE) -> dict:
    """Read ``params.yaml``, validate it, and return it as a plain dict.

    ``yaml.safe_load`` only builds plain types (it cannot run code hidden in the file).
    Validation turns an unknown model name or a ``test_size`` of 1.5 into a clear error
    at start-up, instead of a crash (or a silently wrong model) halfway through training.
    """
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    try:
        return Params.model_validate(raw).model_dump()
    except ValidationError as err:
        raise ValueError(f"Invalid configuration in {path}:\n{err}") from err
