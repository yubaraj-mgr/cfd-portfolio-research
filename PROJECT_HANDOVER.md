# PROJECT HANDOVER — YUBI Systematic Trading Portfolio

> **Audience:** Claude Code, continuing from Cowork sessions.
> **Rule #1:** Read this file first. Then ARCHITECTURE.md. Then LOCAL_ENVIRONMENT.md. Then ROADMAP.md. Do not write a single line of code until you have read all four.

---

## 1. EXECUTIVE SUMMARY

### What this project is

A retail systematic CFD trading portfolio built from scratch in Python and deployed live on MetaTrader 5 (MT5) via a Windows VPS. The project covers the full pipeline: raw candle data export → Python strategy research → Python backtesting → MQL5 Expert Advisor (EA) code → live VPS deployment.

### What problem it solves

Eliminate discretionary trading. Replace gut-feel decisions with rule-based, backtested, automated strategies that have been validated on out-of-sample data. The goal is a portfolio of uncorrelated edges that is profitable in every year — bull markets, bear markets, and choppy regimes.

### Current development stage

**Stage: Live demo trading + Python research engine maturing**

- 6 EAs are deployed live on MetaTrader VPS (ICMarkets demo account)
- Python backtesting engine is the source of truth
- The architecture is flat (single-file scripts) — not yet modular/layered
- Moving to a proper layered Python architecture is the next major milestone

### Long-term vision

A fully automated, Python-first systematic trading system where:
- Strategy logic lives in Python and is shared across backtest, paper trading, and live execution
- MT5 is used only as a broker connection / order execution layer
- A clean data layer abstracts CSV, Parquet, Databento, and MT5 data behind a single interface
- A portfolio engine handles shared equity, shared risk, shared drawdown, and shared margin
- A reporting layer generates audit-quality reports automatically
- Self-hosted on personal PC first; VPS later if needed

### What was built in Cowork

The entire project was built in Cowork. Starting from nothing:
1. Candle data exported from MT5 via custom MQL5 export scripts
2. Python strategy scanners written to search across dozens of strategy families and RR values
3. 16+ strategy modules identified across 8 assets with IS/OOS validation
4. Python portfolio backtest engine built (`portfolio_backtest_full.py`) — this is the source of truth
5. MQL5 Expert Advisors coded from Python strategy logic — 6 EAs deployed live
6. VPS deployment script (`Setup_Strategy_Charts_For_VPS.mq5`) built and debugged
7. PDF audit report generated (`generate_report.py`) documenting every decision

### What Claude Code must understand before continuing

- Python is the source of truth. MQL5 EAs mirror Python logic, not the other way around.
- The portfolio is already live on demo. Do not change EA logic without backtesting first in Python.
- Every backtest has real broker costs embedded. Do not remove them.
- Strategy logic in `portfolio_backtest_full.py` is the canonical reference. If Python and MQL5 disagree, Python is correct.
- The architecture is currently flat files. Claude Code's first job is to reorganize — not to rewrite.

---

## 2. CURRENT PROJECT STATUS

### Completed

- [x] Candle data exported from MT5 for all 8 assets (H1, H4, Daily) from 2018
- [x] Strategy scanners built for: USTEC, US500, XAUUSD, EURUSD, USDJPY, AUDJPY, GBPJPY, BTC, USDCAD, XTIUSD (partial)
- [x] 16 active strategy modules selected (IS + OOS validated, with real costs)
- [x] Python portfolio backtest engine (`portfolio_backtest_full.py`) — full portfolio simulation
- [x] Portfolio audit PDF report (`generate_report.py` → `portfolio_audit_report_2026_06_23.pdf`)
- [x] Portfolio trade list CSV (`portfolio_trades.csv`)
- [x] Portfolio equity curve CSV (`portfolio_equity.csv`)
- [x] MQL5 EAs coded for all 6 deployed strategies:
  - `JPY_ThreePair_LongShort_Portfolio_EA.mq5` (USDJPY, AUDJPY, GBPJPY)
  - `BTC_H1_D1_Stacked_Portfolio_EA.mq5` (BTCUSD)
  - `USTEC_H1D1_EMA20_Reclaim_EA.mq5` (USTEC)
  - `US500_H1D1_PDL_Sweep_EA.mq5` (US500)
  - `XAUUSD_H1D1_Inside_Breakout_EA.mq5` (XAUUSD)
  - `EURUSD_FailedNR7_Short_EA.mq5` (EURUSD)
- [x] VPS deployment — 6 charts, 6 EAs running on MetaTrader VPS Boston 02 (ICMarketsAU-Demo)
- [x] Global risk override system (`PortfolioRiskOverride.mqh` + `portfolio_risk_percent.txt`)
- [x] VPS setup script (`Setup_Strategy_Charts_For_VPS.mq5`) — deploys all 6 charts with templates from any chart symbol
- [x] Walk-forward validation reports generated
- [x] Weekly/monthly performance tables built

### Partially completed

- [ ] Python architecture restructuring — currently all flat files, no src/ layout, no config system
- [ ] GBPJPY Short EA — code exists (`GBPJPY_H1H4_LongShort_Combined_EA.mq5`) but `EnableGBPJPY_Short` needs to be set to `false` and recompiled
- [ ] XTIUSD data — only covers March 2025 to August 2025 (5 months). Full 2018 export still pending
- [ ] requirements.txt — not created
- [ ] Unit tests — none written
- [ ] Config file / path management — all paths hardcoded in every script

### Not started

- [ ] Databento data integration
- [ ] MT5 Python package execution (live signals from Python)
- [ ] Paper trading mode
- [ ] Live monitoring dashboard
- [ ] Telegram/email alerts
- [ ] Monte Carlo simulation module (mentioned in walk-forward report but not in main pipeline)
- [ ] Proper XTIUSD / crude oil strategy scan (data needed first)
- [ ] XAGUSD (Silver) scan
- [ ] ETHUSD scan
- [ ] Automated validation pipeline (CI/CD style)

### Currently being worked on

The handover itself (creating these files). After handover, the next task is architecture cleanup: create proper folder structure, centralize path config, add requirements.txt.

### What must NOT be rewritten without permission

- `portfolio_backtest_full.py` — the canonical strategy simulator. Each signal function exactly mirrors a live EA. Do not change signal logic without a full backtest rerun.
- `generate_report.py` — the PDF audit report. This is the documentation of all decisions made.
- Any MQL5 EA that is currently deployed on VPS — changing these requires detaching the EA, recompiling, reattaching, and re-migrating to VPS.
- The IS/OOS split at 2023 — this is intentional and must not change.

### What is stable

- `portfolio_backtest_full.py` — signal logic, simulator, cost model, portfolio equity function
- `portfolio_trades.csv`, `portfolio_equity.csv`, `portfolio_report.txt` — output artifacts (do not delete)
- `portfolio_audit_report_2026_06_23.pdf` — do not delete
- All 6 deployed MQL5 EAs and their templates in MT5

### What is experimental

- `scan_*.py` files — scanning scripts written for exploration, some have been superseded
- `work/` subfolder — scratch files from early research
- `outputs/` subfolder in project root — older EA versions that were superseded

---

## 3. IMPORTANT DESIGN DECISION: PYTHON IS THE SOURCE OF TRUTH

This is the most critical architectural principle of the entire project.

**Before Cowork:** Strategy logic was written in MQL5 first, then tried to be understood in Python for backtesting. This created a gap — the live EA and the backtest diverged.

**Decision made:** Python is now the source of truth. The workflow is:

```
1. Research signal in Python (scan_*.py)
2. Validate in Python backtest (portfolio_backtest_full.py)
3. Translate to MQL5 EA only after Python confirms edge
4. MQL5 EA = exact translation of Python logic, nothing more
5. Any change to strategy logic: change Python first, retest, then update MQL5
```

**Target architecture:**

```
Data Layer → Strategy Layer → Portfolio Layer → Risk Layer → Execution Layer → Reporting Layer
```

- **Data Layer:** Abstracts data source. CSV, Parquet, Databento, MT5 Python API — all produce the same DataFrame format.
- **Strategy Layer:** Pure signal functions. No data source knowledge. No execution knowledge. Just: given a DataFrame, return a signal Series.
- **Portfolio Layer:** Takes signals from multiple strategies across multiple assets. Manages combined equity, drawdown, and position tracking.
- **Risk Layer:** Calculates position sizes. Enforces per-trade risk, per-module risk, portfolio-level limits.
- **Execution Layer:** Bridges Python signals to MT5. Either via MT5 Python package or via file-based bridge to MQL5.
- **Reporting Layer:** Generates audit reports, equity curves, trade logs, yearly breakdowns.

**Strategy logic must be reusable between:**
- Backtesting (historical CSV data)
- Paper trading (MT5 live data, no real orders)
- Live trading (MT5 live data, real orders)

**Data sources must be interchangeable:**
- CSV (current — exported from MT5)
- Parquet (planned — better performance)
- Databento (planned — professional data provider)
- MT5 Python API (planned — for live data feed)
- Database (future)

**Execution must be separate from strategy logic.**
**MT5 is treated as a broker connection / execution layer, not the research engine.**

---

## 4. TRADING SCOPE

- **Instrument type:** CFDs only (ICMarkets, ICMarketsAU-Demo)
- **Broker:** International Capital Markets Pty. Ltd.
- **Platform:** MetaTrader 5
- **Account:** Demo account (ICMarketsAU-Demo), ~$10,403 USD (as of 2026-06-23)
- **Leverage:** 1:30 (standard retail CFD leverage)
- **Holding period:** 15 minutes to 5 trading days (intraday to short swing)
- **Timeframe hierarchy:**
  - D1 = market regime (bull/bear/neutral)
  - H4 = trend/setup confirmation
  - H1 = signal trigger
  - M15 = execution (charts run on M15 in MT5)
- **Portfolio:** Multi-strategy, multi-asset, shared equity
- **Position management:** Each module independent (can have simultaneous positions from different modules)
- **Style:** Systematic only. No discretionary overrides.

---

## 5. STRATEGY FRAMEWORK

### Current strategy architecture

Each strategy is a **module**. Multiple modules can run on the same symbol. Modules within one EA do not block each other (each has its own position list).

### Signal generation (H1 bar-by-bar)

Signals fire on bar close, execute on next bar open. This is enforced in both Python and MQL5.

```
Python: signal.iloc[i-1] == True → entry on h.iloc[i]["open"]
MQL5:   signal check on OnTimer/OnTick at new H1 bar close → OrderSend at next tick open
```

**No lookahead bias:** The closed bar that generated the signal (index i-1) is never seen by the entry price logic. The entry is always bar[i].open.

### Existing strategy modules (16 active)

| Module | Symbol | Side | Signal Logic | RR | Risk% |
|---|---|---|---|---|---|
| XAUUSD_EMA20_Reclaim | XAUUSD.a | Long | D1 EMA200 bull + H1 touches EMA20 + closes above + bullish | 7 | 1.0 |
| XAUUSD_InsideBreakout | XAUUSD.a | Long | D1 EMA200 bull + prev D1 inside day + H1 breaks 12h high | 7 | 1.0 |
| USTEC_EMA20_Reclaim | USTEC.a | Long | D1 EMA200 bull + H1 touches EMA20 + closes above + bullish | 6 | 0.25 |
| USTEC_NR7_Short | USTEC.a | Short | Prev D1 NR7 + H1 breaks prev D1 low + bearish close | 7 | 0.25 |
| US500_PDL_Sweep | US500.a | Long | D1 EMA50 bull + slope>0 + H1 sweeps prev-prev D1 low + reclaims + hours 8-15 | 5 | 1.0 |
| US500_NR7_Short | US500.a | Short | Prev D1 NR7 + H1 breaks prev D1 low + bearish close | 5 | 0.25 |
| EURUSD_FailedNR7_Short | EURUSD.a | Short | Prev D1 NR7 + H1 breaks above prev D1 high + closes back below (failed breakout) | 3 | 1.0 |
| USDJPY_Long | USDJPY.a | Long | D1 EMA200 bull + ATR rank<20% (low vol) + H1 breaks 12h high | 7 | 1.0 |
| USDJPY_Short | USDJPY.a | Short | D1 EMA200 bear + NY hours 13-17 + H1 rejects prev-prev D1 high | 7 | 1.0 |
| AUDJPY_Long | AUDJPY.a | Long | D1 EMA200 bull + H1 EMA50 reclaim + Asia hours 0-7 | 7 | 1.0 |
| AUDJPY_Short | AUDJPY.a | Short | D1 EMA50 bear + H1 EMA50 rejection + NY hours 13-17 | 7 | 1.0 |
| GBPJPY_Long | GBPJPY.a | Long | D1 strong green bar + H1 EMA50 reclaim + Asia hours 0-7 | 7 | 1.0 |
| GBPJPY_Short | GBPJPY.a | Short | **DISABLED** — regime failure 2023-2026, BOJ carry unwind | — | — |
| BTC_EMA50_Long | BTCUSD.a | Long | D1 EMA200 bull + ATR>0.5% + H1 EMA50 reclaim + Asia 0-7 | 4 | 1.0 |
| BTC_Momentum_Long | BTCUSD.a | Long | D1 EMA200 bull + D1 ret>2% + H1 breaks 12h high + hours 0-15 | 3 | 1.0 |
| BTC_PDL_Sweep_Long | BTCUSD.a | Long | D1 EMA200 bull + H1 sweeps prev-prev D1 low + Asia 0-7 | 4 | 1.0 |
| BTC_D1Bear_Short | BTCUSD.a | Short | D1 EMA50 bear + ATR rank<25% + H1 breaks 12h low + NY 16-23 | 4 | 1.0 |
| BTC_H4PDH2_Short | BTCUSD.a | Short | H4 EMA50 bear + H1 rejects prev-prev D1 high (false breakout) | 4 | 1.0 |

### Stop-loss logic

All stops are in price distance units (not ATR multiples directly — stop is calculated from actual price levels):

- EMA20 Reclaim longs: `max(1.25 * ATR14, min_dist)`
- Inside Breakout: `max(close - ll12, ATR14)`
- NR7 Shorts: `1.25 * ATR14`
- PDL Sweep: `max(close - low, 0.5 * ATR14)`
- GBPJPY Short: `max(high - close, 0.75 * ATR14)`
- EURUSD FailedNR7: `max(high - close, 1.25 * ATR14)` — stop above the fake breakout bar's high

### TP logic

Fixed reward:risk ratio. `TP = entry + side * stop_dist * RR`

### Exit logic

3 exit types:
1. SL hit: always conservative (if both SL and TP hit same bar → SL wins)
2. TP hit: full winner at RR multiple
3. TIMEOUT: some modules have max hold hours (48h, 24h). On timeout, exit at close of that bar.

Some modules have no timeout (GBPJPY Long/Short: `max_hold=0`).

### How strategies connect to portfolio engine

In Python: each signal function returns a `list[dict]` of trade records. All lists are concatenated into one `trades_df`. `portfolio_equity()` processes the event timeline chronologically.

In MQL5: each module is a separate block of code within the EA. On each new H1 bar, it checks its own positions (filtered by MagicNumber), checks the signal, and enters/exits independently.

### Known limitations

- H1 bar-by-bar simulation only — no M15/M5 intrabar stop simulation
- `hit_sl and hit_tp` same-bar resolution is conservative (always SL wins) — real execution could differ
- No spread simulation on entry (spread modeled as flat cost-in-R applied to r_net after sim)
- No swap/rollover cost modeled
- BTC H4 data not available in some environments → `BTC_H4PDH2_Short` module falls back to 0 trades

---

## 6. PORTFOLIO FRAMEWORK

### Portfolio construction logic

The portfolio runs all active modules simultaneously across all assets. There is no strict correlation gating currently — modules are selected to be naturally uncorrelated (different assets, different regimes, long+short pairs).

### How multiple strategies/assets combine

Each `sim()` call has its own independent position list. When `allow_overlap=True`, a module can hold multiple simultaneous positions. When `allow_overlap=False`, it can only hold 1 at a time.

**Key behavior:** USTEC M1 and USTEC M2 never see each other's positions. The separate `sim()` call for each module means they are fully independent.

### Capital allocation

All modules draw from the same equity pool. Risk per trade is `equity_at_entry * risk_pct / 100`.

Position sizing (`LotByRisk` in MQL5, equivalent in Python):
```
lot_size = (equity_at_entry * risk_pct/100) / (stop_dist_in_price * tick_value_per_lot / tick_size)
```

### Equity tracking

The Python `portfolio_equity()` function uses an event-driven simulation:
1. Build a flat event list of all entries and exits across all modules
2. Sort by timestamp (exits before entries at same timestamp)
3. At each ENTRY: record `equity_at_entry` for that trade
4. At each EXIT: compute `pnl = equity_at_entry * risk_pct/100 * r_net`, update equity

This matches how the live EA works: lot size frozen at entry, equity updated when trade closes.

### Drawdown calculation

Closed-equity drawdown (peak-to-trough on closed equity curve). Not open-position drawdown.

```python
peak = np.maximum.accumulate(np.concatenate([[initial], eq]))
dd_pct = (eq - peak[1:]) / peak[1:] * 100
max_dd = dd_pct.min()
```

### Risk controls (current)

| Module Type | Risk% | Reason |
|---|---|---|
| USTEC EMA20_Reclaim | 0.25% | ~470/yr, allow_overlap, up to 10 simultaneous positions |
| USTEC NR7_Short | 0.25% | ~120/yr, allow_overlap |
| US500 NR7_Short | 0.25% | ~130/yr, allow_overlap, 2020-2021 bull risk |
| All other modules | 1.0% | Lower frequency, manageable overlap |

**Global override:** `portfolio_risk_percent.txt` in Common\Files can override all EA risk to a single value. Currently set to 0.25% for VPS.

### No portfolio-level correlation/exposure controls yet

This is known technical debt. Currently no:
- Max total open lots
- Max exposure per asset class
- Max correlated exposure (e.g., all JPY pairs long simultaneously)
- Margin monitoring

---

## 7. RISK FRAMEWORK

### Position sizing

`LotByRisk(double riskPct, double stopDist)` in MQL5:
```mql5
double lot = (AccountEquity() * riskPct / 100.0) / (stopDist / SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE) * SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE));
lot = MathFloor(lot / step) * step; // round down to broker lot step
lot = MathMin(lot, maxLot);
```

### Risk per trade

Per-module: 0.25% or 1.0% of equity at trade entry. Controlled via `RiskPercent` input in EA or global override file.

### Max open trades

No global max. Controlled implicitly by `allow_overlap` per module. High-frequency modules use low risk% to compensate.

### Max daily/weekly/monthly risk

Not implemented. Known weakness — see Known Issues section.

### Margin logic

Not explicitly managed in Python backtest. At 1:30 leverage, position sizes are automatically smaller than at 1:500. The backtest cost model uses real spreads but does not model margin consumption or margin call risk.

### Free margin logic

Not implemented in Python. In MQL5, `OrderSend()` will fail if margin is insufficient — this is a natural safeguard but is not explicitly modeled.

### Kill switch / emergency stop

Not implemented. Manual VPS detach is the current emergency stop. Planned: a Python watchdog with Telegram alert.

### Risk assumptions

- Risk% is applied to equity at trade entry (not account opening balance)
- Lot sizing always rounds down (conservative)
- Worst-case execution: if SL and TP both hit same bar, SL wins
- No partial TP or trailing stop

### Known weaknesses

- No daily drawdown limit (a bad 10 concurrent SL run could cause 10%+ DD in one day)
- No margin call protection in backtest
- No position-level open DD tracking
- GBPJPY short currently disabled in Python but EA file still exists in Experts folder (could be reattached accidentally)

---

## 8. DATA FRAMEWORK

### Current data source

MT5-exported CSV files via custom MQL5 export scripts.

### Current data format

MT5 CSV export format:
```
<DATE>	<TIME>	<OPEN>	<HIGH>	<LOW>	<CLOSE>	<TICKVOL>	<VOL>	<SPREAD>
2018.01.02	00:00:00	1.20056	1.20072	1.19928	1.20038	1234	0	13
```

The Python data loader (`_read_csv()` in `portfolio_backtest_full.py`) handles:
- Tab or comma separators (auto-detect)
- `<DATE>` `<TIME>` column headers (strip angle brackets)
- Lowercase column names after strip

Output DataFrame always has: `dt` (datetime), `open`, `high`, `low`, `close`, `date_` (Python date object).

### Current data folders

| Data Set | Path | Symbols | TFs |
|---|---|---|---|
| Main export (2018) | `C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018` | US500, USTEC, XAUUSD, EURUSD, USDJPY, AUDJPY, GBPJPY, USDCAD | H1, H4, Daily |
| ShortHunt_6 | `...MQL5\Files\ShortHunt_6` | AUDJPY, GBPJPY, XTIUSD, XAGUSD, ETHUSD | H1, H4, Daily (some incomplete) |
| BTC custom | `C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\work\candles\BTC` | BTCUSD | H1, H4, Daily |

### Symbol naming convention

All symbols use the `.a` ICMarkets suffix: `EURUSD.a`, `XAUUSD.a`, `USTEC.a`, etc.

### Timezone assumptions

MT5 broker timezone (ICMarkets server = UTC+2 or UTC+3 depending on DST). The data is stored in broker server time. No timezone conversion is done in Python — all signals and hour filters use the broker clock as-is.

**WARNING:** Hour filters (e.g., Asia 0-7, NY 13-17) are relative to broker server time. If broker changes DST, signals may shift by 1 hour.

### Session assumptions

No explicit session handling beyond hour filters. Weekend gaps are handled by `ffill()` in the D1-to-H1 merge.

### Candle alignment logic

D1 bars are aligned to H1 using a date-shift lookup:
```python
# d1[1] = yesterday's bar → shift index by +1 day then forward-fill across weekends
lookup.index = [(pd.Timestamp(dt) + pd.Timedelta(days=1)).date() for dt in lookup.index]
```

H4 bars are merged to H1 using `pd.merge_asof()` backward — each H1 bar sees the last H4 bar that fully closed before it.

### Missing candle handling

Weekends and market holidays: D1 lookup `ffill()` fills forward so H1 bars on the following Monday see Friday's D1 data. This is correct behavior — the D1 bar that closed on Friday is the reference.

Missing candles within a trading week are not explicitly handled — assumed rare with broker data.

### Planned Databento integration

**Not started.** Databento will provide cleaner historical data (tick, 1m, 1h, 1d) for major assets. Integration point: Data Layer abstraction. The strategy functions must not change when Databento replaces CSV.

### Planned MT5 data usage

MT5 Python package (`MetaTrader5`) can pull live OHLCV data. This will replace CSV files for live/paper trading. Same Data Layer abstraction.

### Data caching

Not currently cached. Every backtest run re-reads CSV files from disk. For H1 × 8+ years, this is ~2-5 seconds per asset. Acceptable for now.

### Recommended future storage format

Parquet per symbol+timeframe. Example: `data/XAUUSD.a_H1.parquet`. Much faster to read than CSV.

---

## 9. BACKTESTING FRAMEWORK

### How backtests currently run

Single Python script `portfolio_backtest_full.py`:
1. Load H1 + D1 (+ H4 where available) for each symbol
2. Compute indicators on each DataFrame
3. Merge D1 context onto H1 using the date-shift lookup
4. Generate signal Series (True/False) for each module
5. Call `sim()` bar-by-bar to produce `list[dict]` of trades
6. Collect all trades from all modules into one list
7. Apply costs via `apply_costs()` (spread + commission per trade)
8. Call `portfolio_equity()` for compound equity simulation
9. Compute statistics and write reports

### Entry/exit timing assumptions

- **Signal fires on close of bar i-1**
- **Entry executes on open of bar i** (next bar's open)
- This separates signal bar from entry bar — no lookahead

### Cost assumptions

Costs are applied as a flat deduction from R outcome after simulation:
```python
cost_R = (spread_price + comm_price_units) / stop_dist
r_net = r_gross - cost_R
```

Where `comm_price_units = commission_per_lot * tick_size / tick_value_usd`.

### Spread data

Live 7-day average spreads from `strategy_historical_spread_summary_fast.csv` (collected from ICMarkets demo):

| Symbol | Spread (price units) | Commission/lot |
|---|---|---|
| BTCUSD.a | $12.05 | $0 |
| USDJPY.a | 0.002 | $7.00 |
| AUDJPY.a | 0.004 | $7.00 |
| GBPJPY.a | 0.009 | $7.00 |
| US500.a | 0.41 | $0 |
| USTEC.a | 0.97 | $0 |
| XAUUSD.a | 0.09 | $0 |
| EURUSD.a | 0.00003 | $7.00 |

### Slippage assumptions

No explicit slippage modeled. The cost model (spread + commission) is the proxy.

### Swap/rollover assumptions

Not modeled. Known gap — long XAUUSD held 48h+ will incur swap. This is a cost underestimate.

### Candle-close vs intrabar

All signals check the **closed** bar. The `sim()` function processes position management (SL/TP hit detection) on the following bar's high/low range. This simulates real market conditions — we don't know what happened intrabar, but we do know the H1 range.

### Lookahead bias controls

- Signal at `i-1`, entry at `i`: no forward peek
- D1 data merged with 1-day shift: today's H1 bars see yesterday's D1 close (not today's)
- H4 merged with `merge_asof(direction='backward')`: only sees fully-closed H4 bars
- Rolling indicators use `.shift(1)` where needed to avoid peeking at current bar values

### Portfolio-level accounting

`portfolio_equity()` is event-driven (not bar-by-bar), ensuring correct concurrent position handling:
- Lot size frozen at entry (equity_at_entry recorded, not updated mid-flight)
- Equity only updates on trade close events
- All modules share the same equity pool

### Report generation

`portfolio_backtest_full.py` writes:
- `portfolio_trades.csv` — every trade: symbol, module, side, entry/exit dt, price, SL, TP, r_gross, cost_r, r_net, reason, hold_h
- `portfolio_equity.csv` — equity curve: exit_dt, equity, pnl, symbol, module, r_net
- `portfolio_report.txt` — human-readable audit: headline metrics, per-strategy ranking, per-symbol, yearly breakdown, cost/risk stress test

`generate_report.py` generates the PDF (`portfolio_audit_report_2026_06_23.pdf`).

### Known backtest limitations

1. No intrabar SL/TP — uses H1 high/low range only
2. No swap costs
3. No margin call simulation
4. No volume limits (assumes infinite liquidity)
5. H4 missing for some symbols → those modules either skip or use D1 fallback
6. XTIUSD data only 5 months → cannot backtest crude oil
7. BTC data from different source (custom CSV folder) — different date range than MT5 exports

---

## 10. LIVE TRADING FRAMEWORK

### Current deployment

6 EAs live on MetaTrader VPS Boston 02, ICMarketsAU-Demo:
- EURUSD_FailedNR7_Short_EA (EURUSD.a, M15)
- BTC_H1_D1_Stacked_Portfolio_EA (BTCUSD.a, M15)
- JPY_ThreePair_LongShort_Portfolio_EA (USDJPY.a, M15)
- US500_H1D1_PDL_Sweep_EA (US500.a, M15)
- USTEC_H1D1_EMA20_Reclaim_EA (USTEC.a, M15)
- XAUUSD_H1D1_Inside_Breakout_EA (XAUUSD.a, M15)

### How signals reach MT5 currently

**MQL5 direct** — the EA checks signals internally on every new H1 bar (`OnTimer()` polling every second, checking for new bar). No Python bridge currently.

### Planned Python execution architecture

Option A: **MT5 Python package** (`import MetaTrader5 as mt5`) — Python connects to MT5 terminal directly, pulls live data, computes signals, sends orders via `mt5.order_send()`. MT5 terminal must be running on the same machine.

Option B: **File-based bridge** — Python writes a signal file to `Common\Files`, MQL5 EA reads it and executes. Simple, but adds latency.

Preferred: Option A (cleaner, no latency).

### How live trading matches backtesting

The plan (not yet implemented) is to have the Strategy Layer functions called identically from both backtest and live paths. Only the data source and execution target differ.

### Current deployment process

1. Edit/compile EA in MetaEditor
2. Run `Setup_Strategy_Charts_For_VPS.mq5` script from any chart
3. In MT5: click VPS → Migrate All
4. VPS starts with all 6 charts and EAs

### Global risk override (VPS)

`portfolio_risk_percent.txt` in `Common\Files` (path: `C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\Common\Files\`):
- Each EA reads this file on every trade via `PortfolioRiskOverride.mqh`
- Current value: 0.25 (0.25% risk per trade for all modules)
- Override sets ALL modules to the same risk. Individual module risk inputs are ignored when override file exists.

### Logs

MT5 Journal log. No separate Python log file yet.

### Alerts

No alerts implemented yet. Manual VPS journal monitoring.

### Deployment plan

- **Current:** Self-hosted on personal PC (MT5 terminal) → VPS migration via MetaTrader VPS
- **Future:** Self-hosted Python live trading (MT5 Python package on local PC)
- **Long-term:** VPS for Python + MT5 if needed

---

## 11. VALIDATION FRAMEWORK

### Existing validation

- IS/OOS split: 2018-2022 in-sample, 2023-2026 out-of-sample — strictly enforced
- Walk-forward reports: `work/generate_walk_forward_validation_report.py`
- Per-strategy yearly breakdown in main report
- Cost/risk stress test (vary spread cost and risk%, check final equity and MaxDD)
- Parameter robustness: tested adjacent RR values for every selected strategy
- GBPJPY Short rejected after OOS failure — this is validation working correctly

### Needed validation tools

- [ ] Unit tests for `sim()` function with toy data
- [ ] Unit tests for `portfolio_equity()` with known scenarios
- [ ] Unit tests for D1-to-H1 merge (date alignment correctness)
- [ ] Lookahead bias test (assert signal at i-1 never uses data from i or later)
- [ ] Position sizing verification (test `LotByRisk` with known inputs)
- [ ] Python vs MQL5 signal comparison (run Python signals on historical data, compare with MT5 tester signals)
- [ ] Portfolio accounting test (verify equity curve with manually calculated scenario)

---

## 12. KNOWN ISSUES AND TECHNICAL DEBT

### Known bugs / risks

1. **GBPJPY_Short EA still exists in Experts folder** — `EnableGBPJPY_Short=false` parameter must be set and EA recompiled. If someone attaches the old combined EA to a GBPJPY chart, it will try to short. LOW risk on VPS (only ThreePair EA is on VPS) but confusing.

2. **VPS risk init values** — At VPS startup, some EAs initialize before `portfolio_risk_percent.txt` is read correctly and show their fallback values in the Journal log (US500=1.0%, XAUUSD=1.0%, BTC=0.5%, JPY=0.5%). The override file is read per-trade, so actual trading uses the correct 0.25%. BUT: if a trade fires immediately at EA startup before the file is read, the fallback value is used.

3. **XTIUSD data gap** — ShortHunt_6 contains XTIUSD data from only March 2025 to August 2025. Any backtest on crude oil is meaningless until full 2018+ export is done.

4. **BTC H4 fallback** — `BTC_H4PDH2_Short` prints "WARNING: BTC H4 data not found" if H4 CSV not in expected location. The trade count for that module will be 0 silently.

5. **GBPJPY H4 fallback** — Same pattern — `gbpjpy_short()` in Python warns and returns 0 trades if H4 data missing.

### Hardcoded paths

Every Python file has hardcoded absolute paths. They all point to:
- `C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018`
- `C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\ShortHunt_6`
- `C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\work\candles\BTC`

These must be moved to a central `config.py` or `config.yaml`.

### Duplicated logic

- NR7 detection is repeated in `build_ustec_trades()`, `build_us500_trades()`, and `eurusd_failed_nr7_short()`. Should be a shared function.
- Indicator preparation (`_ema`, `_atr`, `_slope`, `_atr_rank`) repeated across scripts.
- D1-to-H1 merge code exists in multiple scan scripts independently.

### Incomplete modules

- `portfolio_weekly_monthly.py` — exists but not verified after last portfolio changes
- `work/calc_margin_requirement.py` — standalone calc, not integrated
- `work/funded_challenge_check.py` — standalone, not integrated

### Missing infrastructure

- No `requirements.txt`
- No `config.py` or config file
- No proper src/ folder structure
- No test suite
- No logging framework (just `print()` statements)
- No CI/CD pipeline

### Areas Claude Code should be careful with

1. **Do not change signal logic in `portfolio_backtest_full.py` without explicit instruction** — every function mirrors a live EA
2. **Do not change the IS/OOS split** (2023 is the OOS start)
3. **Do not delete output CSVs** — `portfolio_trades.csv`, `portfolio_equity.csv`
4. **Do not refactor and assume — test first** — the `sim()` event loop has subtle ordering (exits before entries at same timestamp). This is intentional.
5. **MQL5 files in Experts folder are live** — editing them changes what runs on VPS after next migration

---

## 13. CLAUDE CODE INSTRUCTIONS

**Priority sequence:**

1. Read all 4 handover files before touching any code
2. Understand the existing flat-file architecture in `portfolio_backtest_full.py` — this is the core
3. Propose an architecture plan — get approval before restructuring
4. Make small, testable changes only
5. Create tests before major refactors
6. Ask before deleting files

**What to preserve:**

- Python-first architecture — all strategy logic stays in Python
- `portfolio_backtest_full.py` signal functions — do not rewrite without instruction
- IS/OOS split, cost model, simulator event loop
- MQL5 EAs currently deployed (they are live)

**What to do next (see ROADMAP.md for full list):**

1. Create `config.py` with all hardcoded paths
2. Create `requirements.txt`
3. Create a proper folder structure (src/, tests/, data/, reports/)
4. Extract shared utility functions (NR7, EMA, ATR, D1-merge)
5. Add unit tests for `sim()` and `portfolio_equity()`

**What to explain before doing:**

- Any change to strategy signal logic
- Any refactor that touches `portfolio_backtest_full.py`
- Any change to cost model
- Any change to MQL5 EA logic

**Priorities (in order):**

1. Correctness — never sacrifice this
2. Backtest/live consistency — Python and MQL5 must match
3. Validation — build tests to prove correctness
4. Clean architecture — organize the code
5. Performance — only if needed
6. New features — last

**Never:**
- Assume a backtest is correct without validation
- Add a new strategy module without IS/OOS testing
- Remove the spread/commission cost model from any backtest
- Change the `portfolio_equity()` event-driven logic without a unit test confirming the change
