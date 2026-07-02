# PORTFOLIO Results — H1 Compression Breakout Runner v1.0 (spec sec 24)

Engine: `research/breakout_runner/engine.py` (approved; run reproduced byte-identical
2026-07-02). Trades: `research/breakout_runner/out/trades_PORTFOLIO_A_CM2_0.25pct.csv`.
Summary JSON: `out/summary_PORTFOLIO_A_CM2_0.25pct.json`. Analysis:
`research/breakout_runner/report_portfolio.py`. Assumptions/tie-breaks: `ASSUMPTIONS.md`.

## Config (spec-exact)

- All 8 symbols, Version A (enter next H1 open), base risk **0.25%**, equity **$12,000
  compounding**, 2018-01-01 -> 2026-06 (actual per-symbol coverage below).
- Caps: max 2 concurrent, max 0.50% total initial open risk, 1 trade/symbol, Net Regime
  Score selection with the exact spec tie order.
- Base cost model **CM2** (conservative: max(real, snapshot) spread + 0.5x-spread slippage +
  commission + swap); CM0/CM1/CM1-noswap/CM3 reported alongside (same trade list; the
  equity path compounds CM2).
- Data honesty: BTCUSD genuine H1 only from **2023-05**, USDJPY from **2022-10** (vendor
  files are daily-granularity before that — trimmed, see ASSUMPTIONS.md sec 1). NAS100 /
  US500 from 2013, others full.

## Headline (section 26), all cost models

3,278 trades from 4,405 accepted signals (1,032 blocked by caps, 95 min-lot skips).
Avg duration 14.8h (median 5h, 9.5 H1 bars).

| metric | CM0 gross | CM1 real | CM1 no-swap | **CM2 conservative** | CM3 stress |
|---|---|---|---|---|---|
| total R | **+267.2** | +97.1 | +121.6 | **-131.1** | -469.5 |
| expectancy R/trade | +0.082 | +0.030 | +0.037 | **-0.040** | -0.143 |
| win rate | 23.0% | 22.8% | 22.6% | 22.5% | 21.7% |
| avg win R | +2.23 | +2.19 | +2.23 | +2.16 | +2.13 |
| avg loss R | -0.56 | -0.61 | -0.60 | -0.68 | -0.77 |
| profit factor | 1.19 | 1.06 | 1.08 | **0.92** | 0.76 |
| max DD (R) | -48.0 | -71.1 | -66.4 | **-153.6** | -475.1 |
| max DD % (approx, 0.25%/R fixed-frac) | ~-12% | ~-18% | ~-17% | **-32.9% (exact, compounded)** | >-100% |
| max win / loss streak | 6 / 31 | 6 / 31 | 6 / 31 | 6 / 31 | 6 / 31 |
| max time underwater | 537 d | 901 d | 760 d | **2,950 d (8.1 yr, never recovered)** | 3,089 d |
| best year | 2020 +58.6 | 2020 +42.4 | 2020 +45.6 | 2020 +19.3 | 2020 -14.5 |
| worst year | 2019 -5.7 | 2019 -36.0 | 2019 -31.9 | 2019 -81.5 | 2019 -148.6 |

**CM2 equity path: $12,000 -> $8,460 (-29.5%), max DD -32.93%** (trade-close granularity;
true intrabar DD deeper). Equity peaked 2018-05-28 at $12,416 and NEVER made a new high in
the remaining 8.1 years of the test.

### Yearly R by model

| year | gross | CM1 | CM2 | CM3 |
|---|---|---|---|---|
| 2018 | +38.9 | +14.7 | -22.9 | -78.7 |
| 2019 | -5.7 | -36.0 | -81.5 | -148.6 |
| 2020 | +58.6 | +42.4 | +19.3 | -14.5 |
| 2021 | +47.8 | +28.1 | +7.0 | -25.5 |
| 2022 | +12.5 | +0.9 | -13.8 | -36.6 |
| 2023 | +44.9 | +23.0 | -3.9 | -45.5 |
| 2024 | +32.9 | +11.0 | -19.0 | -61.1 |
| 2025 | +40.8 | +23.3 | +0.1 | -33.0 |
| 2026H1 | -3.5 | -10.3 | -16.4 | -26.1 |

### Monthly R (CM2 base model)

| year | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2018 | +6.3 | -8.1 | +5.5 | +3.6 | +4.3 | -14.8 | -14.7 | +1.8 | +1.9 | +6.1 | -15.8 | +1.0 |
| 2019 | -18.3 | -11.0 | -8.0 | -19.4 | -5.8 | +10.9 | +0.7 | -9.7 | -5.8 | +0.3 | -13.3 | -2.2 |
| 2020 | -10.6 | +2.8 | +11.7 | +6.1 | +2.7 | +2.3 | +4.8 | -4.8 | -1.0 | +14.9 | +1.0 | -10.5 |
| 2021 | -1.6 | +5.7 | -4.1 | -7.4 | +5.3 | -5.3 | +1.6 | +2.4 | +1.4 | +0.8 | +1.9 | +6.4 |
| 2022 | -9.2 | +1.5 | +12.4 | +6.0 | +6.5 | -13.0 | -11.6 | -0.7 | -15.0 | +0.5 | +6.3 | +2.6 |
| 2023 | +0.7 | -6.5 | +11.5 | -2.2 | -3.3 | +2.5 | +1.9 | -20.3 | -0.5 | -0.7 | +10.0 | +3.1 |
| 2024 | +7.6 | -6.2 | -15.2 | -7.7 | -9.2 | +4.5 | +10.8 | -2.4 | -8.3 | -9.3 | +23.6 | -7.3 |
| 2025 | -3.7 | -5.8 | -0.3 | +21.8 | -3.5 | -15.0 | -13.9 | +4.5 | +4.0 | +22.6 | -8.9 | -1.7 |
| 2026 | -5.0 | -10.3 | +8.3 | +4.7 | -9.2 | -5.0 | | | | | | |

(gross monthly grid in `report_portfolio.py` output / summary JSON.)

### Long vs short (CM2 base; gross in parentheses)

| side | trades | win rate | total R CM2 | PF CM2 | total R gross | PF gross |
|---|---|---|---|---|---|---|
| long | 2,140 | 23.4% | -74.1 | 0.93 | (+193.6) | (1.21) |
| short | 1,138 | 20.7% | -57.0 | 0.91 | (+73.6) | (1.15) |

Both sides positive gross, both negative net-of-CM2. No side is salvageable on its own.

### Exit reasons

fakeout_exit 1,133 (34.6%) / stop 833 / runner_trail 526 / be_stop 450 / time_stop 328 /
partial+runner 8. Only 534 trades (16.3%) ever fired the +3R partial-runner machinery that
carries all the P&L.

## How often the caps bound

- **1,032 of 4,405 accepted signals (23.4%) were blocked at entry by the caps.** At 0.25%
  risk the 0.50% total-risk cap and the max-2-positions cap are the SAME constraint
  (2 x 0.25 = 0.50), so no separate attribution exists at base risk.
- A position was open **49.1%** of calendar time; of that open time, **33.0%** had both
  slots full (the state in which every new signal is rejected).
- Additionally 95 signals were min-lot skips (USOIL 1-barrel / index 0.10-lot floors at
  small stop-adjusted sizes on $12K x 0.25%).

## Which symbols dominated selection

| symbol | raw signals | trades taken | share | contest wins* | R gross | R CM2 |
|---|---|---|---|---|---|---|
| USOIL | 1,054 | 525 | 16.0% | 94 | +37.6 | **-145.9** |
| US500 | 1,186 | 508 | 15.5% | 217 | +45.1 | -24.4 |
| NAS100 | 1,149 | 508 | 15.5% | **376** | +34.6 | -10.3 |
| EURUSD | 976 | 506 | 15.4% | 89 | +29.1 | -5.4 |
| XAUUSD | 969 | 441 | 13.5% | 132 | +42.3 | +15.3 |
| GBPJPY | 810 | 403 | 12.3% | 74 | +24.8 | +1.7 |
| USDJPY | 388 | 189 | 5.8% | 56 | +9.0 | +2.1 |
| BTCUSD | 383 | 198 | 6.0% | 24 | +44.7 | +35.8 |

*Contest wins = state-free same-hour multi-signal contests (1,062 contested hours, 2,286
signals) ranked by Net Regime Score then tie order — NAS100 dominates head-to-heads; the
indices + USOIL dominate the flow. USDJPY/BTCUSD low counts are mostly a DATA artifact
(genuine H1 only from 2022-10 / 2023-05).

Key decomposition: **USOIL alone is -145.9R of the -131.1R CM2 total** (its CM2 friction =
1.5 x 0.12 spread on a tiny 0.69-avg stop = 0.35R average cost per trade, 525 trades).
Ex-USOIL the portfolio is +14.9R CM2 over 8.5 years on 2,753 trades — statistically
indistinguishable from zero. BTCUSD (+35.8R CM2) is the only meaningful net-positive
sleeve, but it is 3.1 years of data, 198 trades, and coincides with the 2023-25 crypto
bull — classic recency/regime-luck profile, not evidence.

## Desk-context extra: monthly-R correlation vs the live book

Vs the honest deep ledger `research/dukascopy/output/portfolio_trades.csv` (r_net, monthly
sums, 2018-01 -> 2026-06 grid, zero-filled):

| basis | Pearson | Spearman |
|---|---|---|
| breakout gross vs live | +0.164 | +0.106 |
| breakout CM2 vs live | +0.161 | +0.118 |
| both-active months only (n=102) | +0.161 | — |

**Read this carefully before calling it a diversifier.** The monthly correlation is low
(~+0.16), but that does NOT make it a new edge: (1) it is a compression-BREAKOUT
trend-continuation system — mechanically the same momentum family as ~95% of the live
book, just on H1 with heavy filters; the low correlation comes mostly from its own
cost-noise, not from an independent return source; (2) a strategy that is **net NEGATIVE
after conservative costs has no diversification value at any correlation** — adding a
-0.04R/trade bleed can only dilute the book. The correlation question is moot for
deployment.

## Verdict (portfolio, Version A)

1. Positive expectancy before costs? Yes — +0.08R/trade, PF 1.19, entirely ordinary for a
   momentum-breakout book (compare live book deep PF 1.19).
2. Survives realistic costs (CM1)? Barely — +0.03R/trade, PF 1.06, worst year -36R, and
   the whole margin sits inside the swap/spread estimation error. Not investable margin.
3. Survives CM2 conservative? **No. PF 0.92, -131R, equity -29.5%, underwater 8.1 years
   from month 5 of the test to the end.** CM3 stress: destroyed (PF 0.76).
4. Caps bound 23% of signals and the portfolio still failed — the caps are not the
   problem, the per-trade edge-after-cost is.
5. USOIL is the single biggest garbage sleeve after costs (-146R CM2, avg 0.35R/trade
   friction on a 0.69 stop); the H1 stop is simply too tight for its spread. Indices bleed
   moderately; only BTCUSD is net-positive and that is 3 years of bull-market data.
6. New edge or momentum costume? **Momentum costume.** Same family, worse execution
   surface (H1 stops too tight for real spreads — the exact failure mode that killed the
   gold short and the NR7 filter). The +0.16 monthly correlation is cost-noise, not an
   independent edge.
7. Tradable live at 0.10-0.25%? **No. Do not deploy.** The spec's own conservative cost
   model kills it; the honest desk answer is the null.

Robustness (sec 28), regime buckets (sec 27), failure analysis (sec 29) and Version B
comparisons are per-symbol deliverables — this file covers the portfolio run (sec 24/26).
