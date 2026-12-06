from __future__ import annotations

from datetime import date

from project.muse_weekly_comparison import MACRO, REGIONS, score_snapshot


def _snapshot() -> dict:
    def source(symbol: str) -> dict:
        return {
            "value": 100,
            "symbol": symbol,
            "basis": "unadjusted_close",
            "unit": "USD",
            "status": "confirmed",
            "as_of": "2026-01-02",
            "expected_session": "2026-01-02",
            "source": "https://example.com/demo",
        }

    return {
        "cutoff": "2026-01-02",
        "regions": {
            k: {
                **source(v),
                "endpoints_verified": True,
                "week_pct": 1,
                "month_pct": 2,
                "quarter_pct": 3,
                "six_month_pct": 4,
                "range_position": 50,
                "ema_gap_pct": 1,
                "ema_4w_pct": 2,
            }
            for k, v in REGIONS.items()
        },
        "macro": {k: {**source(v), "points": 50, "reason": "架空の同一条件"} for k, v in MACRO.items()},
    }


def test_alternative_with_ties_and_complete_evidence() -> None:
    r = score_snapshot(_snapshot(), date(2026, 1, 2))
    assert r["method"] == "alternative"
    assert all(x["rank_points"] == 50 for x in r["regions"].values())


def test_wrong_etf_and_missing_macro_never_rank() -> None:
    x = _snapshot()
    x["regions"]["EU"]["symbol"] = "VEA"
    r = score_snapshot(x, date(2026, 1, 2))
    assert r["method"] is None
    x = _snapshot()
    x["macro"]["VIX"]["reason"] = ""
    r = score_snapshot(x, date(2026, 1, 2))
    assert all(y["strict"] is None and y["alternative"] is None for y in r["regions"].values())


def test_strict_adds_direction_strength() -> None:
    x = _snapshot()
    for row in x["regions"].values():
        row.update(hilbert_verified=True, confirmed_weeks=104, phase="上昇初期", amplitude_percentile=100, angle_deg=-90)
    r = score_snapshot(x, date(2026, 1, 2))
    assert r["method"] == "strict"
    assert r["regions"]["US"]["strict"] == 70
