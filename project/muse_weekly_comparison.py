"""Snapshot-based Muse scoring; no dependency on, or output to, the PC decision policy."""

from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path
from typing import Any

from project.daily_fund_diagnostic import _read_metric

REGIONS = {"US": "SPY", "EU": "FEZ", "JP": "1306.T", "EM": "EEM"}
MACRO = {"VIX": "^VIX", "HYG": "HYG", "US10Y": "DGS10", "DXY": "DX-Y.NYB", "USO": "USO"}
WEIGHTS = {"US": (30, 30, 25, 10, 5), "EU": (25, 30, 20, 10, 15), "JP": (25, 25, 15, 20, 15), "EM": (25, 25, 20, 25, 5)}
PHASES = {"ピーク": 50, "下落初期": 25, "下落後期": 0, "底打ち接近": 35, "底打ち圏": 50, "上昇初期": 100, "上昇後期": 75, "ピーク接近": 60}


def _rank(values: dict[str, float | None]) -> dict[str, float | None]:
    known = [v for v in values.values() if v is not None]
    if len(known) != 4:
        return dict.fromkeys(values)
    return {k: 100 * (sum(x < v for x in known) + (known.count(v) - 1) / 2) / 3 for k, v in values.items() if v is not None}


def _weighted(parts: list[tuple[float | None, int]], *, partial: bool = False) -> float | None:
    known = [(v, w) for v, w in parts if v is not None]
    if not known or (len(known) != len(parts) and not partial):
        return None
    return sum(v * w for v, w in known) / sum(w for _, w in known)


def _cycle(m: float | None, q: float | None) -> float | None:
    if m is None or q is None:
        return None
    a = m - q / 3
    if (m > 0 and q <= 0) or a > 1:
        return 100
    if (m < 0 and q >= 0) or a < -1:
        return 25
    if m > 0 and q > 0:
        return 75
    if m < 0 and q < 0:
        return 0
    return 50


def _validate_source(item: dict[str, Any], symbol: str, day: date) -> bool:
    try:
        value, _ = _read_metric(item, day)
        return item["symbol"] == symbol and math.isfinite(float(value))
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return False


def _finite(row: dict[str, Any], key: str, low: float = -math.inf, high: float = math.inf) -> float | None:
    x = row.get(key)
    if isinstance(x, int | float) and not isinstance(x, bool) and math.isfinite(x) and low <= x <= high:
        return float(x)
    return None


def score_snapshot(payload: dict[str, Any], cutoff: date) -> dict[str, Any]:
    if payload.get("cutoff") != cutoff.isoformat():
        return {"status": "要確認：比較枠の基準日不一致", "regions": {}}
    regions = {}
    for k, symbol in REGIONS.items():
        row = payload.get("regions", {}).get(k, {})
        valid = _validate_source(row, symbol, cutoff) and row.get("basis") == "unadjusted_close" and row.get("endpoints_verified") is True
        regions[k] = row if valid else {}
    rank = {
        key: _rank({k: _finite(v, key) for k, v in regions.items()})
        for key in ("week_pct", "month_pct", "quarter_pct", "six_month_pct", "ema_gap_pct", "ema_4w_pct")
    }
    macro = []
    for name, symbol in MACRO.items():
        row = payload.get("macro", {}).get(name, {})
        proxy = name == "DXY" and row.get("symbol") == "UUP" and row.get("proxy") is True and row.get("proxy_allowed") is True
        points = _finite(row, "points")
        valid = _validate_source(row, "UUP" if proxy else symbol, cutoff) and str(row.get("reason") or "").strip()
        macro.append(points if valid and points in {0, 50, 100} else None)
    result = {}
    for key, row in regions.items():
        relative = _weighted([(rank[k][key], 1) for k in ("week_pct", "month_pct", "quarter_pct")])
        m, q = _finite(row, "month_pct"), _finite(row, "quarter_pct")
        macro_region = _weighted(list(zip(macro, WEIGHTS[key], strict=True)))
        alt_trend = _weighted(
            [
                (rank["month_pct"][key], 25),
                (rank["quarter_pct"][key], 35),
                (rank["six_month_pct"][key], 25),
                (_finite(row, "range_position", 0, 100), 15),
            ],
            partial=True,
        )
        alternative = _weighted([(alt_trend, 35), (_cycle(m, q), 20), (relative, 20), (macro_region, 25)])
        strict_trend = _weighted([(rank["ema_gap_pct"][key], 1), (rank["ema_4w_pct"][key], 1)])
        phase = directed = None
        if row.get("hilbert_verified") is True and (_finite(row, "confirmed_weeks", 104) is not None):
            phase_name = row.get("phase")
            phase = PHASES.get(phase_name) if isinstance(phase_name, str) else None
            amp, angle = _finite(row, "amplitude_percentile", 0, 100), _finite(row, "angle_deg")
            if amp is not None and angle is not None:
                directed = 50 - amp * math.sin(math.radians(angle)) / 2
        strict = _weighted([(strict_trend, 30), (phase, 25), (directed, 15), (relative, 15), (macro_region, 15)])
        result[key] = {"strict": strict, "alternative": alternative, "macro": macro_region, "relative": relative}
    method = next((k for k in ("strict", "alternative") if all(v[k] is not None for v in result.values())), None)
    ranks = _rank({k: v[method] for k, v in result.items()}) if method else dict.fromkeys(result)
    for key in result:
        result[key]["rank_points"] = ranks[key]
    vix = payload.get("macro", {}).get("VIX", {})
    vix_value = _finite(vix, "value", 0) if _validate_source(vix, "^VIX", cutoff) and vix.get("unit") == "pt" else None
    return {
        "status": "比較のみ" if method else "要確認：4地域同一方式の比較不可",
        "method": method,
        "cutoff": cutoff.isoformat(),
        "regions": result,
        "vix_alert": "要確認" if vix_value is None else "警戒" if vix_value > 28 else "不成立",
    }


def load_weekly(root: Path, run_date: date) -> dict[str, Any]:
    try:
        payload = json.loads((root / "weekly.json").read_text(encoding="utf-8-sig"))
        cutoff = date.fromisoformat(payload["cutoff"])
        if payload["slot"] != run_date.isoformat() or (run_date - cutoff).days not in {1, 2, 3, 4}:
            raise ValueError("stale")
        return score_snapshot(payload, cutoff)
    except (OSError, KeyError, TypeError, AttributeError, ValueError):
        return {"status": "要確認：この枠の比較データなし", "regions": {}}
