from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import pytest

from project.action_validation import _PriceIndex, _max_drawdown_between, _normalize_prices, _price_at_or_after


@pytest.mark.parametrize("tz", [None, timezone.utc, timezone(timedelta(hours=9))])
def test_price_index_matches_linear_reference(tz):
    start = datetime(2020, 1, 1, tzinfo=tz)
    points = [{"date": (start + timedelta(days=i // 2, hours=i % 2 * 2)).isoformat(),
               "price": [100.0, 120.0, 0.0, -3.0, float("nan"), 90.0][i % 6]}
              for i in range(80)]
    points.extend([points[5], {"date": "invalid", "price": 1}, {"date": start.isoformat(), "price": None}])
    prices = _normalize_prices(reversed(points))
    index = _PriceIndex(prices)
    for day in range(-2, 44):
        for horizon in [0, 1, 3, 13, 52]:
            begin = start + timedelta(days=day, hours=7)
            end = begin + timedelta(days=horizon)
            assert index.at_or_after(begin, horizon) is _price_at_or_after(prices, begin, horizon)
            actual = index.max_drawdown(begin, end)
            expected = _max_drawdown_between(prices, begin, end)
            assert actual == expected or (actual is not None and expected is not None and math.isnan(actual) and math.isnan(expected))


def test_price_index_falls_back_for_nonmonotonic_timestamps():
    # Preserve input order rather than silently re-sort.
    prices = [{"date": datetime(2026, 1, day), "price": float(day)} for day in [3, 1, 2]]
    index = _PriceIndex(prices)
    assert not index.monotonic
    assert index.at_or_after(datetime(2026, 1, 1)) is prices[0]
    assert index.max_drawdown(datetime(2026, 1, 1), datetime(2026, 1, 3)) == _max_drawdown_between(prices, datetime(2026, 1, 1), datetime(2026, 1, 3))
