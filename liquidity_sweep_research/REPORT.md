# Liquidity Sweep Strategy — Research Report

**Status: CLOSED — REJECTED as a distinct, deployable edge.**
Research-only project. Completely isolated from the live portfolio; nothing here was or
will be integrated into live trading without a separate, explicit decision.

_Author: research engine · Date: 2026-06-25 · Universe: 9 CFD symbols, H1/D1, ICMarkets demo data._

---

## 1. Executive summary

We tested whether a **liquidity sweep** contains a systematic, after-cost, out-of-sample
edge across CFD markets. The work was run **falsification-first**: a variant is rejected
unless it survives realistic costs, an out-of-sample (OOS) hold-out, a contiguous parameter
plateau, and repetition across multiple assets.

**Result:** The liquidity-sweep hypothesis is **rejected as a distinct source of edge.**

- The **reversal/fade** interpretation (sweep then close-back-inside → fade) is **dead** on
  every level definition and every asset, in-sample and out-of-sample.
- The only variant that survived initial screening — **previous-day-high/low (PDH/PDL)
  breakout *continuation*** — was shown by a head-to-head control test to derive **most of its
  performance from trend-aligned breakout momentum, not from the sweep gate.** A naive
  prior-day breakout with *no* sweep logic is already weakly positive; the sweep filter adds
  only ~+0.03R and is inconsistent (it *hurts* on the single best asset, XAU).
- What remains is a **weak, trend-conditioned breakout tendency** (~+0.04–0.07R per trade
  ex-BTC), OOS-fragile (only 3–5 of 8 assets hold out-of-sample), and asset-inconsistent
  (negative on USDCAD; structurally broken on BTC). It is **not deployable as-is and is not a
  liquidity-sweep edge.**

**Recommendation: do not deploy. Do not integrate into the live portfolio.** The residual
trend/breakout signal could be studied separately as a momentum strategy, but that is a
different hypothesis and is out of scope for this (now closed) sweep project.

---

## 2. Mandate & falsification standard

The brief was explicit: *"Be ruthless. Try to prove that it does NOT work. Do NOT integrate
liquidity sweep strategies into the existing portfolio. Do NOT modify the live portfolio."*

A candidate had to clear **all** of the following to avoid rejection:

1. **Costs** — spread + commission deducted from every trade, expressed in R.
2. **Out-of-sample** — positive on data after the IS/OOS boundary (`2023-01-01`), not just in-sample.
3. **Parameter plateau** — the positive region must be a contiguous neighbourhood of the grid,
   not an isolated lucky cell.
4. **Multi-asset repetition** — must hold on a majority of independent markets, not one.
5. **Mechanism** — the *sweep-specific* logic must beat a naive control that lacks it.

Item 5 is the test most strategies of this kind fail, and it is the one that decided this report.

---

## 3. Data & universe

| | |
|---|---|
| Source | MetaTrader 5, broker candles, account `23009617 ICMarketsAU-Demo` |
| Symbols (9) | XAUUSD, US500, USTEC, BTCUSD, EURUSD, USDJPY, AUDJPY, GBPJPY, USDCAD (`.a`) |
| Timeframes | H1 (signal), D1 (HTF trend filter & PDH/PDL levels) |
| H1 history | 62k–178k bars/asset (e.g. EURUSD 177,785; XAUUSD 66,623) |
| IS / OOS split | IS < 2023-01-01 ≤ OOS |
| Exported by | `lsr/mt5_export.py` → `data/*.parquet`; audit in `results/export_audit.csv` |

**Cost model** (`config.py`, measured on the demo feed; USDCAD spread/commission flagged as
estimates pending live measurement). Round-trip cost converted to R per trade as
`(spread + commission_in_price) / stop_distance`. BTC carries a wide fixed spread (12.05) which
becomes material — see §7.

---

## 4. Methodology (no-lookahead, by construction)

- **Reference levels** (`lsr/levels.py`):
  - *Swing pivots* — a swing high/low at bar `t` is only **confirmed at `t+k`** (`PIVOT_K[H1]=3`);
    the active level at bar `i` uses only pivots confirmed at or before `i`.
  - *PDH/PDL* — the **previous completed day's** high/low, constant intraday, forward-filled
    across weekends. Uses only finished daily bars.
- **Sweep event** (`lsr/sweeps.py`): a **fresh** breach of the level by `> 0.10·ATR14` (the prior
  bar did not breach), then:
  - *reversal* — close back **inside** by `> 0.03·ATR14` → fade the break.
  - *continuation* — close **beyond** the level → trade with the break.
- **Naive control** (`detect_close_cross`): first **close beyond** the level, with **no** ATR
  excursion gate, no fresh-breach test, no buffer — i.e. a plain breakout. Used in §6.
- **Execution** (`lsr/backtest.py`): signal on closed bar `i`, **entry at next bar's open**.
  Stops: `sweep_extreme` (protective extreme ± 0.25·ATR) or `atr` (1.25·ATR). Targets: RR ∈
  {1.5, 2, 3}. Time stop: 48 H1 bars. **SL wins** on a same-bar SL+TP tie (conservative). Costs
  deducted into `r_net`.
- **HTF filter** `d1align`: take longs only when *yesterday's* D1 close is above its EMA50, shorts
  only below (no lookahead).
- **Faithfulness check:** the generalised detector was required to reproduce the original Stage 0
  swing-reversal event counts exactly. **It did, on all 9 assets** (see Stage 1 output).

---

## 5. Results

### Stage 0 — swing-pivot reversal (the original definition)
Negative expectancy and PF < 1 on **all 9 assets, IS and OOS.** Win rates ~33% (= RR2 breakeven;
costs tip it negative). Baseline `sweep_extreme|rr2|none` expectancy_r: XAU −0.044, US500 −0.060,
USTEC −0.085, BTC −0.327, EUR −0.066, USDJPY −0.110, AUDJPY −0.118, GBPJPY −0.098, USDCAD −0.173.
**Verdict: reversal-fade REJECTED.**

### Stage 1 — full matrix: {swing, PDH/PDL} × {reversal, continuation}
432 config-runs, 1,378,944 simulated trades (`results/stage1_*`).

| Level × Mode | Best config | OOS+ /9 | Median expectancy_r | Verdict |
|---|---|---|---|---|
| swing × reversal | atr·rr3·d1align | 5 | −0.043 | REJECT |
| swing × continuation | sweep_extreme·rr3·d1align | 3 | −0.041 | REJECT |
| PDH/PDL × reversal | atr·rr3·d1align | 3 | −0.088 | REJECT |
| **PDH/PDL × continuation** | **sweep_extreme·rr3·d1align** | **6** | **+0.069** | survives screening |

The PDH/PDL-continuation positive region is a **contiguous plateau** (`rr3 > rr2 > rr1.5`,
`d1align > none`, both stop methods agree) — the signature of a *possible* effect rather than a
single overfit cell. Ex-BTC, best plateau cell: median expectancy **+0.071R**, mean +0.046R, 7/8
assets full-positive, 5/8 OOS-positive. Per-asset OOS (best cell): XAU +57R (PF 1.40), US500 +49R
(1.29), AUDJPY +29R (1.19) carry it; USTEC/EURUSD ~flat-positive; **USDJPY strong IS but −25R OOS**
(overfit smell); GBPJPY flat-negative; **USDCAD negative throughout.**

### Stage 2a — the decisive control: sweep gate ON vs OFF
Identical levels/stops/RR/HTF/costs; only the sweep gate differs (`results/stage2_benchmark_H1.csv`).

- Sweep beats naive in **13/18 asset-cells**, median delta **+0.030R** (ex-BTC +0.034R).
- **But the naive breakout is itself weakly positive ex-BTC** (best cell +0.030R), and both
  detectors collapse to ≈0 without `d1align`+`rr3`.
- **On XAU — the strongest asset — naive beats sweep on both stop methods.**

→ The performance is **mostly trend-aligned breakout momentum**; the sweep gate is a small,
inconsistent add-on, **not** the source of edge. The "liquidity sweep as a unique mechanism"
claim is **falsified.**

### Stage 2b — slippage fragility (candidate cell, ex-BTC)
Median per-asset expectancy under added slippage (fraction of spread):

| slippage | 0.00× | 0.25× | 0.50× | 1.00× |
|---|---|---|---|---|
| median expectancy_r | +0.071 | +0.062 | +0.054 | +0.038 |
| assets OOS-positive (of 8) | 5 | 5 | 4 | 3 |

Survives costs+slippage on the **median** asset (wide RR3 stops keep slippage-in-R small), but
**OOS breadth is the weak point** and erodes as slippage rises.

---

## 6. Why the candidate is still rejected

Even the one survivor fails the standard as a *sweep* edge:

1. **Mechanism fails (§5 Stage 2a):** a no-sweep breakout captures most of it; the gate adds
   ~+0.03R and reverses sign on the best asset. The edge is trend/breakout, not the sweep.
2. **OOS-fragile:** only 3–5 of 8 assets (ex-BTC) hold out-of-sample, and that shrinks under slippage.
3. **Asset-inconsistent:** negative on USDCAD; structurally broken on BTC (§7).
4. **Regime-dependent:** entirely contingent on the D1 trend filter and wide RR3 targets — i.e.
   it is a long-trend/short-downtrend breakout, exposed to trend-regime risk, not a market-neutral
   structural edge.
5. **Multiple testing:** 432 (Stage 1) + 216 (Stage 2a) config-runs were evaluated. A +0.03–0.07R
   best-cell expectancy is within the inflation expected from a search this wide; it has **not**
   passed a Deflated-Sharpe / White reality-check, and on the evidence above it is not worth the
   spend to try.

---

## 7. Threats to validity & honest caveats

- **BTC cost pathology:** structure-based stops can be tiny relative to BTC's fixed spread (12.05)
  and gaps, so `cost_in_r` explodes and time-stop losses can exceed −1R (BTC continuation
  expectancy −1.5R; reversal −4.3R). BTC was **excluded** from the favourable read on this
  documented basis, **not** cherry-picked — its all-9 numbers are reported throughout. A proper
  re-judge would require a minimum-stop floor `max(structure, m·ATR, k·spread)`; not done here
  because BTC does not change the rejection.
- **USDCAD costs are estimates** (flagged in `config.py`); it is negative regardless, so this does
  not affect the verdict.
- **Demo-feed spreads** may be tighter than live; if anything this biases results *optimistically*,
  reinforcing the rejection.
- **No walk-forward / no multiple-testing correction** were run — deliberately, because the
  mechanism test (§5 Stage 2a) already removed the reason to pursue them.
- **Synthetic deep history** (some FX series begin in 1971) is broker-constructed; results are
  dominated by the modern, liquid period and the IS/OOS split sits well inside clean data.

---

## 8. Final recommendation

- **REJECT** the liquidity-sweep strategy family (reversal and continuation, swing and PDH/PDL)
  as a distinct, deployable edge.
- **Do not integrate into the live portfolio.**
- The residual *trend-aligned PDH/PDL breakout continuation* is a **momentum** phenomenon, not a
  sweep edge. If pursued, it must be reframed and validated as momentum on its own terms
  (multiple-testing correction, walk-forward, BTC stop-floor, cross-timeframe replication). That
  is a separate decision and a separate project.

### 8.1 Important: this residual is NOT a novel signal — the live portfolio already trades it
The research code is fully isolated from the live engine (imports nothing from it, writes nothing
to it). But the *concept* is **not** independent: the live source-of-truth (`portfolio_backtest_full.py`)
already contains **curated, per-asset** versions of this exact family —

| Live module | Concept | Line |
|---|---|---|
| `US500_PDL_Sweep` | D1 EMA50 bull + slope>0 + prev-day-low sweep → long | 579 |
| `BTC_PDL_Sweep_Long` | trend-filtered prev-day-low sweep reclaim → long | 700 |
| `BTC_H4PDH2_Short` | bear + prev-day-high rejection → short | 468 |
| `XAUUSD_InsideBreakout` | D1 bull + inside day + range-breakout continuation | 633 |
| `BTC_Momentum_Long` | D1 strong-green + breakout continuation | 692 |
| `EURUSD_FailedNR7_Short` | prev-day-high sweep + close-back-inside → short (reversal fade) | 399 |

This explains the research result: the **generic, all-asset** sweep/continuation is weak, whereas
the live portfolio trades only the **good per-asset pockets** of the same idea (PDL-sweep-long where
the asset trends; reversal-fade only on mean-reverting EURUSD). The tradeable part of this family is
already harvested in production. The generic residual therefore offers **nothing new to add** — it is
not an independent edge, and there is no case for a new module from it.

---

## 9. Reproducibility

All code is self-contained under `liquidity_sweep_research/` and imports **nothing** from the live
trading code.

```
liquidity_sweep_research/
├── config.py                 # universe, costs, OOS split, sweep gates
├── lsr/
│   ├── mt5_export.py         # fresh OHLCV export (symbol_select + retry/backoff)
│   ├── indicators.py         # ATR, EMA, confirmed swing pivots (no lookahead)
│   ├── levels.py             # swing + PDH/PDL reference levels (no lookahead)
│   ├── sweeps.py             # detect (Stage 0), detect_generic, detect_close_cross
│   ├── backtest.py           # next-bar entry, SL-wins, costs → r_net
│   └── metrics.py            # IS/OOS split, expectancy, PF, maxDD (R-based)
├── run_research.py           # Stage 0 (swing reversal)
├── run_stage1.py             # Stage 1 (full matrix + faithfulness check)
├── run_stage2_benchmark.py   # Stage 2a (sweep gate vs naive breakout)
└── results/                  # *.csv trade DBs + summaries + export_audit
```

Re-run (MT5 running for a fresh export; otherwise offline on the committed parquet):

```
python run_research.py --export     # Stage 0 (+ fresh data export)
python run_stage1.py                # Stage 1 matrix
python run_stage2_benchmark.py      # Stage 2a control
```

Outputs: `results/summary_H1.csv`, `results/stage1_summary_H1.csv` (432 runs),
`results/stage2_benchmark_H1.csv` (216 runs), and per-trade databases
`results/sweep_events_H1.csv`, `results/stage1_events_H1.csv` (1.38M trades).
