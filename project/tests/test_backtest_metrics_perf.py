from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from project.risk_line_backtest import _classification_metrics, _scan_feature_thresholds


def _reference(predicted: pd.Series, target: pd.Series, lead: pd.Series) -> dict | None:
    tp = int((predicted & target).sum())
    fp = int((predicted & ~target).sum())
    fn = int((~predicted & target).sum())
    tn = int((~predicted & ~target).sum())
    if tp + fp + fn + tn == 0:
        return None
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 0.0 if precision + recall == 0 else 2.0 * precision * recall / (precision + recall)
    false_positive_rate = fp / (fp + tn) if fp + tn else 0.0
    predicted_count = int(predicted.sum())
    coverage = predicted_count / len(predicted) if len(predicted) else 0.0
    average_lead_weeks = float(lead[predicted & target].mean()) if tp else None
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "false_positive_rate": round(false_positive_rate, 4),
        "coverage": round(coverage, 4),
        "predicted_count": predicted_count,
        "true_positive_count": tp,
        "average_lead_weeks": round(average_lead_weeks, 4) if average_lead_weeks is not None else None,
    }


def test_vector_metrics_exact() -> None:
    rng = np.random.default_rng(20270102)
    for size, prevalence in itertools.product([0, 1, 2, 52, 520], [0.0, 0.01, 0.5, 1.0]):
        idx = pd.date_range("2020-01-01", periods=size)
        a = pd.Series(rng.random(size) < prevalence, index=idx)
        b = pd.Series(rng.random(size) < 0.5, index=idx)
        lead = pd.Series(rng.integers(1, 19, size).astype(float), index=idx)
        lead.iloc[::3] = np.nan
        for pred, target in [(a, b), (b, a), (a.iloc[::-1], b), (a.astype("boolean"), b.astype("boolean"))]:
            expected = _reference(pred, target, lead)
            actual = _classification_metrics(pred, target, lead)
            assert str(actual) == str(expected)


def test_batch_quantiles_preserve_scalar_scan() -> None:
    rng = np.random.default_rng(20270102)
    quantiles = (0.9, 0.1, 0.5, 0.5, 0.85, 0.15, 0.0, 1.0, 0.3)
    for values in (
        rng.normal(size=160),
        np.zeros(40),
        np.repeat([1.0, 2.0, 3.0], 20),
        rng.normal(size=40).astype(np.float32),
        np.array([0.0, 1.0, 2.0], dtype=float),
        np.array([0.0, np.nan, 3.0, 5.0]),
        np.array([0.0, np.inf, -np.inf, 5.0]),
        np.array([1.0e15, 1.0e15 + 1.0, 1.0e15 + 2.0]),
        np.array([], dtype=float),
    ):
        frame = pd.DataFrame({"feature": values, "target": np.arange(len(values)) % 2 == 0, "lead": np.arange(len(values), dtype=float)})
        for direction in ("higher", "lower"):
            expected = []
            for q in quantiles:
                if not 0 < q < 1:
                    continue
                threshold = float(frame["feature"].quantile(q))
                if direction == "higher":
                    if q < 0.5:
                        continue
                    predicted = frame["feature"] >= threshold
                else:
                    if q > 0.5:
                        continue
                    predicted = frame["feature"] <= threshold
                metrics = _reference(predicted, frame["target"], frame["lead"])
                if metrics is not None:
                    expected.append({"feature": "feature", "threshold": round(threshold, 6), "quantile": q, **metrics})
            result = _scan_feature_thresholds(frame, "feature", "target", "lead", direction, quantiles)
            assert str(result) == str(expected)
