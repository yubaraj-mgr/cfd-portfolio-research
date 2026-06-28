# MT5 headless per-EA reconciliation

Cross-checks every live MQL5 EA against the Python source-of-truth (`portfolio_trades.csv`)
by running each EA in the **MT5 Strategy Tester headless** and comparing the
sizing-independent metrics (trade count, win%, profit factor).

## Why this exists
The Python backtest (`portfolio_backtest_full.py`) is the source of truth. This proves the
**deployed EAs reproduce that logic** in MetaTrader's own engine. Result: see
[`MT5_RECONCILIATION.md`](MT5_RECONCILIATION.md) — **9/13 EAs MATCH/CLOSE on clean data**,
all 21 modules covered; the misses are Dukascopy history-depth or a multi-currency tester
limit, not logic defects.

## Key facts
- **Feed:** Dukascopy demo (the terminal's current login). The Python book is IC `.a` data,
  so this is a *cross-broker* parity check — N/Win%/PF travel; `$`/DD do not.
- **The tester isolates one EA per account** → the shared-$20K *portfolio* is not reproducible
  here. Only per-EA logic parity is testable. (Portfolio-level numbers live in
  `reports/full_backtest_20k/`.)
- **`Report=` in `/config` writes to the MT5 *data folder* root** as UTF-16 `.htm`
  (not the path you pass if absolute — that is silently ignored). `Expert=` is relative to
  `MQL5\Experts\` (no `Experts\` prefix, or it doubles).

## Re-run
1. Close the MT5 terminal (frees the data-folder lock); confirm the desired login.
2. `pwsh run_all.ps1` then `pwsh run_extra.ps1` (each EA: launch → test → report, ~20–190s).
3. `python parse_all.py` → regenerates `MT5_RECONCILIATION.md` + `reconcile.csv`.

For a tick-exact match against the IC `.a` data, log the terminal into **ICMarketsAU-Demo**
and change each `Symbol=` to the `.a` variant before step 2.

## Files
- `MT5_RECONCILIATION.md` — the report (verdict table).
- `reconcile.csv` — machine-readable results.
- `parse_all.py` — parser/reconciler (UTF-16 aware; EA→module map; verdict classifier).
- `run_all.ps1`, `run_extra.ps1` — headless run batches.
- `ini/` — the generated `/config` tester configs.
- `out/` — raw MT5 `.htm` reports + chart PNGs (gitignored; on local disk only).
