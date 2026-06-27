# ROADMAP — YUBI Systematic Trading Portfolio

---

## CURRENT STAGE (as of 2026-06-24)

The portfolio is **live on demo VPS** with 6 EAs running. The Python backtest engine is complete and validated. The system works — but the Python codebase is flat (single-file scripts), has no tests, has hardcoded paths everywhere, and has no clean separation between layers.

The project is now transitioning from **research/build phase** to **stabilize/operationalize phase**.

The immediate priority is not new features. It is making what exists correct, clean, and maintainable.

---

## IMMEDIATE NEXT STEPS (Claude Code, do these first)

These are in strict priority order. Do not skip ahead.

### Step 1 — Create `config.py` (centralize all paths)

**Why:** Every Python file has the same 3-4 hardcoded paths. One machine change breaks everything.

**What to do:**
- Create `config.py` in project root
- Move all hardcoded paths into it (`CANDLE_2018`, `SHORT_HUNT`, `BTC_DIR`, `COMMON_FILES`, `PROJECT_ROOT`, `MT5_BASE`, etc.)
- See `LOCAL_ENVIRONMENT.md` for the recommended `config.py` content
- Update `portfolio_backtest_full.py` to import from `config.py`

**Do NOT:** Change any strategy logic while doing this. Paths only.

**Verify:** Run `portfolio_backtest_full.py` after the change. Output must be byte-for-byte identical to the pre-change run.

---

### Step 2 — Create `requirements.txt`

**Why:** No way to reproduce the environment without knowing what packages are installed.

**What to do:**
```bash
pip freeze > requirements.txt
```

Then manually clean it up — keep only: `numpy`, `pandas`, `reportlab`. Remove anything system-specific.

---

### Step 3 — Create folder structure

**Why:** All files in project root is unmanageable at scale.

**What to do:**
Create these folders (empty, with `.gitkeep` or `__init__.py`):
```
src/
src/data/
src/strategy/
src/portfolio/
src/risk/
src/execution/
src/reporting/
tests/
reports/
```

**Do NOT move files yet.** Just create the structure. Moving happens in Step 5 after tests are in place.

---

### Step 4 — Write unit tests for core functions

**Why:** Before any refactoring, tests must exist so we can verify nothing breaks.

**Priority tests to write (in order):**

**4a. Test `sim()` with toy data**
```python
# tests/test_sim.py
# Create a 20-bar DataFrame with known OHLCV
# Define a signal that fires on bar 5 only
# Verify: entry on bar 6's open, SL/TP calculated correctly, r_gross correct
# Verify: timeout logic works (max_hold=3 → exit on bar 9)
# Verify: allow_overlap=False blocks second entry when first is open
# Verify: same-bar SL+TP → SL wins (r = -1.0)
```

**4b. Test `portfolio_equity()` with known scenario**
```python
# tests/test_equity.py
# 2 trades: first closes at +2R, second closes at -1R
# Verify: equity after first = initial * (1 + risk/100 * 2)
# Verify: equity after second = previous_equity * (1 - risk/100 * 1)
# Verify: concurrent trades use frozen equity at entry
```

**4c. Test D1-to-H1 merge (date alignment)**
```python
# tests/test_merge.py
# Create toy D1 DataFrame with known dates
# Create H1 DataFrame for same period
# Verify: Monday H1 bars see Friday's D1 data (not Monday's — which hasn't closed yet)
# Verify: The 1-day forward shift is correct
# Verify: ffill across weekends works
```

**4d. Test NR7 calculation**
```python
# tests/test_indicators.py
# Create 10-bar D1 DataFrame where bar 7 is the narrowest range
# Verify: only bar 7 has nr7=True
# Verify: on the next day's H1 bars, prev_nr7=True correctly
```

---

### Step 5 — Extract shared utilities

**Why:** NR7 detection is copy-pasted 3 times. EMA/ATR/indicator setup is repeated in every scan script.

**What to do:**
Create `src/data/indicators.py` with:
```python
def add_h1_features(df): ...      # All H1 indicator columns
def add_d1_features(df): ...      # All D1 indicator columns
def add_h4_features(df): ...      # All H4 indicator columns
def is_nr7(d: pd.Series, window=7) -> pd.Series: ...
def ema(s: pd.Series, span: int) -> pd.Series: ...
def atr(df: pd.DataFrame, period=14) -> pd.Series: ...
def atr_rank(s: pd.Series, window=200) -> pd.Series: ...
```

**Then:** Update `portfolio_backtest_full.py` to import from `src/data/indicators.py`.

**After each change:** Run the backtest, compare output to pre-change baseline (same trade count, same SumR).

---

### Step 6 — Fix GBPJPY Short EA

**What to do:**
1. Open `MQL5\Experts\GBPJPY_H1H4_LongShort_Combined_EA.mq5` in MetaEditor
2. Find `EnableGBPJPY_Short` input parameter
3. Set its default to `false`
4. Press F7 (Compile) — confirm 0 errors
5. The EA is not deployed on VPS (ThreePair EA handles GBPJPY instead) so no VPS migration needed

**Why:** Prevents accidental reattachment of the short module. GBPJPY Short is disabled because it failed in OOS 2023-2026.

---

### Step 7 — Export XTIUSD (crude oil) data from MT5

**Why:** XTIUSD data in ShortHunt_6 only covers March–August 2025 (5 months). Useless for backtesting.

**What to do:**
1. In MT5: open XTIUSD.a chart, scroll back to 2018-01-01
2. Run the existing export script (`Export_Daily_OHLCV_2018_Markets.mq5` or `Export_Candles_MultiTF.mq5`)
3. Confirm: `ShortHunt_6\XTIUSD.a_H1.csv` now starts from 2018
4. Then run a strategy scan on XTIUSD

---

### Step 8 — Run walk-forward validation on current portfolio

**Why:** The last formal walk-forward was run during development. The portfolio has changed (EURUSD added, GBPJPY Short disabled, USTEC/US500 upgraded). Need updated validation.

**What to do:**
- Run `work/generate_walk_forward_validation_report.py` with updated portfolio logic
- OR build a proper walk-forward test in `tests/` using the new modular structure

---

### Step 9 — Create `portfolio_backtest_v2.py` (refactored, layered)

**Why:** The current monolith mixes data loading, indicator calculation, signal generation, simulation, and reporting. This makes it impossible to swap out data sources or run live.

**What to do:**
- Refactor using the target architecture (see ARCHITECTURE.md)
- Create `portfolio_backtest_v2.py` that imports from `src/`
- Run both old and new side-by-side and confirm identical trade lists
- Only after confirmed identical: retire the old monolith

**Do NOT:** Delete `portfolio_backtest_full.py` until the new version is confirmed correct.

---

### Step 10 — Update PDF report to auto-generate from CSVs

**Why:** `generate_report.py` has hardcoded numbers from the last backtest run. If the backtest is rerun, the PDF must be manually updated — error-prone.

**What to do:**
- Load `portfolio_trades.csv` and `portfolio_equity.csv` inside `generate_report.py`
- Compute all statistics dynamically from the loaded CSVs
- Remove all hardcoded numbers from the PDF generator
- Verify: running `python portfolio_backtest_full.py && python generate_report.py` produces a correct, current report

---

## SHORT-TERM ROADMAP (weeks 1-4)

| Priority | Task | Status |
|---|---|---|
| 1 | `config.py` — centralize paths | TODO |
| 1 | `requirements.txt` | TODO |
| 1 | Folder structure (src/, tests/, reports/) | TODO |
| 2 | Unit tests: `sim()`, `portfolio_equity()`, D1 merge | TODO |
| 2 | Extract shared indicators module | TODO |
| 2 | Fix GBPJPY Short EA (set EnableGBPJPY_Short=false) | TODO |
| 3 | Export XTIUSD full 2018 data | TODO |
| 3 | `portfolio_backtest_v2.py` (clean refactor) | TODO |
| 3 | Updated walk-forward validation | TODO |
| 4 | Auto-generate PDF from CSVs | TODO |
| 4 | Signal log exporter (write signal to CSV on each scan) | TODO |

---

## MEDIUM-TERM ROADMAP (months 1-3)

### Databento integration

Replace MT5 CSV exports with professional Databento data:
1. Create `DataLoader` class with `source` parameter: `"csv"`, `"parquet"`, `"databento"`, `"mt5"`
2. Databento adapter fetches and caches to local Parquet files
3. Run backtest using Databento data and compare to MT5 CSV backtest
4. Resolve any discrepancies (timezone, session gaps, tick rounding)

### MT5 Python package execution (paper trading)

Replace MQL5 EAs with Python-driven execution:
1. Install `MetaTrader5` Python package
2. Create `src/execution/mt5_bridge.py`
3. Pull live H1 bars from MT5 Python API
4. Run strategy signal functions on live data
5. Call `mt5.order_send()` to place trades
6. Paper trading mode first (demo account, verify signals match backtest)

### Paper trading mode

Before going fully live:
1. Enable paper trading (demo account, but Python-driven)
2. Log every Python signal and every MT5 order
3. Compare Python signal list vs actual orders filled
4. Verify position sizes match expected `LotByRisk` calculation
5. Monitor for 2-4 weeks before considering live capital

### Live monitoring dashboard

A simple status page showing:
- Current open positions (symbol, side, entry px, current P&L)
- Portfolio equity (today's movement vs yesterday)
- Today's signals fired
- VPS connection status

Options: Streamlit dashboard (self-hosted), or simple HTML file written by Python

### Telegram/email alerts

Trigger alerts for:
- New trade entry
- Trade exit (TP/SL)
- Portfolio daily DD exceeds X%
- VPS disconnection
- Python bridge failure

Simple setup: `telegram-bot-api` or `smtplib` for email.

### Walk-forward testing (updated)

Run a proper rolling walk-forward with:
- 3-year training windows
- 1-year out-of-sample test windows
- Walk forward 6 months at a time
- Report: does each strategy survive every OOS window?

### Monte Carlo simulation

For each strategy:
1. Randomize trade order N=10,000 times
2. Report: 5th percentile MaxDD, 95th percentile final equity
3. Used to estimate "realistic worst case" for a given risk%

---

## LONG-TERM ROADMAP (months 3-12+)

### Stable live deployment

1. Switch from MQL5-driven to Python-driven execution
2. Run Python live engine 24/5 on personal PC (or light VPS)
3. MT5 terminal running in background for order execution
4. Python watchdog monitors MT5 connection and restarts if needed

### Portfolio optimization

After sufficient live trade data (100+ trades per module):
1. Compare live trade distribution to backtest distribution (KS test)
2. Re-optimize risk% allocations based on live data
3. Look for any IS/OOS degradation — if a module degrades for 6 months, reduce allocation

### Strategy expansion

**Next assets to hunt:**
- XTIUSD (crude oil) — data needed first (HIGH priority)
- XAGUSD (silver) — data likely in ShortHunt_6, check date range
- ETHUSD (Ethereum) — data likely in ShortHunt_6, check date range
- AUDUSD — decent for EMA reclaim strategies
- NZDUSD — small, correlated to AUD

**Do NOT add assets for diversity's sake.** Only add if a genuine backtested edge exists.

### Better reporting dashboard

A full reporting UI (Streamlit or Flask):
- Live equity curve (updates daily from MT5)
- Trade log searchable by date/symbol/strategy
- Module-level performance by month
- Comparison: backtest expectations vs actual results
- Drawdown monitor

### Automated validation pipeline

On every code change to strategy logic:
1. Run backtest automatically (CI/CD)
2. Compare output to baseline (trade count, SumR, PF within tolerance)
3. Fail if any metric degrades beyond threshold
4. Run unit tests
5. Alert if live EA and Python produce different signals on same historical bar

---

## INSTITUTIONAL IMPROVEMENT BACKLOG (LEAN/QuantConnect study, 2026-06-27)

Full analysis + rationale + adopt/adapt/ignore decisions: **`LEAN_INSTITUTIONAL_REVIEW.md`**.
Conclusion: **do NOT migrate to LEAN** (its continuous weight-rebalancing paradigm would break our
fat-tailed runner edge). But these ideas, ranked by ROI, are worth taking — **none touch strategy logic**:

| # | Idea | Bucket | Effort |
|---|---|---|---|
| 1 | ✅ **DONE (2026-06-27)** — **PSR / Deflated Sharpe** in the lab + `edge-research` gate. `src/research/psr.py` (stdlib only) + `tests/test_psr.py` (7/7); lab prints DSR reality-check + per-config PSR; `validate_edge.py` prints PSR. | High | Low–Med |
| 2 | ⏸️ **PARKED (2026-06-27)** — **Python↔MQL5 reconciliation**. Blocked: live demo log is 92k *tester* rows + only ~44 live rows (mostly `magic=0` test noise) and is polluted (issue #4). Unblock = scrub the cost log + let real live trades accumulate, then build. | High | Low–Med |
| 3 | ✅ **DONE (2026-06-27)** — **Stop-slippage / gap stress test**. `stress_slippage.py` (+ `tests/test_stress_slippage.py` 5/5); slip=0 self-check reproduces the live book. Finding: **edge/PF is slip-robust, drawdown is the sensitive axis** (71% of trades are stops; ~0.1×stop gap → SumR −17%, MaxDD_R −201→−246). | High | Low |
| 4 | ✅ **DONE (2026-06-27)** — **Auto-generated report** + LEAN-grade metrics. `portfolio_report_auto.py` (+ `tests/test_report_auto.py` 5/5) computes everything LIVE from the CSV artifacts (never hardcoded) → `outputs/portfolio_analytics.md` + `portfolio_metrics.csv`: PSR, monthly-R table, DD depth+duration, rolling Sharpe, per-module attribution (overall + by year). Headline reproduces the book (PF 1.55, DD −30.2%). Wiring these numbers into the reportlab PDF is the trivial remainder of Step 10. | High | Med |
| 5 | **Module correlation / exposure matrix** as standing telemetry | Medium | Low |
| 6 | **Portfolio circuit-breaker** (new-entry pause at hard DD; runners untouched) — operational ruin guardrail, not a backtest improvement | Medium | Med |
| 7 | **Margin / concurrent-exposure ceiling** enforced in the equity sim (`portfolio_equity_capped()` is the seed) | Medium | Med |
| 8 | **Single signal contract** (`Insight`-like record) + converge monolith onto the registry — = Step 9, shape confirmed by LEAN | Medium | Med |
| 9 | **Live spread-spike entry gate** (LEAN Spread Execution idea) | Nice-to-have | Low |
| 10 | **Consolidation utility** to replace bespoke D1/H4 merges | Nice-to-have | Low–Med |

**Settled rejects (documented decisions, not omissions):** trailing/break-even/profit-lock exits
(kill the runners — `exit-rules-rejected`); MeanVariance/BlackLitterman weighting (error-maximization on
thin modules); VWAP/StdDev execution (we have no market-impact problem); full LEAN migration.

### From the Collective2 / Myfxbook / Darwinex study (`PLATFORM_ANALYTICS_REVIEW.md`, 2026-06-27)

Track-record/analytics/risk platforms → juice is in METRICS, not strategies. **Trap: never mine their
leaderboards for edges (survivorship/hypothetical bias).** Candidates, ROI-ranked:

| # | Idea | Source | Bucket |
|---|---|---|---|
| A1 | ✅ **DONE (2026-06-27)** — **MAE/MFE per-trade excursion analysis** `mae_mfe.py` (capture-wraps `sim()`; `tests/test_mae_mfe.py` 4/4) → `outputs/mae_mfe_report.md` + per-trade CSV. Findings: e-ratio 1.74 (good entries); winners' MAE median −0.44R (stops have buffer, 21% dip past −0.75R); 40% of losers were up ≥+1R first; timeout give-back median +2.12R. Diagnostic only — confirms (with numbers) why we don't trail. | Myfxbook | High |
| A1b | ✅ **DONE (2026-06-27)** — **Equity-curve quality** in `portfolio_report_auto.py` (user-requested): linearity R², K-ratio (slope t-stat), Ulcer index, Sortino, gain-to-pain, % profitable months + per-module R²/K-ratio. Book: **R² 0.95, K-ratio 548, gain/pain 8.7, 76% profit-months.** | classic | High |
| A2 | **Per-module VaR + CVaR** in `portfolio_report_auto.py` (pair with the stress test — never VaR alone, our tails are fat) | Darwinex | Medium |
| A3 | **Hour/weekday/duration/long-short** breakdowns added to the auto-report | Myfxbook | Medium |
| A4 | **Connect demo account to Myfxbook** — free verified track record + dashboard (ops, no code) | Myfxbook | Medium |
| A5 | **"Divergence"** = theoretical-vs-actual P&L as a live headline metric (folds into the parked #2) | Darwinex/C2 | Medium |
| A6 | **Module health score + C2Star-style deploy gate** (rolls up avgR/PF/PSR/DSR/DD/VaR/corr) | C2/Darwinex | Nice |
| A7 | **Entry/exit ±1-bar perturbation** + **beta-to-underlying** robustness/honesty checks | Darwinex Os/Cs/Mc | Nice |

---

## PRIORITY RULES

When deciding what to work on next, use this priority order:

**1. CORRECTNESS**
A wrong backtest is worse than no backtest. A bug in `sim()` or `portfolio_equity()` invalidates all results. Fix correctness issues first, always.

**2. BACKTEST/LIVE CONSISTENCY**
The Python backtest and the MQL5 EA must produce the same signals on the same historical data. Any divergence between Python and MQL5 must be investigated and resolved before trusting live results.

**3. VALIDATION**
Don't trust a backtest without tests. Unit tests catch regressions. IS/OOS splits prevent overfit. Walk-forward testing reveals fragile strategies.

**4. CLEAN ARCHITECTURE**
Messy code doesn't cause wrong results — but it causes bugs, wastes time, and makes changes risky. Architecture cleanup comes after correctness and validation are secured.

**5. PERFORMANCE**
Python backtest runs in seconds. Performance optimization is not needed yet.

**6. NEW FEATURES**
New assets, new strategies, Databento, live trading — these are all valuable but come last. A new strategy added before the architecture is clean and tested just adds more technical debt.

---

## WHAT TO NEVER DO (regardless of what else is on the roadmap)

- Do not add a strategy to the live portfolio without IS+OOS backtest
- Do not remove spread/commission costs from any backtest
- Do not change the IS/OOS split (2023 is the fixed OOS start)
- Do not skip testing after a refactor — always re-run backtest and compare output
- Do not trust any "improved" backtest result without checking for lookahead bias
- Do not run live on real capital before paper trading validation
- Do not delete output files (`portfolio_trades.csv`, `portfolio_equity.csv`, `portfolio_audit_report_2026_06_23.pdf`)
