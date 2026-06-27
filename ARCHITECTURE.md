# ARCHITECTURE — YUBI Systematic Trading Portfolio

> **Institutional cross-reference (2026-06-27):** `LEAN_INSTITUTIONAL_REVIEW.md` benchmarks this
> architecture against QuantConnect's open-source LEAN engine. Key confirmations: our layered target
> below (data → strategy → portfolio → risk → execution → reporting) **matches LEAN's separation of
> concerns**, and our event-driven shared-equity sim, no-lookahead discipline, and golden-master CI are
> at/above institutional grade. Key gaps to adapt (not migrate): a formal `Insight`-like **signal
> contract** between layers, a composable **risk layer** (circuit-breaker + margin/exposure ceiling),
> **PSR/Deflated-Sharpe** in validation, and backtest↔live **reconciliation**. See `ROADMAP.md` →
> "Institutional Improvement Backlog" for the ROI-ranked list.

---

## 1. CURRENT ARCHITECTURE (as of 2026-06-24)

The current architecture is **flat-file Python scripts** with no formal layering. Everything lives in one or two main folders. This works but does not scale and is hard to test.

### Current folder layout

```
C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\
│
├── portfolio_backtest_full.py       ← MAIN ENGINE (source of truth)
├── portfolio_weekly_monthly.py      ← Weekly/monthly stats
├── generate_report.py               ← PDF report generator (reportlab)
│
├── scan_ustec_all.py                ← USTEC strategy scanner
├── scan_us500_all.py                ← US500 strategy scanner
├── scan_xauusd_all.py               ← XAUUSD strategy scanner
├── scan_usdcad_all.py               ← USDCAD strategy scanner
├── scan_gbpjpy_short_rr.py          ← GBPJPY short scanner
├── scan_rr7.py                      ← Generic RR7 scanner
├── scan_mean_reversion.py           ← Mean reversion scanner
├── scan_scalping.py                 ← Scalping scanner
│
├── test_ustec_combined.py           ← USTEC combined module test
├── test_us500_combined.py           ← US500 combined module test
├── test_xauusd_combined.py          ← XAUUSD combined module test
├── test_usdcad_short.py             ← USDCAD short test
├── run_gbpjpy_short.py              ← GBPJPY short standalone test
│
├── portfolio_trades.csv             ← Output: all trade records
├── portfolio_equity.csv             ← Output: equity curve
├── portfolio_report.txt             ← Output: human-readable stats
├── portfolio_audit_report_2026_06_23.pdf ← Output: PDF audit report
│
├── work/                            ← Research scratch files
│   ├── strategy_lab_h1d1.py         ← Early strategy lab (multi-family scan)
│   ├── short_only_hunt.py           ← Short family hunt
│   ├── short_hunt_4_scan.py         ← Short hunt v4
│   ├── short_hunt_4_scan_fast.py    ← Short hunt v4 fast
│   ├── long_hunt_aud_gbp_scan.py    ← AUDJPY/GBPJPY long hunt
│   ├── verify_jpy_portfolio_counts.py
│   ├── generate_jpy_cfd_10k_report.py
│   ├── run_btc_stacked_summary.py
│   ├── btc_short_hunt.py
│   ├── btc_short_hunt_fast.py
│   ├── verify_btc_long_short_combined.py
│   ├── generate_btc_long_short_report.py
│   ├── generate_btc_jpy_shared_account_report.py
│   ├── generate_all_unique_strategies_shared_account_report.py
│   ├── create_strategy_project_reference_pdf.py
│   ├── generate_walk_forward_validation_report.py
│   ├── calc_margin_requirement.py
│   ├── funded_challenge_check.py
│   ├── rr_sweep_all_unique_portfolio.py
│   ├── generate_nonfilter_7r_institutional_report.py
│   ├── run_jpy_3pair_no_filter_7r_real_cost.py
│   ├── run_jpy_3pair_no_filter_7r_real_cost_no_block.py
│   ├── candles/BTC/                 ← BTC OHLCV CSVs
│   └── strategy_lab/                ← Scan output CSVs
│
└── outputs/                         ← OLD EA versions (superseded by MT5 folder)
    ├── USTEC_H1D1_EMA20_Reclaim_EA.mq5   ← May be outdated
    ├── US500_H1D1_PDL_Sweep_EA.mq5
    ├── ...

C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\...\MQL5\
├── Experts\                         ← LIVE EA files (source of truth for MQL5)
│   ├── JPY_ThreePair_LongShort_Portfolio_EA.mq5
│   ├── BTC_H1_D1_Stacked_Portfolio_EA.mq5
│   ├── USTEC_H1D1_EMA20_Reclaim_EA.mq5
│   ├── US500_H1D1_PDL_Sweep_EA.mq5
│   ├── XAUUSD_H1D1_Inside_Breakout_EA.mq5
│   ├── EURUSD_FailedNR7_Short_EA.mq5
│   ├── AUDJPY_H1D1_LongShort_Combined_EA.mq5    ← Not deployed on VPS
│   ├── GBPJPY_H1H4_LongShort_Combined_EA.mq5   ← Not deployed on VPS
│   └── USDJPY_H1D1_LongShort_Combined_EA.mq5   ← Not deployed on VPS
│
├── Scripts\
│   └── Setup_Strategy_Charts_For_VPS.mq5        ← VPS deployment script
│
├── Files\
│   ├── CandleExports_2018\          ← Main candle data (H1, H4, Daily from 2018)
│   └── ShortHunt_6\                 ← Extended candle data for secondary assets
│
└── Profiles\Templates\              ← MT5 chart templates (binary .tpl files)
    ├── EURUSD_FailedNR7_Short_EA.tpl
    ├── BTC_H1_D1_Stacked_Portfolio_EA.tpl
    ├── JPY_ThreePair_LongShort_Portfolio_EA.tpl
    ├── US500_H1D1_PDL_Sweep_EA.tpl
    ├── USTEC_H1D1_EMA20_Reclaim_EA.tpl
    └── XAUUSD_H1D1_Inside_Breakout_EA.tpl

C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\Common\Files\
├── portfolio_risk_percent.txt       ← Global risk override (read by all EAs)
├── strategy_historical_spread_summary_fast.csv  ← Live spread data
└── ... (other spread/cost files)
```

### How current modules interact

```
CSV files on disk
      ↓
_read_csv() / load_h1() / load_d1() / load_h4()
      ↓
prep_h1() / prep_d1() / prep_h4()    ← adds indicators
      ↓
merge_d1_to_h1() / merge_h4_to_h1() ← aligns timeframes
      ↓
signal functions (audjpy_long, build_ustec_trades, etc.)
      ↓
sim() × N modules                    ← produces list[dict] trades
      ↓
apply_costs()                        ← adds cost_R, r_net
      ↓
portfolio_equity()                   ← event-driven equity simulation
      ↓
compute_stats()                      ← headline metrics
      ↓
CSV outputs + TXT report + PDF
```

---

## 2. TARGET ARCHITECTURE

```
┌─────────────────────────────────────────────────────────┐
│                    DATA LAYER                           │
│  Abstracts: CSV, Parquet, Databento, MT5 Python API    │
│  Output: standardized OHLCV DataFrame                  │
└────────────────────┬────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────┐
│                  STRATEGY LAYER                         │
│  Pure signal functions: given DataFrame → signal Series │
│  No data source knowledge. No execution knowledge.      │
│  Modules: EMA20_Reclaim, NR7_Short, InsideBreakout...  │
└────────────────────┬────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────┐
│                 PORTFOLIO LAYER                         │
│  Combines signals from all modules + all assets        │
│  Tracks shared equity, shared drawdown                 │
│  Manages concurrent position simulation                │
└────────────────────┬────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────┐
│                   RISK LAYER                            │
│  Position sizing (LotByRisk / risk%)                   │
│  Max open trades, daily loss limit (future)            │
│  Margin monitoring (future)                            │
└────────────────────┬────────────────────────────────────┘
                     │
           ┌─────────┴──────────┐
           │                    │
┌──────────▼──────┐   ┌────────▼────────────────────────┐
│  BACKTEST       │   │    EXECUTION LAYER               │
│  SIMULATOR      │   │  MT5 Python → order_send()       │
│  (offline)      │   │  or file bridge to MQL5 EA       │
└──────────┬──────┘   └────────┬────────────────────────┘
           │                    │
           └──────────┬─────────┘
                      │
┌─────────────────────▼───────────────────────────────────┐
│                 REPORTING LAYER                          │
│  Trade logs, equity curves, yearly tables, PDF reports  │
│  Alert system (Telegram/email) — future                 │
└─────────────────────────────────────────────────────────┘
```

### Target folder structure

```
project_root/
├── config.py               ← All paths, broker constants, symbol lists
├── requirements.txt        ← Python dependencies
│
├── src/
│   ├── data/
│   │   ├── __init__.py
│   │   ├── loader.py       ← DataLoader class: CSV, Parquet, MT5, Databento
│   │   ├── indicators.py   ← EMA, ATR, ATR_rank, slope, HH, LL, NR7
│   │   └── merge.py        ← D1-to-H1, H4-to-H1 alignment
│   │
│   ├── strategy/
│   │   ├── __init__.py
│   │   ├── base.py         ← BaseStrategy class / signal interface
│   │   ├── ema_reclaim.py  ← EMA20/50 Reclaim family
│   │   ├── nr7.py          ← NR7 Short / Failed NR7 family
│   │   ├── inside_day.py   ← Inside Day Breakout family
│   │   ├── pdl_sweep.py    ← PDL Sweep family
│   │   ├── momentum.py     ← Momentum breakout family
│   │   └── registry.py     ← Strategy registry (name → function)
│   │
│   ├── portfolio/
│   │   ├── __init__.py
│   │   ├── simulator.py    ← sim() function (bar-by-bar)
│   │   ├── engine.py       ← portfolio_equity() event-driven accounting
│   │   ├── costs.py        ← cost_in_r(), broker constants
│   │   └── stats.py        ← compute_stats(), max_dd_r()
│   │
│   ├── risk/
│   │   ├── __init__.py
│   │   └── sizing.py       ← lot_by_risk(), risk_pct per module
│   │
│   ├── execution/
│   │   ├── __init__.py
│   │   ├── mt5_bridge.py   ← MT5 Python API connection (planned)
│   │   └── file_bridge.py  ← File-based signal bridge (planned)
│   │
│   └── reporting/
│       ├── __init__.py
│       ├── pdf_report.py   ← ReportLab PDF generation
│       ├── csv_export.py   ← Trade/equity CSV writers
│       └── console.py      ← Print report to console
│
├── scripts/
│   ├── run_backtest.py         ← Entry point: full portfolio backtest
│   ├── run_scanner.py          ← Entry point: strategy family scan
│   ├── run_report.py           ← Entry point: generate PDF
│   └── run_live.py             ← Entry point: live trading (planned)
│
├── tests/
│   ├── test_sim.py             ← Unit tests for sim()
│   ├── test_equity.py          ← Unit tests for portfolio_equity()
│   ├── test_merge.py           ← Unit tests for D1/H4 merge
│   ├── test_indicators.py      ← Unit tests for EMA, ATR, NR7
│   ├── test_signals.py         ← Toy-data signal tests
│   └── test_costs.py           ← Unit tests for cost model
│
├── data/
│   └── (symlinks or copies of CSV/Parquet data)
│
└── reports/
    └── (generated PDF, CSV outputs)
```

---

## 3. DATA FLOW

```
RAW DATA (MT5 CSV / Parquet / Databento)
         │
         ▼
   DataLoader.load(symbol, timeframe)
   → Returns: pd.DataFrame with columns [dt, open, high, low, close]
         │
         ▼
   indicators.add_h1_features(df)
   indicators.add_d1_features(df)
   indicators.add_h4_features(df)
   → Adds: atr14, ema20, ema50, ema200, slope50, slope200,
            hh12, ll12, atr_rank200, atr_rank100, nr7, ...
         │
         ▼
   merge.d1_to_h1(h1_df, d1_df)
   merge.h4_to_h1(h1_df, h4_df)
   → Returns: single H1 DataFrame with D1 and H4 context columns
         │
         ▼
   strategy_module.signal(df)
   → Returns: pd.Series(bool) — True on signal bars
         │
         ▼  [× N modules × M assets]
   portfolio.sim(df, signal, side, stop_fn, rr, max_hold, ...)
   → Returns: list[dict] — raw trade records (r_gross, no costs)
         │
         ▼
   portfolio.apply_costs(trades, symbol)
   → Adds: cost_r, r_net per trade
         │
         ▼
   portfolio.engine.portfolio_equity(trades_df, initial, risk_pct)
   → Returns: equity_df with exit_dt, equity, pnl per closed trade
         │
         ▼
   portfolio.stats.compute_stats(trades_df, equity_df, initial)
   → Returns: dict of headline metrics
         │
         ▼
   reporting.pdf_report / csv_export / console
   → Writes: portfolio_trades.csv, portfolio_equity.csv,
             portfolio_report.txt, portfolio_audit.pdf
```

---

## 4. MODULE RESPONSIBILITIES

### `portfolio_backtest_full.py` (current monolith)

**Purpose:** The canonical full portfolio backtest — loads all data, runs all modules, produces all outputs.

**Inputs:**
- CSV files in `CandleExports_2018`, `ShortHunt_6`, and `work/candles/BTC`
- Hardcoded broker cost constants

**Outputs:**
- `portfolio_trades.csv` — raw trade list
- `portfolio_equity.csv` — equity curve
- `portfolio_report.txt` — text report

**Dependencies:** numpy, pandas

**Status:** STABLE. Do not refactor without explicit approval.

**Experimental vs stable:** Stable. Every line is tested against known output.

---

### `sim()` function (inside `portfolio_backtest_full.py`)

**Purpose:** Bar-by-bar trade simulator for one strategy module on one asset.

**Inputs:**
- `h`: H1 DataFrame (with indicator columns)
- `signal`: bool Series (True = signal fired on closed bar i-1)
- `side`: +1 long / -1 short
- `stop_fn`: callable(closed_bar_row) → stop distance in price units
- `target_r`: TP as multiple of stop
- `max_hold`: maximum H1 bars to hold (0 = unlimited)
- `symbol`, `module`: labels
- `one_per_day`: gate to max 1 entry per calendar day
- `allow_overlap`: if False, only 1 open position per module at a time

**Outputs:** `list[dict]` — one dict per closed trade with all trade data

**Critical behavior:**
- `signal.iloc[i-1]` generates signal; `h.iloc[i]["open"]` is entry price
- Same-bar SL+TP resolution: SL always wins
- Positions forced-closed at end of data with `reason="END"`

---

### `portfolio_equity()` function

**Purpose:** Event-driven compound equity simulation for concurrent positions.

**Critical behavior:**
- Builds (timestamp, event_type, trade_idx) tuple list for all entries and exits
- Sorts by (timestamp, exit_before_entry) — exits sort before entries at same timestamp
- Equity at entry is recorded for each trade and frozen until exit
- pnl = equity_at_entry × risk_pct/100 × r_net
- Risk_pct comes from `risk_pct` column on trade (if present) else default arg

**Why exit-before-entry at same timestamp matters:** If a trade closes and a new one opens at the same timestamp, the new one should use the updated equity (after the close). If entries sorted before exits, the new trade would use stale equity.

---

### `generate_report.py`

**Purpose:** Generates the PDF audit report from hardcoded backtest results.

**Inputs:** None (all data is hardcoded from the last backtest run)

**Outputs:** `portfolio_audit_report_2026_06_23.pdf` (project root + Desktop copy)

**Dependencies:** reportlab

**Status:** STABLE. Do not modify the hardcoded numbers without rerunning the backtest.

**Note:** This is a manually maintained document — numbers are not auto-generated from CSVs. This is a known gap: the PDF should eventually be generated automatically from `portfolio_trades.csv`.

**UPDATE 2026-06-27:** `portfolio_report_auto.py` now auto-generates a full analytics report (`outputs/portfolio_analytics.md` + `portfolio_metrics.csv`) entirely from `portfolio_trades.csv` + `portfolio_equity.csv` — never hardcoded — adding LEAN-grade metrics (PSR, monthly-R table, drawdown depth+duration, rolling Sharpe, per-module attribution). The reportlab PDF here is still hardcoded; feeding it from `portfolio_metrics.csv` is the trivial remainder of ROADMAP Step 10. See `LEAN_INSTITUTIONAL_REVIEW.md`.

---

### `scan_*.py` files

**Purpose:** Search for the best strategy from a family (e.g., all EMA-based strategies on USTEC) across multiple RR values. Produce ranked CSV output.

**Pattern:**
```python
# Load data
# For each (strategy_type, rr_value, filter_combo):
#   Generate signals
#   sim() → list[dict]
#   Compute IS and OOS stats
#   Append row to results
# Sort by OOS PF
# Save to CSV
```

**Outputs:** `*_scan.csv` files in `work/strategy_lab/`

**Status:** EXPERIMENTAL. These are one-time research tools. They may not all be up-to-date with the latest portfolio configuration.

---

### MQL5 EAs (in `MQL5\Experts\`)

**Purpose:** Live execution of strategy signals on MT5 broker.

**Architecture:** Each EA runs on one chart (M15 timeframe). On `OnTimer()` (every 1 second), checks if a new H1 bar has formed. If yes, processes each module's signal logic independently.

**Signal logic:** Mirrors Python exactly — same indicator formulas, same entry conditions, same stop calculation, same TP.

**Shared library files (in `MQL5\Include\`):**
- `PortfolioRiskOverride.mqh` — reads `portfolio_risk_percent.txt` from Common\Files to override risk%
- `TradeCostLogger.mqh` — logs trade cost data for analysis

**Magic number scheme:** `2623XXYY` where XX = asset code, YY = module index
- 01 = USTEC
- 02 = US500
- 03 = XAUUSD
- 04 = EURUSD
- (BTC and JPY use different schemes — check EA source)

**Status:** LIVE. Do not edit without full test-recompile-redeploy cycle.

---

### `Setup_Strategy_Charts_For_VPS.mq5` (in `MQL5\Scripts\`)

**Purpose:** Opens all 6 strategy charts and applies templates, then signals ready to migrate to VPS.

**Key behavior:**
- Runs from any chart (not just EURUSD)
- If current chart matches a symbol in the list, applies template in-place (no duplicate)
- `SymbolSelect()` + `Sleep(500)` before `ChartOpen()` — required for timing
- Sets global risk override file before opening charts

**Status:** STABLE after last session fixes. Do not break the `if(symbol == _Symbol)` detection logic.

---

## 5. CRITICAL RULES

### No lookahead bias

The signal bar (i-1) must never access data from bar i or later. In Python:
```python
if not bool(signal.iloc[i - 1]):   # signal from CLOSED bar
    continue
entry_px = float(row["open"])      # entry on NEXT bar's open
```

Rolling indicators must use `.shift(1)` when computing values that reference "the last completed bar":
```python
h["hh12"] = h["high"].shift(1).rolling(12).max()  # CORRECT: past 12 bars, not including current
```

### Signal candle must be separated from execution candle

The bar that generated the signal is never the entry bar. Always +1 bar delay.

### Strategy logic must not depend on data source

When the data layer is refactored (CSV → Parquet → Databento), the signal functions must not change. Strategy functions should only see a DataFrame with known columns — they must not care where the data came from.

### Execution logic must not contain strategy logic

The MT5 Python bridge (planned) must only call strategy functions and then translate the output to `mt5.order_send()` calls. No indicator calculations inside the execution module.

### Portfolio logic must control shared equity and risk

The `portfolio_equity()` function is the single source of truth for equity accounting. Do not calculate equity anywhere else. All modules draw from the same pool.

### Backtest and live trading must use the same strategy engine

When live trading is implemented, it must call the same signal functions as the backtest. If there is a live/backtest divergence, the backtest is correct by definition (it uses historical data we can verify).

### IS/OOS split is fixed at 2023

Any strategy that is negative in OOS (2023-2026) is rejected, even if IS is positive. Any strategy that is positive in OOS is not automatically accepted — IS must also be positive.

### Real costs are always included

No backtest result without spread + commission deducted is valid. The cost model:
```
r_net = r_gross - (spread_price + comm_price_units) / stop_dist
```

### SL always wins on same-bar hit

If both SL and TP could be hit on the same bar (bar's low hit SL AND bar's high hit TP), always assign SL. This is the conservative assumption — do not change this.

---

## 6. DEPENDENCY MAP

```
portfolio_backtest_full.py
├── numpy
├── pandas
└── pathlib (Path)

generate_report.py
├── reportlab
├── pathlib
└── datetime

scan_*.py
├── numpy
├── pandas
└── pathlib

test_*.py
├── numpy
├── pandas
└── (imports from portfolio_backtest_full.py inline or via copy-paste)
```

**No formal Python package structure exists yet.** All files import using inline definitions or by copying functions. This is the first thing to fix.

---

## 7. MQL5 → PYTHON TRANSLATION GUIDE

When reading an MQL5 EA to verify it matches Python, use these equivalences:

| MQL5 | Python |
|---|---|
| `iMA(_Symbol, H1, 20, 0, MODE_EMA, PRICE_CLOSE, 1)` | `h["ema20"].iloc[i-1]` |
| `iATR(_Symbol, H1, 14, 1)` | `h["atr14"].iloc[i-1]` |
| `iHigh(_Symbol, H1, 1)` | `h.iloc[i-1]["high"]` |
| `iLow(_Symbol, D1, 1)` | `h.iloc[i-1]["d1_low"]` (after D1 merge) |
| `HasOpenPosition(magic)` | `if not allow_overlap and open_positions: continue` |
| `LotByRisk(risk_pct, stop_dist)` | `equity_at_entry * risk_pct/100 / stop_value` |
| `ManageTimeExit(magic, 48)` | `timeout = (max_hold > 0) and (bars_held >= max_hold)` |
| `IsNR7(bars_D1)` | `d["d1_range"] == d["d1_range"].rolling(7).min()` |
| New H1 bar detection | `h.iloc[i]["dt"] != h.iloc[i-1]["dt"].replace(minute=0)` (effectively, each row is one H1 bar) |
