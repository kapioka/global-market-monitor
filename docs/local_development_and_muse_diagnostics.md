# Local execution and optional Muse diagnostics

The official PC decision keeps the existing feeds, reliability policy, buy-window logic and shadow risk engine. The weekly front page shows state, evidence and the next checks. The supplementary page holds lineage, the display-versus-calculation comparison and optional Muse scores. An adjusted Yahoo ETF close is not a Muse unadjusted price, and a weekly date label is not proof of the actual session date. No series is replaced.

## Windows runtime

Use the existing Windows launcher in the verified source package. A normal Python installation with the locked runtime dependencies is still required. No git checkout, browser profile, cloud credential or development dependency is required on the PC. Install using the Python interpreter that will actually launch the app; the CI contract uses Python 3.11 and the runtime dependencies require Python 3.11.5 or newer. Use a clean runtime folder and keep the old one until a real run and a rollback are checked. The existing app has a source package builder and verifier; a manual GitHub Actions CI run can provide the verified ZIP. Never feed personal config, credentials or output into GitHub Actions. Keep a local backup of every private data file before relocating anything.

The primary cache, generated reports/history, risk state and manual source inputs are runtime data, not duplicates of GitHub source. Local application files are not removed by this change. Developer-only caches can be inventoried and removed separately with the owner's approval. Do not transfer existing diagnostic directories, downloaded raw exports, or tool session directories to the repo.

## Optional local diagnostics

Only normal non-sample reports use these inputs; nothing is added to the official report JSON or sent to any service. Private **HTML** includes diagnostic values and should not be shared. The default directory is `project/.runtime/fund_daily/`, next to the usual cache folder. With a custom cache folder the directory is `.runtime/fund_daily/` beside that folder, not in it. Files are never created by an ordinary sample run. Reports may contain an unavailable panel until inputs are supplied; that is intentional.

- `profile.json`: object with `stages`. A stage has `id`, `label`, `rule`, and optional `market_gate` or `monitor_only: true`. A rule is a leaf, or a labeled `all` / `any` group with a list of child rules. A leaf has `metric`, `op` (ge/le/gt/lt/eq), `threshold`, `unit`, and optionally `symbol`, `basis`, and `allowed_symbols`.
- `observations.json`: object with JST `slot` (YYYY-MM-DD), `cutoff` before that slot, and `metrics`. Each metric declares `value`, `as_of`, `expected_session`, `status`, `symbol`, HTTPS `source`, `basis`, and `unit`. Only `confirmed` observations for their expected session, no later than cutoff, are accepted. Determine the expected session from the official publication calendar, not from dates present in a feed. For a monthly fact use the expected latest release date, not a daily quote date. For a proxy, both observation and rule must permit it; report it as a different symbol.
- `ledger.json`: map from stage ID to an explicitly verified `status` (unbought/ordered/filled/skipped) plus `verified: true`, and `execution_nav` only when confirmed. A missing ledger or stage holds the conclusion at 要確認. Only confirmed fills may serve as an execution price baseline. A later verified order/fill suppresses an already saved diagnostic in the current view without rewriting the stored result.
- Derived metrics (optional): `transform` of drawdown, change, previous, contract_drawdown, or no_new_low. Add the original `input_unit` and `sessions`. Price windows require `history` (date→number), independently verified sorted `sessions`, and `calendar_verified: true`. For contract_drawdown add `reference_stage`; for no_new_low add `lookback`, `trigger_pct` and source input `episode_history_verified: true` (the first threshold episode must not be clipped). Missing observations, calendar gaps, and unknown fills are not replaced or inferred.
- `evaluations.sqlite3`: inserted once per slot, read back on rerun. A different slot is never passed off as today's data. No operation writes back to the ledger, source files or formal policy. If a material correction is needed in the future, preserve the original record before introducing an explicit revision scheme.
- `weekly.json`: optional comparison-only file with the same `slot` and `cutoff`, four exact region rows and five macro rows. Region keys US/EU/JP/EM expect SPY/FEZ/1306.T/EEM, same source fields as above, `basis: "unadjusted_close"`, `endpoints_verified: true`, and percentage fields `week_pct`, `month_pct`, `quarter_pct`, `six_month_pct`, `range_position`. Strict features `ema_gap_pct`, `ema_4w_pct`, `confirmed_weeks`, `hilbert_verified`, `phase`, `amplitude_percentile`, and `angle_deg` are optional inputs from independently verified analysis; the PC does not reconstruct missing Hilbert history. Macro keys VIX/HYG/US10Y/DXY/USO require source facts and `points` in 0/50/100 with a nonempty `reason`. Date, provenance and method never default to verified. Source ingestion and price-to-EMA/Hilbert feature construction are not automatic.

### Fictitious example (copy into a local test folder, not into live data)

```json
{"stages":[{"id":"example-1","label":"架空ファンド","rule":{"all":[{"metric":"demo_nav","label":"架空NAV","op":"le","threshold":900,"unit":"JPY","symbol":"DEMO","basis":"official_nav"}]}}]}
```

```json
{"slot":"2026-01-04","cutoff":"2026-01-03","metrics":{"demo_nav":{"value":900,"as_of":"2026-01-02","expected_session":"2026-01-02","status":"confirmed","symbol":"DEMO","source":"https://example.com/demo","basis":"official_nav","unit":"JPY"}}}
```

Example ledger: `{"example-1":{"status":"unbought","verified":true}}`. The comparison routines are deterministic on supplied inputs; this example is not a buy setting.
To check Windows runtime selection without fetching or writing a report, run run_main.bat --check-python. Set GMM_PYTHON or put the full path to python.exe in the untracked project/.runtime/python-path.txt if the automatic check cannot find the runtime.
