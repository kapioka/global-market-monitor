"""Local opt-in fund monitoring, isolated from the official decision engine."""

from __future__ import annotations

import json
import sqlite3
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

PASS, FAIL, UNKNOWN = "成立", "未達", "要確認"
EXCLUDED = {"ordered", "filled", "skipped"}
OPERATORS = {"ge", "le", "gt", "lt", "eq"}


def _number(value: Any) -> Decimal:
    n = Decimal(str(value))
    if not n.is_finite():
        raise InvalidOperation
    return n


def _date(value: Any) -> date:
    if not isinstance(value, str):
        raise ValueError("date required")
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError("YYYY-MM-DD required")
    return day


def _read_metric(item: dict[str, Any], cutoff: date) -> tuple[Decimal, str]:
    actual, expected = _date(item["as_of"]), _date(item["expected_session"])
    if actual != expected or actual > cutoff or item["status"] != "confirmed":
        raise ValueError("missing, stale, provisional, or after cutoff")
    source = str(item["source"])
    if not source.startswith("https://") or not item.get("unit") or not item.get("basis") or not item.get("symbol"):
        raise ValueError("incomplete provenance")
    if item.get("proxy") is True and item.get("proxy_allowed") is not True:
        raise ValueError("unapproved substitute")
    return _number(item["value"]), " / ".join(str(item[k]) for k in ("as_of", "symbol", "unit", "basis", "source"))


def _value(rule: dict[str, Any], metrics: dict[str, Any], cutoff: date) -> tuple[Decimal, str]:
    item = metrics[rule["metric"]]
    value, evidence = _read_metric(item, cutoff)
    if rule.get("unit") != item["unit"]:
        raise ValueError("incompatible unit")
    if rule.get("symbol") is not None and rule["symbol"] != item["symbol"]:
        if item.get("proxy") is not True or item["symbol"] not in rule.get("allowed_symbols", []):
            raise ValueError("incompatible series")
    if rule.get("basis") is not None and rule["basis"] != item["basis"]:
        raise ValueError("incompatible price basis")
    return value, evidence


def _series_values(item: dict[str, Any], cutoff: date, count: int) -> tuple[list[Decimal], str]:
    latest, evidence = _read_metric(item, cutoff)
    if item.get("calendar_verified") is not True or count < 2:
        raise ValueError("unverified session calendar")
    days = [_date(x) for x in item["sessions"]]
    if days != sorted(set(days)) or not days or days[-1] != _date(item["as_of"]) or len(days) < count:
        raise ValueError("incomplete sessions")
    values = [_number(item["history"][x.isoformat()]) for x in days[-count:]]
    if latest != values[-1]:
        raise ValueError("latest value disagrees")
    return values, evidence


def _derived_value(rule: dict[str, Any], metrics: dict[str, Any], cutoff: date, ledger: dict[str, Any]) -> tuple[Decimal, str]:
    transform = rule.get("transform")
    if not transform:
        return _value(rule, metrics, cutoff)
    item = metrics[rule["metric"]]
    # Validate the source series against its own unit before returning a ratio or session count.
    _, evidence = _value({**rule, "unit": rule["input_unit"]}, metrics, cutoff)
    latest = _number(item["value"])
    if transform == "contract_drawdown":
        entry = ledger[rule["reference_stage"]]
        if entry.get("status") != "filled" or entry.get("verified") is not True:
            raise ValueError("unverified execution")
        basis = _number(entry["execution_nav"])
        if basis <= 0:
            raise ValueError("invalid execution NAV")
        return (basis - latest) * 100 / basis, evidence + " / 照合済み実約定NAV基準"
    period = int(rule.get("sessions", 20))
    count = period + 1 if transform == "change" else period
    if transform == "no_new_low":
        count = int(rule["lookback"])
    values, evidence = _series_values(item, cutoff, count)
    if min(values) <= 0:
        raise ValueError("nonpositive series basis")
    if transform == "drawdown":
        high = max(values)
        return (high - latest) * 100 / high, evidence + f" / {period}営業日高値 {high}"
    if transform == "change":
        return (latest - values[0]) * 100 / values[0], evidence + f" / {period}営業日前比"
    if transform == "previous":
        return values[-2], evidence + " / 前営業日"
    if transform == "no_new_low":
        trigger = _number(rule["trigger_pct"])
        if item.get("episode_history_verified") is not True or not period < count:
            raise ValueError("unverified episode window")
        if (max(values[:period]) - values[period - 1]) * 100 / max(values[:period]) >= trigger:
            raise ValueError("left-censored drawdown episode")
        low, days = None, 0
        for i in range(period, len(values)):
            high = max(values[i - period + 1 : i + 1])
            if (high - values[i]) * 100 / high < trigger:
                low, days = None, 0
            elif low is None or values[i] < low:
                low, days = values[i], 0
            else:
                days += 1
        return Decimal(days), evidence + f" / {count}営業日を照合"
    raise ValueError("unknown transform")


def _evaluate(rule: dict[str, Any], metrics: dict[str, Any], cutoff: date, ledger: dict[str, Any]) -> dict[str, Any]:
    label = str(rule.get("label") or rule.get("metric") or "条件")
    if "all" in rule or "any" in rule:
        mode = "all" if "all" in rule else "any"
        children = [_evaluate(x, metrics, cutoff, ledger) for x in rule[mode]]
        states = [x["state"] for x in children]
        if not states or ("all" in rule and "any" in rule):
            state = UNKNOWN
        elif mode == "all":
            state = FAIL if FAIL in states else UNKNOWN if UNKNOWN in states else PASS
        else:
            state = PASS if PASS in states else UNKNOWN if UNKNOWN in states else FAIL
        return {"label": label, "state": state, "mode": mode, "conditions": children}
    try:
        value, evidence = _derived_value(rule, metrics, cutoff, ledger)
        threshold = _number(rule["threshold"])
        op = rule["op"]
        if op not in OPERATORS:
            raise ValueError("operator")
        met = {
            "ge": value >= threshold,
            "le": value <= threshold,
            "gt": value > threshold,
            "lt": value < threshold,
            "eq": value == threshold,
        }[op]
        gap = Decimal(0) if met else abs(threshold - value)
        extra: dict[str, Any] = {}
        if rule.get("transform") == "contract_drawdown":
            base = _number(ledger[rule["reference_stage"]]["execution_nav"])
            nav = _number(metrics[rule["metric"]]["value"])
            trigger = base * (1 - threshold / 100)
            extra = {"trigger_price": str(trigger), "price_gap": str(max(Decimal(0), nav - trigger)), "price_unit": rule["input_unit"]}
            if nav > 0:
                extra["distance_current_pct"] = str(max(Decimal(0), (nav - trigger) * 100 / nav).quantize(Decimal("0.0001")))
        elif rule.get("transform") == "drawdown":
            nav = _number(metrics[rule["metric"]]["value"])
            history, _ = _series_values(metrics[rule["metric"]], cutoff, int(rule.get("sessions", 20)))
            trigger = max(history) * (1 - threshold / 100)
            extra = {"trigger_price": str(trigger), "price_gap": str(max(Decimal(0), nav - trigger)), "price_unit": rule["input_unit"]}
        return {
            **extra,
            "label": label,
            "state": PASS if met else FAIL,
            "value": str(value),
            "threshold": str(threshold),
            "operator": op,
            "distance": str(gap),
            "unit": rule["unit"],
            "evidence": evidence,
        }
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return {"label": label, "state": UNKNOWN, "evidence": "未取得・未確定・日付または出典不一致"}


def evaluate(profile: dict[str, Any], inputs: dict[str, Any], ledger: dict[str, Any]) -> dict[str, Any]:
    slot, cutoff = _date(inputs["slot"]), _date(inputs["cutoff"])
    if cutoff >= slot or (slot - cutoff).days > 4:
        raise ValueError("cutoff outside slot")
    stages = profile["stages"]
    if len({row["id"] for row in stages}) != len(stages):
        raise ValueError("duplicate stage")
    metrics = inputs["metrics"]
    if not isinstance(metrics, dict) or not isinstance(ledger, dict):
        raise ValueError("mapping required")
    results = []
    for row in stages:
        stage = row["id"]
        condition = _evaluate(row["rule"], metrics, cutoff, ledger)
        entry = ledger.get(stage) or {}
        ledger_state = entry.get("status") if isinstance(entry, dict) and entry.get("verified") is True else None
        # Even when three-valued Boolean logic establishes a result, unresolved evidence suppresses a candidate
        # unless a complete OR alternative is known true. An explicit market gate is never bypassed.
        market_gate = _evaluate(row["market_gate"], metrics, cutoff, ledger) if "market_gate" in row else None
        if row.get("monitor_only") is True:
            state = condition["state"] + "（監視のみ）"
        elif ledger_state in EXCLUDED:
            state = {"ordered": "注文済み・対象外", "filled": "約定済み・対象外", "skipped": "見送り・対象外"}[ledger_state]
        elif ledger_state != "unbought":
            state = "要確認（台帳）"
        elif market_gate and market_gate["state"] == UNKNOWN:
            state = "要確認（市場警戒）"
        elif condition["state"] == PASS and market_gate and market_gate["state"] == FAIL:
            state = "条件成立・市場警戒で保留"
        elif condition["state"] == FAIL and _has_unknown(condition):
            state = "要確認（条件データ）"
        else:
            state = condition["state"]
        results.append({"label": row["label"], "state": state, "condition": condition, "market_gate": market_gate})
    return {
        "status": "evaluated",
        "slot": slot.isoformat(),
        "cutoff": cutoff.isoformat(),
        "policy": "diagnostic_only_not_promoted",
        "profile_version": str(profile.get("version") or "local-unversioned"),
        "stages": results,
    }


def _has_unknown(row: dict[str, Any]) -> bool:
    return str(row["state"]) == UNKNOWN or any(_has_unknown(x) for x in row.get("conditions", []))


def load_and_record(root: Path, run_date: date) -> dict[str, Any]:
    """No fetch or ledger write. A row is immutable once written for the JST slot."""
    if not (root / "profile.json").is_file():
        return {"status": "not_configured", "stages": []}
    try:
        profile = json.loads((root / "profile.json").read_text(encoding="utf-8-sig"))
        inputs = json.loads((root / "observations.json").read_text(encoding="utf-8-sig"))
        if _date(inputs["slot"]) != run_date:
            return {"status": "stale_slot", "stages": []}
        ledger_path = root / "ledger.json"
        ledger = json.loads(ledger_path.read_text(encoding="utf-8-sig")) if ledger_path.is_file() else {}
        result = evaluate(profile, inputs, ledger)
        with sqlite3.connect(root / "evaluations.sqlite3") as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS runs (slot TEXT PRIMARY KEY, payload TEXT NOT NULL)")
            conn.execute(
                "INSERT OR IGNORE INTO runs VALUES (?, ?)", (result["slot"], json.dumps(result, ensure_ascii=False, allow_nan=False))
            )
            row = conn.execute("SELECT payload FROM runs WHERE slot = ?", (result["slot"],)).fetchone()
            if row is None:
                raise ValueError("readback missing")
            saved = json.loads(row[0])
            if [x["label"] for x in result["stages"]] != [x["label"] for x in saved["stages"]]:
                return {"status": "check_inputs", "stages": []}
            for current, previous in zip(result["stages"], saved["stages"], strict=True):
                if "対象外" in current["state"] or current["state"] == "要確認（台帳）":
                    previous["state"] = current["state"]
            return saved
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, AttributeError, InvalidOperation):
        return {"status": "check_inputs", "stages": []}
