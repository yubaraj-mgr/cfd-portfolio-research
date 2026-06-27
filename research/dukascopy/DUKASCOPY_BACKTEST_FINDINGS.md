# Dukascopy Deep-History Backtest — Findings

**Date:** 2026-06-28
**What:** the FULL current 21-module book (strategy logic UNCHANGED) run on **Dukascopy** candle data
(second broker) over **2000→2026** — a robustness check + the deep history IC Markets (2018-only) can't show.
**Scripts:** `fetch_dukascopy_portfolio.py` (data) → `run_dukascopy_portfolio.py` (engine, redirected I/O).
Canonical IC Markets results untouched. Outputs in `research/dukascopy/output/`.

**Data depth (Dukascopy):** EURUSD/AUDJPY/GBPJPY/USDCHF → 2000, Gold → 2004, Indices → 2011 (M15 2015),
USDJPY → 2018, BTC → 2021. So the deep years (2000–2011) are carried mainly by FX + gold; the full book
phases in by ~2018.

---

## Headline
| | IC Markets (2018–2026) | **Dukascopy (2000–2026)** |
|---|---|---|
| Span | 8.5 yrs | **26.4 yrs** |
| Trades | 15,449 | **27,518** |
| Profit factor | 1.55 | **1.33** |
| Win rate | 27% | 23% |
| Sum R (net) | 6,332 | **7,256** |
| Survived 2008 GFC? | (no data) | **YES (2008 PF 1.41, +196R)** |

**The edge is broker-independent and holds over a quarter-century** — that's a strong validation. PF is
lower (1.33 vs 1.55) mainly because the deep history includes a rough patch the recent window never showed
(below). *(Ignore the $3.1B "final equity" — uncapped-compounding fantasy; R and PF are the real signals.)*

## The per-year story (the part IC Markets data HID)
```
2005-2011  STRONG   PF 1.18-1.98   (2007 +726R, 2008 +196R THROUGH the GFC, 2010 +431R)
2013-2017  DROUGHT  PF 0.75-1.00   (2013 -149R, 2015 -213R; ~ -430R over 5 flat/losing years)
2018-2026  STRONG   PF 1.13-2.16   (the IC Markets era — 2022 +746R, 2024 +1108R, 2025 +1821R)
```

## The two findings (both matter)

### ✅ 1. Robustness — PASS
The book makes money on a **completely different broker's price feed**, over **26 years**, and **survived
the 2008 financial crisis** (2008 PF 1.41). The 2018–2026 Dukascopy years roughly match the IC Markets
profile. This is real evidence the edge is **not an IC-Markets-data artifact** — it's a genuine,
regime-driven momentum edge.

### ⚠️ 2. Regime reality check — the humbling, valuable part
**2013–2017 was a ~5-year drought** (PF 0.75–1.0, roughly −430R cumulative). Our book is
momentum/breakout/trend — and 2013–2017 was a low-volatility, range-grinding, central-bank-pinned regime
that is *hostile* to momentum. **The IC Markets window (2018–2026) only shows favorable regimes**, so it
flatters the strategy. The deep history proves the book **can go multiple years flat-to-down** when the
regime turns against momentum.

This doesn't break the edge — it **calibrates expectations**: the ~31% drawdown floor we see in 2018–2026
is *not* the worst case. A 2013–2017-style multi-year grind is the realistic bad scenario to size for.

## Caveats (so the numbers aren't over-read)
- **Server time** may differ between brokers → session-timed modules (ORB 16–17h, JPY hour-windows) may
  misalign on Dukascopy. The book still works overall, so the *core* edge holds, but per-module session
  comparisons aren't clean.
- **Cost model** is IC Markets' spreads (avg 0.046R/trade here) applied to Dukascopy prices; close enough.
- **Indices/BTC** are CFDs with different underlying adjustments; deep FX/gold is the cleanest signal.
- Deep years (2000–2011) run on fewer modules (FX/gold); not the full 21-module book.

## Conclusion
**Two wins:** (1) a strong **broker-independent, 26-year, through-the-GFC validation** of the edge; and
(2) a crucial **risk lesson** — recent performance is partly regime-favorable, and a 2013–2017-style
multi-year momentum drought is the realistic worst case to plan for (sizing, expectations, drawdown
tolerance). Both are exactly what a deeper backtest is supposed to surface. The deep Dukascopy data is
captured and reusable for any future stress/validation work.
