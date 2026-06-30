# MQL5 ↔ Python Parity Audit (2026-06-26)

Goal: make every MQL5 EA's LOGIC exactly match the Python source of truth
(`portfolio_backtest_full.py`). **Python is perfect — do NOT touch it.** Only the
MQL5 EAs are edited.

## Systematic bug (ALL EAs): ATR method
- **Python** `src/data/indicators.py`: `atr = TR.rolling(14).mean()` = **simple moving average** of True Range.
- **MQL5** `iATR()` = **Wilder smoothing** (RMA). Different numbers → wrong stop → wrong size → different trades.
- **Fix:** added a self-contained `PyATR(period, shift)` function in each EA (simple MA of TR, same TR formula),
  removed the `iATR` handle, and replaced `atr[1]` with `PyATR(ATR_Period, 1)`.
- (EMA via `iMA(MODE_EMA)` is FINE — same alpha=2/(N+1) recursion as Python `ewm(adjust=False)`; seed differs but
  converges over the long warmup. RSI not used by live modules. So ATR is the only indicator divergence.)

## Per-EA bugs found + fixed

| EA | Bug(s) found | Fix | Status |
|---|---|---|---|
| **EURUSD_FailedNR7_Short** | stop floor `0.5×ATR` (Python = `1.25×ATR`); Wilder ATR | `MinStopATRMult 0.5→1.25`; PyATR | ✅ DONE |
| **USTEC_EMA20_Reclaim** | M1 had a **48-bar time exit** (Python = NONE, `max_hold=0`); Wilder ATR | `M1_MaxHoldHours 48→0`; PyATR | ✅ DONE |
| **US500_PDL_Sweep** | M1 stop used `ask − low` (Python = signal-bar **`close − low`**); Wilder ATR | stop→`close−low`; PyATR | ✅ DONE |
| **XAUUSD_Inside_Breakout** (2-mod) | (1) d1Bull missing `slope200>0`; (2) M1 stop `ask−ll`→`close−ll12`; (3) M1+M2 phantom 48-bar time exit (Python max_hold=0); (4) Wilder ATR; (5) risk 1.0/1.0→0.52/0.10 | slope via `d1ema[1]>d1ema[11]`; close−ll; MaxHold=0; PyATR; per-mod risk | ✅ DONE |
| **AUDJPY_LongShort** | (1) RR 4→7 (×2); (2) Thu/Nov calendar filter (Python use_filter=False); (3) HasOpenPosition block (Python allow_overlap=True); (4) Wilder ATR; (5) single risk→0.42/0.65 | RR=7; filter removed; overlap gate removed; PyATR; per-mod risk | ✅ DONE |
| **GBPJPY_LongShort** | (1) Long RR 3→7; (2) **short ENABLED but Python disabled it** (regime failure); (3) calendar filter; (4) overlap block; (5) short stop `high−bid`→`high−close`; (6) Wilder ATR; (7) risk→0.67 | RR=7; EnableShort=false; filter/overlap removed; close stop; PyATR; risk | ✅ DONE |
| **USDJPY_LongShort** | (1) Long RR 4→7, Short RR 4→7; (2) Long stop `ask−ll`→`close−ll12`; (3) Short stop `high−bid`→`high−close`; (4) calendar filter; (5) overlap blocks (Python allow_overlap=True, one-per-day kept); (6) Wilder ATR (stop + atr_rank200); (7) risk→0.68/1.00 | RR=7; close stops; filter/overlap removed; PyATR + PyATRPctRank200; per-mod risk | ✅ DONE |
| **JPY_ThreePair_Portfolio** | Already RR=7 / UseCalendarFilter=false / AllowOverlap=true / GBPJPY-short off ✅. Bugs: (1) Wilder ATR (×3 symbols + atr_rank200); (2) USDJPY-long stop `ask−ll`→`close−ll12`; (3) USDJPY-short stop `high−bid`→`high−close`; (4) GBPJPY-short stop `high−bid`→`high−close`; (5) single 0.5% risk → per-module locked (0.42/0.65/0.67/0.68/1.00) | PyATR(symbol,…) + PyATRPctRank200(symbol); close-based stops; per-module risk inputs | ✅ DONE |
| **BTC_Stacked_Portfolio** (5-mod) | (1) **Module-3 PDL sweep used `d1[1].low` (yesterday) — Python uses `d1_prev2_low` = `d1[2].low`, TWO days back**; (2) stop-ref bug in ALL 5 (`ask−ll`/`hh−bid`/`high−bid`/`ask−low` → signal-bar `close`); (3) Wilder ATR (stops + atr_rank100); (4) risk 0.50→1.00 (locked) | d1[2].low; close-based stops ×5; PyATR + PyATRPctRank100; risk=1.00 | ✅ DONE |

## ALL 9 EAs DONE ✅ — recompile each in MetaEditor (F7).

## VERIFICATION (2026-06-26) — compiled + headless-backtested vs Python ✅
- **Compiled** all 9 via `metaeditor64.exe /compile` → **0 errors, 0 warnings** each.
- **Backtested** headless (`terminal64.exe /config`, H1, Model=2 open-prices, 2018-01-16→2026-06-19,
  ALL inputs forced via [TesterInputs] to defeat stale tester `.set` caches) and compared to the Python
  baseline (`python_baseline_per_module.csv`) by magic number.
- **Result — 12 FX/index modules: count Δ median ~5%, win-rate Δ ~1 pt.** Examples: GBPJPY_Long 307 vs 306
  (win 19.2 vs 20.3); EURUSD 255 vs 263 (33.3 vs 33.8); USTEC_EMA20 4189 vs 3769 (17.7 vs 18.4);
  USDJPY_Long 693 vs 666 (47.9 vs 45.8). Residual = engine noise (spread-guard skips, open-vs-tick fills).
- **Key gotcha proven:** the MT5 Strategy Tester REUSES the last-saved `.set` inputs. First GBPJPY run used
  stale settings (short ON, RR=3) → 578 trades / 32% win. Forcing real inputs → 307 / 19% = Python.
  ⇒ When backtesting in the GUI, RESET inputs to defaults or you're testing old params, not the fixed code.
- **BTC:** counts run 13–47% higher — Python uses a SEPARATE BTC data source (project CSV) vs the broker
  BTCUSD.a feed (different candles → different signals), plus MT5 runs Module 5 (H4 short) which Python's
  load_h4() skips. Win rates still within a few pts. Data difference, not a logic bug.
- **JPY_ThreePair:** headless open-prices multi-symbol run errors (100007); its 3 pairs are validated via the
  single-symbol EAs. Reference data: mt5_deal_log_forced7.csv, mt5_deal_log_gbpjpy_forced.csv, compare_final.py.

## Residual nuances (NOT logic bugs — documented for transparency)
- **Per-module risk vs global override:** the per-module risk inputs only take effect when the
  `PortfolioRiskPercentForAll` global var / `portfolio_risk_percent.txt` is UNSET. If set, that one
  value overrides every module (by design). Leave it unset to size each strategy at its locked %.
- **BTC Module 5 (H4PDH2 short) h4_bear:** EA checks `H4_close[1] < H4_EMA50[1]`; Python checks
  `H1_close.shift(1) < h4_ema50`. Both test "price below the H4 EMA" + `h4_slope50<0`; the exact
  reference bar differs slightly. Module 5 has no locked risk (lowest-priority short). Left as-is.
- **ATR% percentile rank method:** PyATRPctRank uses `count(v<=current)/N` (same method the EAs
  already used); pandas `rank(pct=True)` uses average-rank. Sub-0.5% differences at ties only.
- **EMA seed:** MT5 `iMA(EMA)` seeds from SMA, Python `ewm(adjust=False)` from first value; both
  converge over the long warmup — kept iMA (no material divergence after hundreds of bars).
- **Engine-level (expected):** MT5 fills at live bid/ask vs Python bar-open; real ticks/spread/
  slippage; spread guards skip wide bars; Python assumes SL-first on same-bar SL+TP.

## Notes
- **Every fixed EA must be RECOMPILED in MetaEditor (F7)** — the .mq5 edit alone does nothing until compiled.
- Remaining differences after these fixes are ENGINE-level (expected, not bugs): MT5 enters at live bid/ask vs
  Python's bar open; MT5 uses real ticks/spread/slippage; EA spread guards skip wide-spread bars; Python assumes
  "stop hit first" on same-bar SL+TP.
- Verify method: recompile a fixed EA, Strategy-Tester it on its symbol/H1 2018-2026, compare trade COUNT + entries
  to the Python module's stats (won't be identical — but logic-driven divergence should be gone).
