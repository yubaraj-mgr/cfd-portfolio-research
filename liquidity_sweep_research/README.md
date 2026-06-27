# Liquidity Sweep Strategy Research (institutional, research-only)

**Independent of the live portfolio.** Imports nothing from the live trading
code, never modifies it. The strategy must *earn* inclusion through evidence.

## Research protocol (falsification-first)
- Try to prove sweeps do **not** work. A result is only "an edge" if it:
  1. survives realistic **costs** (spread + commission already in `r_net`; cost-stress later),
  2. holds **out-of-sample** (IS < 2023, OOS ≥ 2023),
  3. is **stable across a parameter neighbourhood** (not a lone hotspot),
  4. repeats across **multiple assets** (not one lucky symbol).
- Breadth is controlled: the test matrix is huge, so significance is judged with
  **multiple-testing correction** (Deflated Sharpe / Bonferroni) + OOS gating —
  not raw "best backtest" picking. (Correction harness = later stage.)

## Layout
```
config.py              assets, timeframes, real cost model, IS/OOS split, sweep params
lsr/mt5_export.py      fresh OHLCV export from MT5 (own connection) -> parquet
lsr/indicators.py      ATR, EMA, confirmed swing pivots, no-lookahead reference levels
lsr/sweeps.py          sweep-event detection (definition #1; more plug in here)
lsr/backtest.py        next-bar entry, stop methods, RR/time exits, cost model, sim
lsr/metrics.py         expectancy, PF, max DD, IS/OOS, streaks
run_research.py        H1 vertical slice across all 9 assets -> event DB + summary
data/                  exported candles (parquet)
results/               sweep_events_*.csv, summary_*.csv, audits, reports
```

## Run
```
cd liquidity_sweep_research
python run_research.py --export     # export H1+D1 from MT5, then run the slice
python run_research.py              # re-run on cached export
```

## Status / staged roadmap
- [x] Stage 0: isolated framework + MT5 export + **verified H1 slice** (def #1, stop×RR×HTF grid, all assets), event DB + IS/OOS metrics.
- [ ] Stage 1: more sweep definitions (PDH/PDL, PWH/PWL, equal highs/lows, sessions, fractal).
- [ ] Stage 2: entry models A–F, more stops, more exits (ATR trail, structure, MA, time, opposite-signal).
- [ ] Stage 3: full HTF-alignment study (every TF pair) — the primary research question.
- [ ] Stage 4: all timeframes M1–H4 (+ M45 by resampling; not MT5-native).
- [ ] Stage 5: robustness — walk-forward, Monte Carlo, cost/slippage/swap sensitivity, randomised execution.
- [ ] Stage 6: statistical profile (session/weekday/month/volatility-regime), portfolio diversification vs live book.
- [ ] Stage 7: institutional PDF reports + final ruthless include/reject recommendation.

## Known caveats
- **M45** is not an MT5-native timeframe → must be resampled from M5/M15 (flagged).
- **USDCAD** cost inputs are estimates until live-measured.
- Volume in FX/CFD is broker-specific → activity proxy only, not used as proof.
