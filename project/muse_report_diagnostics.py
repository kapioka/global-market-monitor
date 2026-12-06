"""Display-only lineage and comparison to the Muse input contract."""

from __future__ import annotations

from html import escape
from typing import Any

import pandas as pd

# Display label, contractual computation symbol, current PC key. They are not interchangeable.
MUSE_SERIES = (
    ("S&P 500", "SPY", "SPY"),
    ("EURO STOXX 50", "FEZ", "VEA"),
    ("TOPIX", "1306.T", "1306.T"),
    ("MSCI Emerging Markets", "EEM", "VWO"),
    ("VIX", "^VIX", "^VIX"),
    ("米10年国債利回り", "DGS10", "^TNX"),
    ("DXY", "DX-Y.NYB", "DX-Y.NYB"),
    ("HYG", "HYG", "HYG"),
    ("XAU/USD", "GLD", "GC=F"),
    ("WTI", "USO", "CL=F"),
)
JPY = {"1306.T", "1321.T", "2510.T", "1343.T", "1540.T"}
USD_ETF = set(
    "ACWI VT SPY VOO IVV VEA IEFA VWO IEMG EWJ XLK XLF XLE XLV XLY XLP XLI XLB XLU XLRE VFH VDE VHT VCR VDC VIS VAW VPU GLD IAU AGG BND TIP SCHP VNQ REET HYG LQD VIXY USO BNO UUP WEAT CORN SOXX FEZ EEM".split()
)
METADATA = {
    "^VIX": ("指数ポイント", "指数水準"),
    "^MOVE": ("指数ポイント", "指数水準"),
    "^SOX": ("指数ポイント", "指数水準"),
    "^TOPX": ("指数ポイント", "指数水準"),
    "DX-Y.NYB": ("指数ポイント", "指数水準"),
    "^TNX": ("%", "利回り水準"),
    "USDJPY=X": ("JPY/USD", "為替レート"),
    "JPY=X": ("JPY/USD", "為替レート"),
    "EURJPY=X": ("JPY/EUR", "為替レート"),
    "CL=F": ("USD/バレル", "連続先物・調整方式未確認"),
    "BZ=F": ("USD/バレル", "連続先物・調整方式未確認"),
    "GC=F": ("USD/トロイオンス", "連続先物・調整方式未確認"),
    "ZW=F": ("USセント/ブッシェル", "連続先物・調整方式未確認"),
    "ZC=F": ("USセント/ブッシェル", "連続先物・調整方式未確認"),
    "FRED:MORTGAGE30US": ("%", "金利水準"),
    "MORTGAGE30US": ("%", "金利水準"),
}


def build_series_evidence(prices: pd.DataFrame, acquisition: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for entry in acquisition:
        requested, used, provider = (entry.get(k) for k in ("requested_ticker", "used_ticker", "provider"))
        alternatives = entry.get("alternatives") or []
        series = prices[requested].dropna() if requested in prices else None
        date = pd.Timestamp(series.index[-1]).date().isoformat() if series is not None and not series.empty else None
        unit, basis = METADATA.get(str(used), ("未確認", "未確認"))
        if used in JPY | USD_ETF:
            unit = "JPY/口" if used in JPY else "USD/口"
            basis = "yfinance auto_adjust=True" if provider == "yfinance" else "未確認"
        if not date or provider in {"synthetic_sample", "none", None}:
            basis = "市場価格ではない" if provider == "synthetic_sample" else "未確認"
        status = (
            "欠測"
            if not date
            else (
                "サンプル・確定値ではない"
                if provider == "synthetic_sample"
                else "代替取得・確定照合なし" if entry.get("status") == "proxy_fallback" else "取得済・終値の確定照合なし"
            )
        )
        rows.append(
            {
                "requested": requested,
                "symbol": used,
                "provider": provider,
                "as_of": date,
                "unit": unit,
                "basis": basis,
                "status": status,
                "alternatives": list(alternatives),
            }
        )
    return rows


def series_evidence_html(rows: list[dict[str, Any]]) -> str:
    def esc(val: Any) -> str:
        return escape(str(val if val is not None else "—"))

    by_key = {row["requested"]: row for row in rows}

    def table(headers: tuple[str, ...], entries: list[tuple[Any, ...]]) -> str:
        head = "".join(f"<th>{esc(x)}</th>" for x in headers)
        body = "".join("<tr>" + "".join(f"<td>{esc(x)}</td>" for x in row) + "</tr>" for row in entries)
        return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    compared = []
    for display, contract, pc in MUSE_SERIES:
        row = by_key.get(pc, {})
        same = row.get("symbol") == contract
        vix = display == "VIX"
        confirmed = row.get("status") == "取得済・終値の確定照合なし"
        comparison = ("銘柄・単位のみ一致、確定値は未照合" if vix else "銘柄一致、価格基準は要照合") if same and confirmed else "比較不可"
        compared.append((display, contract, pc, row.get("symbol"), row.get("as_of"), comparison))
    details = [
        (r["requested"], r["symbol"], r["provider"], r["as_of"], r["unit"], r["basis"], r["status"], ", ".join(r["alternatives"]) or "なし")
        for r in rows
    ]
    return (
        "<h3>系列の出典・基準日・欠測</h3><p>基準日は取得原系列のラベル日。"
        "週足のラベルを実取引日・確定終値と見なしません。代替欄は現行PCの許可一覧で、Museの承認ではありません。</p>"
        + table(("要求", "実銘柄", "配信元", "基準日", "単位", "価格調整", "状態", "代替可"), details)
        + "<h3>Muse週次：系列の比較</h3><p>価格方式や確定週・端点が一致しない系列は置換しません。"
        "採点結果は同じ基準日の入力が確認できる場合だけ表示します。</p>"
        + table(("表示指数", "Muse計算用", "PC要求", "PC実取得", "PC基準日", "照合"), compared)
    )


def daily_html(diagnostic: dict[str, Any]) -> str:
    status = {"not_configured": "ローカル設定なし", "stale_slot": "この枠の観測が未登録", "check_inputs": "入力または保存を要確認"}.get(
        str(diagnostic.get("status")), "未実行"
    )
    if diagnostic.get("status") != "evaluated":
        return f"<section id='daily-funds'><h2>日次ファンド条件（参考）</h2><p>要確認：{escape(status)}</p></section>"

    def condition(row: dict[str, Any]) -> str:
        label = escape(str(row["label"]))
        state = escape(str(row["state"]))
        if "conditions" in row:
            mode = "すべて成立" if row["mode"] == "all" else "いずれか成立"
            children = "".join(condition(x) for x in row["conditions"])
            return f"<li>{label}（{mode}）：{state}<ul>{children}</ul></li>"
        evidence = escape(str(row.get("evidence") or ""))
        value = ""
        if "value" in row:
            op = {"ge": "以上", "le": "以下", "gt": "超", "lt": "未満", "eq": "と同じ"}[row["operator"]]
            unit = escape(str(row["unit"]))
            value = f" {escape(row['value'])} {unit}（基準 {escape(row['threshold'])} {unit}{op}）"
            if row["state"] == "未達":
                gap_unit = "pt" if unit == "%" else unit
                if "distance_current_pct" in row:
                    value += f" / 最新NAVからあと {escape(row['distance_current_pct'])}%"
                else:
                    value += f" / 基準まで {escape(row['distance'])} {gap_unit}"
            if "trigger_price" in row:
                value += f" / 発動水準 {escape(row['trigger_price'])} {escape(row['price_unit'])}"
                if row["state"] == "未達":
                    value += f" / 価格差 {escape(row['price_gap'])} {escape(row['price_unit'])}"
        return f"<li>{label}：{state}{value}<br><small>{evidence}</small></li>"

    stages = []
    for stage in diagnostic["stages"]:
        body = condition(stage["condition"])
        if stage["market_gate"] is not None:
            body += condition(stage["market_gate"])
        stages.append(f"<details><summary>{escape(stage['label'])}：{escape(stage['state'])}</summary><ul>{body}</ul></details>")
    cutoff = escape(diagnostic["cutoff"])
    return (
        "<section id='daily-funds'><h2>日次ファンド条件（参考）</h2>"
        f"<p>基準日 {cutoff} / 正式判定・既存の候補一覧には影響しません。</p>{''.join(stages)}</section>"
    )


def weekly_html(payload: dict[str, Any]) -> str:
    mode = {"strict": "厳密", "alternative": "代替"}.get(str(payload.get("method")), "順位なし")
    status = escape(str(payload.get("status", "要確認：比較データなし")))
    lines = []
    vix = escape(str(payload.get("vix_alert", "要確認")))
    for region, row in payload.get("regions", {}).items():

        def score(key: str, row: dict[str, Any] = row) -> str:
            v = row.get(key)
            return "要確認" if v is None else f"{v:.2f}"

        lines.append(f"<li>{escape(region)}：厳密 {score('strict')} / 代替 {score('alternative')} / 順位点 {score('rank_points')}</li>")
    return (
        f"<h3>Muse採点（参考・正式判定と独立）</h3><p>{status} / {mode}</p>"
        f"<p>週次VIX（確定値が28超）：{vix}</p><ul>{''.join(lines)}</ul>"
    )
