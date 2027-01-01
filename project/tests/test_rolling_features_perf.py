from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from project.risk_line_feature_library import _percentile_last, _zscore_last
from project.rolling_features import rolling_percentile, rolling_zscore
from project.stress_monitor import _percentile_last_window, _zscore_last_window


@pytest.mark.parametrize("window", [1, 2, 5, 26, 52, 104, 1000])
def test_rolling_features_match_original_exactly(window):
    rng = np.random.default_rng(20270102)
    series_cases = [
        pd.Series(rng.normal(100, 15, 520)),
        pd.Series(rng.integers(1, 6, 520), dtype=float),
        pd.Series([5.0] * 120),
        pd.Series([1e18, 1e18 + 128] * 100),
        pd.Series([1.0, 2.0, 3.0, np.nan, 1.0, 2.0, 3.0] * 20),
        pd.Series([0.0, np.inf, 1.0, -np.inf, 5.0] * 20),
        pd.Series([], dtype=float),
    ]
    for series in series_cases:
        for z_reference, p_reference in [
            (_zscore_last_window, _percentile_last_window),
            (_zscore_last, _percentile_last),
        ]:
            rolling = series.rolling(window, min_periods=window)
            pd.testing.assert_series_equal(rolling_zscore(series, window, z_reference), rolling.apply(z_reference, raw=False), check_exact=True)
            pd.testing.assert_series_equal(rolling_percentile(series, window), rolling.apply(p_reference, raw=False), check_exact=True)
