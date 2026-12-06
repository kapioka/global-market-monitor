from __future__ import annotations

import json
from copy import deepcopy
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from project.daily_fund_diagnostic import evaluate, load_and_record
from project.muse_report_diagnostics import build_series_evidence, daily_html, series_evidence_html


def obs(value: float, state: str = "confirmed") -> dict:
    return {
        "value": value,
        "status": state,
        "symbol": "DEMO",
        "source": "https://example.com/demo",
        "unit": "JPY",
        "basis": "nav",
        "as_of": "2026-01-02",
        "expected_session": "2026-01-02",
    }


def leaf(metric: str = "demo") -> dict:
    return {"label": metric, "metric": metric, "threshold": 99, "op": "le", "symbol": "DEMO", "basis": "nav", "unit": "JPY"}


def payload() -> dict:
    return {"slot": "2026-01-04", "cutoff": "2026-01-03", "metrics": {"demo": obs(99), "other": obs(100)}}


def run(rule: dict, inputs: dict | None = None, ledger: dict | None = None) -> dict:
    profile = {"stages": [{"id": "a", "label": "Demo", "rule": rule}]}
    return evaluate(
        profile, payload() if inputs is None else inputs, {"a": {"verified": True, "status": "unbought"}} if ledger is None else ledger
    )["stages"][0]


@pytest.mark.parametrize(("group", "expected"), [("all", "未達"), ("any", "成立")])
def test_and_or_and_exact_boundary(group: str, expected: str) -> None:
    result = run({group: [leaf(), leaf("other")]})
    assert result["state"] == expected
    assert result["condition"]["conditions"][0]["distance"] == "0"


def test_unknown_and_known_alternative() -> None:
    assert run({"any": [leaf("other"), leaf("missing")]})["state"] == "要確認"
    assert run({"any": [leaf(), leaf("missing")]})["state"] == "成立"
    assert run({"all": [leaf(), leaf("missing")]})["state"] == "要確認"
    assert run({"all": [leaf("other"), leaf("missing")]})["state"] == "要確認（条件データ）"


@pytest.mark.parametrize(
    ("ledger", "expected"),
    [
        ({}, "要確認（台帳）"),
        ({"a": {"status": "unbought", "verified": False}}, "要確認（台帳）"),
        ({"a": {"status": "filled", "verified": True}}, "約定済み・対象外"),
        ({"a": {"status": "ordered", "verified": True}}, "注文済み・対象外"),
    ],
)
def test_ledger_guard(ledger: dict, expected: str) -> None:
    assert run(leaf(), ledger=ledger)["state"] == expected


def test_nontrading_cutoff_and_missing() -> None:
    x = payload()
    assert run(leaf(), x)["state"] == "成立"  # Saturday cutoff with previous verified Friday.
    x["metrics"]["demo"]["expected_session"] = "2026-01-03"
    assert run(leaf(), x)["state"] == "要確認"
    x["metrics"]["demo"] = obs(99, "missing")
    assert run(leaf(), x)["state"] == "要確認"


def test_window_requires_every_session_and_decimal_boundary() -> None:
    x = payload()
    x["metrics"]["demo"].update(
        history={"2026-01-01": "110", "2026-01-02": "99"}, sessions=["2026-01-01", "2026-01-02"], calendar_verified=True
    )
    rule = dict(leaf(), transform="drawdown", input_unit="JPY", threshold=10, op="ge", unit="%", sessions=2)
    assert run(rule, x)["condition"]["value"] == "10"
    del x["metrics"]["demo"]["history"]["2026-01-01"]
    assert run(rule, x)["state"] == "要確認"


def test_contract_price_requires_confirmed_fill() -> None:
    rule = dict(leaf(), transform="contract_drawdown", input_unit="JPY", unit="%", threshold=10, op="ge", reference_stage="prior")
    ledger = {"a": {"status": "unbought", "verified": True}, "prior": {"status": "ordered", "verified": True, "execution_nav": 110}}
    assert run(rule, ledger=ledger)["state"] == "要確認"
    ledger["prior"]["status"] = "filled"
    assert run(rule, ledger=ledger)["state"] == "成立"


def test_slot_replay_never_overwrites_and_ledger_can_only_suppress(tmp_path: Path) -> None:
    def save(name: str, value: dict) -> None:
        (tmp_path / f"{name}.json").write_text(json.dumps(value), encoding="utf-8")

    x = payload()
    save("profile", {"stages": [{"id": "a", "label": "Demo", "rule": leaf()}]})
    save("observations", x)
    save("ledger", {"a": {"status": "unbought", "verified": True}})
    slot = date(2026, 1, 4)
    first = load_and_record(tmp_path, slot)
    assert first["stages"][0]["state"] == "成立"
    x["metrics"]["demo"]["value"] = 130
    save("observations", x)
    assert load_and_record(tmp_path, slot) == first
    save("ledger", {"a": {"status": "filled", "verified": True}})
    skipped = load_and_record(tmp_path, slot)
    assert skipped["stages"][0]["state"] == "約定済み・対象外"
    assert "約定済み・対象外" in daily_html(skipped)
    assert load_and_record(tmp_path, date(2026, 1, 5))["status"] == "stale_slot"


def test_lineage_separates_index_etf_dates_and_missing() -> None:
    df = pd.DataFrame({"^VIX": [25, None], "SPY": [None, 100]}, index=pd.to_datetime(["2026-01-01", "2026-01-02"]))
    logs: list[dict[str, Any]] = [
        {"requested_ticker": "^VIX", "used_ticker": "VIXY", "status": "proxy_fallback", "provider": "yfinance"},
        {"requested_ticker": "SPY", "used_ticker": "SPY", "status": "ok", "provider": "yfinance"},
        {"requested_ticker": "VEA", "used_ticker": None, "provider": "none"},
    ]
    rows = build_series_evidence(df, logs)
    assert rows[0]["as_of"] == "2026-01-01"
    assert rows[0]["symbol"] == "VIXY"
    assert rows[1]["basis"] == "yfinance auto_adjust=True"
    assert rows[2]["status"] == "欠測"
    doc = series_evidence_html(deepcopy(rows))
    assert "表示指数" in doc and "Muse計算用" in doc and "FEZ" in doc
