"""Features and model as one scikit-learn pipeline.

Every transformation lives inside the pipeline, so it is learned on the training set only
(no leakage) and the exact same code runs at training and at serving time (no skew).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

TARGET = "churn"
ID_COLUMN = "customer_id"

# Explicit lists: the contract of the model. A new column in the export is ignored
# instead of silently becoming a feature.
NUMERIC_FEATURES = ["tenure_months", "monthly_charges", "total_charges", "support_calls"]
CATEGORICAL_FEATURES = ["contract", "payment_method", "internet_service"]
BINARY_FEATURES = ["is_senior"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES + BINARY_FEATURES

RATIO_FEATURES = ["avg_monthly_spend", "calls_per_year"]


class RatioFeatures(BaseEstimator, TransformerMixin):
    """Fill missing totals and add two ratio features.

    Stateless: ``fit`` learns nothing, so it cannot leak test information.
    """

    def fit(self, X: pd.DataFrame, y=None) -> RatioFeatures:
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        X = X.copy()
        # New customers have no bill yet: their total is tenure x monthly price,
        # a per-row rule instead of Kevin's global mean computed on the whole file.
        X["total_charges"] = X["total_charges"].fillna(
            X["tenure_months"] * X["monthly_charges"]
        )
        tenure = X["tenure_months"].clip(lower=1)  # avoid dividing by 0
        X["avg_monthly_spend"] = X["total_charges"] / tenure
        X["calls_per_year"] = X["support_calls"] / (tenure / 12)
        return X


def build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        [
            ("num", StandardScaler(), NUMERIC_FEATURES + RATIO_FEATURES),
            # Unseen categories at serving time become all zeros instead of crashing.
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
            ("bin", "passthrough", BINARY_FEATURES),
        ]
    )


def build_model(train_params: dict, seed: int):
    name = train_params["model"]
    if name == "logistic_regression":
        return LogisticRegression(
            **train_params["logistic_regression"], max_iter=1000, random_state=seed
        )
    if name == "random_forest":
        return RandomForestClassifier(
            **train_params["random_forest"], random_state=seed, n_jobs=-1
        )
    raise ValueError(f"Unknown model {name!r}: use random_forest or logistic_regression")


def build_pipeline(train_params: dict, seed: int) -> Pipeline:
    return Pipeline(
        [
            ("ratios", RatioFeatures()),
            ("preprocess", build_preprocessor()),
            ("model", build_model(train_params, seed)),
        ]
    )


def split_xy(df: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    return df[FEATURES], df[TARGET].to_numpy()
