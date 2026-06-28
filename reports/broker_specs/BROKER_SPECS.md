# Broker contract specs — IC Markets (ICMarketsAU-Demo), verified live

**Extracted:** 2026-06-28, directly from the MT5 terminal logged into **ICMarketsAU-Demo**
via `DumpSpecs.mq5` (reads `SymbolInfoDouble` for each symbol → `Common\Files\broker_specs.csv`).
Raw dump preserved in-repo: [`ic_markets_au_demo_specs.csv`](ic_markets_au_demo_specs.csv).

These are the **real, live** minimum lot sizes — not assumed. Every capital
calculation in the book is built on these numbers.

## The numbers that matter

| Symbol (IC `.a`) | Min lot | Lot step | Contract size | Tick value / size | **$ risk per min-lot move** |
|---|---:|---:|---:|---|---|
| **XAUUSD.a** (gold) | **0.01** | 0.01 | 100 oz | 1.0 / 0.01 | **$1.00 per $1 gold move** (0.01 lot = 1 oz) |
| **US500.a** (S&P)   | **0.10** | 0.10 | 1 | 0.01 / 0.01 | **$0.10 per index point** (0.10 lot) |
| **USTEC.a** (Nasdaq)| **0.10** | 0.10 | 1 | 0.01 / 0.01 | **$0.10 per index point** (0.10 lot) |
| **BTCUSD** (bitcoin)| **0.01** | 0.01 | 1 BTC | 0.01 / 0.01 | **$0.01 per $1 BTC move** (= $1 per $100) |
| **EURUSD** | 0.01 | 0.01 | 100 000 | 1.0 / 0.00001 | ≈ **$0.10 per pip** (micro lot) |
| **USDCHF** | 0.01 | 0.01 | 100 000 | 1.28 / 0.00001 | ≈ **$0.13 per pip** |
| **USDJPY** | 0.01 | 0.01 | 100 000 | 0.638 / 0.001 | ≈ **$0.064 per pip** |
| **AUDJPY** | 0.01 | 0.01 | 100 000 | 0.638 / 0.001 | ≈ **$0.064 per pip** |
| **GBPJPY** | 0.01 | 0.01 | 100 000 | 0.638 / 0.001 | ≈ **$0.064 per pip** |

> **Indices are the constraint.** US500.a / USTEC.a have a **0.10** minimum lot (10× coarser
> than gold/FX's 0.01) and each 0.10 lot = $0.10/point. That coarseness — combined with the
> tiny 0.05 % risk on USTEC_NR7_Short — is what sets the book's hard floor. (Note: IC's 0.10 is
> still 10× *finer* than Dukascopy's 1.0 index minimum.)

## Key derivations (so we never re-query)

- **$ per 1.0 price unit, per 1.0 lot** = `tick_value / tick_size`
  (gold = 100, FX-major = 100 000, JPY ≈ 638, indices = 1, BTC = 1).
- A trade **sizes cleanly** when `ideal_lots = (capital × risk%/100) / (stop × $/pricept/lot) ≥ vol_min`.
- **Per-module capital floor** = `vol_min × stop_dist × ($/pricept/lot) ÷ (risk%/100)`.

Full per-module floor table (median/p75/p90 stop): [`capital_floors.csv`](capital_floors.csv),
recomputable any time with `python compute_floors.py` (needs only the two in-repo CSVs — no terminal).

## Symbols NOT on IC (returned NOT_AVAILABLE)
`USA500.IDX`, `USATECH.IDX`, `US100.cash` — those are **Dukascopy / other-broker** names used
only in the cross-broker parity check. On IC the live index symbols are `US500.a` / `USTEC.a`.

## Re-extract (if specs ever change)
1. Log the MT5 terminal into the target account.
2. The compiled `DumpSpecs.ex5` lives in `…\MQL5\Experts\` — run it once on any chart (or via
   the Strategy Tester) → writes `Common\Files\broker_specs.csv`.
3. `cp` that file over [`ic_markets_au_demo_specs.csv`](ic_markets_au_demo_specs.csv) and re-run
   `compute_floors.py`.
