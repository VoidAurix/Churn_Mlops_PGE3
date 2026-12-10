"""Paired bootstrap of a metric difference between two models.

A 0.01 ROC AUC gap on 600 customers may be luck. Resampling the same customers for
both models gives an interval for the difference instead of one number.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from sklearn.metrics import roc_auc_score


def paired_bootstrap(
    y: np.ndarray,
    proba_a: np.ndarray,
    proba_b: np.ndarray,
    metric: Callable[[np.ndarray, np.ndarray], float] = roc_auc_score,
    n_resamples: int = 1000,
    seed: int = 0,
) -> dict[str, float]:
    """Difference metric(b) - metric(a), with a 95 % bootstrap interval."""
    y, proba_a, proba_b = np.asarray(y), np.asarray(proba_a), np.asarray(proba_b)
    rng = np.random.default_rng(seed)
    n = len(y)
    diffs = []
    for _ in range(n_resamples):
        idx = rng.integers(0, n, n)  # with replacement, same customers for both models
        if y[idx].min() == y[idx].max():
            continue  # one class only: the metric is not defined
        diffs.append(metric(y[idx], proba_b[idx]) - metric(y[idx], proba_a[idx]))
    diffs = np.array(diffs)
    low, high = np.percentile(diffs, [2.5, 97.5])
    return {
        "difference": round(float(metric(y, proba_b) - metric(y, proba_a)), 4),
        "ci_low": round(float(low), 4),
        "ci_high": round(float(high), 4),
        "prob_b_better": round(float((diffs > 0).mean()), 3),
    }
