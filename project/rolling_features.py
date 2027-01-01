"""Full-window rolling features shared by monitoring and calibration.

Pandas supplies only complete finite windows to the raw callback. Keep the
original two-pass population standard deviation (not rolling variance, which
may round differently near a decision threshold). Missing windows stay NaN.
"""
from __future__ import annotations

from collections.abc import Callable
from importlib.util import find_spec

import numpy as np
import pandas as pd


def _zscore_full_window(values: np.ndarray) -> float:
    if len(values) < 2:
        return float("nan")
    std = float(values.std(ddof=0))
    if std == 0:
        return float("nan")
    return (float(values[-1]) - float(values.mean())) / std


def _percentile_full_window(values: np.ndarray) -> float:
    if len(values) < 2:
        return float("nan")
    # Same average rank divided by count, including ties.
    last = values[-1]
    return float((np.count_nonzero(values < last) + (np.count_nonzero(values == last) + 1) / 2) / len(values))


def rolling_zscore(series: pd.Series, window: int, reference: Callable[[pd.Series], float]) -> pd.Series:
    rolling = series.rolling(window, min_periods=window)
    # Preserve the installed Pandas optional aggregation backend's behavior.
    if find_spec("bottleneck") is not None and pd.get_option("compute.use_bottleneck"):
        return rolling.apply(reference, raw=False)
    return rolling.apply(_zscore_full_window, raw=True)


def rolling_percentile(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window, min_periods=window).apply(_percentile_full_window, raw=True)
