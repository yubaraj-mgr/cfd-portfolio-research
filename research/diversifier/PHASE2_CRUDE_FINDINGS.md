# Phase 2 — Crude Oil (WTI + Brent) Edge Test: FINDINGS

**Date:** 2026-06-27
**Data:** `research/diversifier/crude_data/` — Dukascopy WTI (`LIGHT.CMD`) + Brent (`BRENT.CMD`),
H1/H4/Daily, **2018-01 → 2026-06** (50k H1 bars), pulled via `fetch_crude.py`.
**Script:** `research/diversifier/crude_scan.py` (→ `crude_scan.csv`)
**Result:** **PROMISING but NOT deployable — WATCHLIST.** The diversification *thesis is confirmed*
(crude is genuinely uncorrelated with our book and the one surviving config *lowers* drawdown — the
signature we want), but the specific edge is statistically weak (DSR 0.25, flat test block, short-only).

---

## What we ran
Trend/breakout families (Donchian 20/48-bar breakout trend-aligned, + EMA50 reclaim/reject), long &
short, on WTI + Brent H1, through the source-of-truth sim with a **conservative 0.05 crude spread**
(~0.10R). 18 pooled configs, full gate stack with the **correlation-to-book gate** front and centre.

## The two findings

### ✅ Finding 1 — crude is GENUINELY UNCORRELATED (thesis confirmed)
**Every one of the 18 configs has monthly-R correlation with our book in [−0.17, +0.06]** — i.e.
near-zero across the board. Crude really does trade on its own driver (OPEC/oil), independent of our
stocks/gold/FX book. This is exactly what Phase 1's range-fades could NOT deliver, and the whole reason
we chased crude. **The neighbourhood is right.**

### ⚠️ Finding 2 — but only ONE marginal edge, and it's statistically weak
- **1 of 18 survives** the 3-block holdout: **Donchian-48 breakdown SHORT, RR3** — n=1390, avgR +0.090,
  **train +0.140 / test +0.002 / forward +0.053**, corr **−0.052**.
- **Portfolio impact (the good part):** adding it moves **MaxDD −30.2% → −29.8% / −29.5% / −29.3%** at
  0.10 / 0.25 / 0.50% risk — **drawdown goes DOWN as risk rises** (the ORB diversifier signature), PF
  1.55 → 1.52 (thin-edge dilution, expected).
- **The catch:** **DSR = 0.25** (no config ≥ 0.90) — after multiple-testing correction it's not robust;
  the **test block is ~flat (+0.002)**; it's **short-only**; and WTI≈Brent are ~the same instrument, so
  the pool isn't two independent assets. This is a marginal, regime-leaning edge, not a clean one.

---

## Verdict: WATCHLIST (dig deeper before deploy — do NOT deploy the donch48_S config)
This is the **strongest diversification signal of the campaign** — better than the squeeze (+0.245 corr,
worsened DD) and the range-fades (anti-correlated but net-negative). Crude uniquely gives **uncorrelation
+ DD reduction** at once. But the *edge itself* hasn't cleared our bar (DSR 0.25, flat test). Deploying
the single surviving config would be exactly the multiple-testing trap the DSR gate exists to stop.

**The right read:** crude is the correct *market*, and a thin uncorrelated crude sleeve could lower the DD
floor IF we find a *robust* crude edge. The naive Donchian/EMA grid only grazed it. Worth a proper
crude-specific hunt before concluding.

## If we pursue it (next crude dig)
- Treat **WTI and Brent separately** (real independence/travel check, not pooled).
- Broaden entries (ATR-compression breakout, pullback-continuation, session/overnight, D1 regime filters)
  and demand **DSR-clear + consistent across all 3 blocks** (not a flat test block).
- Test long & short separately — crude's downtrends (2018-20, 2022+) carried the short; confirm it's not
  just the 2020 crash.
- **Stress the cost** — we used 0.05; crude spreads widen on inventory/OPEC days. Re-run the slippage gate.

---

## Phase 2b — DEEP crude hunt (`crude_deep.py`): NULL on H1

Ran the deeper hunt that the section above prescribed: **WTI and Brent scanned SEPARATELY**, broader
entries (Donchian + EMA50 pullback + low-vol/ATR-compression breakout) **with a D1 regime filter**, long &
short, DSR + a **travel test (must survive BOTH WTI and Brent)** + per-year + cost stress. **40 configs.**

**Result: no robust crude edge on H1.**
- **3 survivors total, but 0 survive on BOTH WTI and Brent** (the travel test) → the first pass's
  `donch48_S` "winner" was a **pooling artifact** carried by one benchmark; separated, it doesn't travel.
- **DSR ≥ 0.90 = 0.** Best anywhere = 0.435 (Brent low-vol-48 short, but **n=119** — ~14 trades/yr, too thin).
- The surviving configs are **asset-specific** (WTI xor Brent), small-sample, or DSR-weak. None clears
  travels + DSR + consistency.

**This kills the marginal Phase-2 signal honestly.** The deeper, more rigorous pass — which fixed every
flaw of the first — found nothing deployable.

---

## Phase 2c — FULL BRUTE FORCE (the whole strategy lab): DEFINITIVE NULL

Ran the **entire** `strategy_lab_h1d1.py --family all` on WTI and Brent — every family the lab has
(EMA reclaim/reject, PDL sweeps, breakouts after daily events, low-vol breakouts, the FULL mean-reversion
suite — RSI/stretch/shock/consecutive/VWAP/gap fades, and seasonality).

| Benchmark | Configs | trend / MR / seasonality | DSR ≥ 0.95 | Best DSR |
|---|---|---|---|---|
| WTI   | **4,398** | 2492 / 1798 / 108 | **0** | 0.577 |
| Brent | **4,179** | 2480 / 1595 / 104 | **0** | 0.508 |

**~8,577 strategies, every family, both crude benchmarks, and NOT ONE clears DSR ≥ 0.95.** Plenty look
profitable (high test_avgR) — but that's precisely the multiple-testing illusion DSR exists to catch: with
4,000+ tries you are *guaranteed* lucky-looking small-sample winners (test_n 10–32). The benchmark
"best-of-N luck" Sharpe alone is ~0.33; nothing beats it convincingly.

*Note: lab screen is GROSS (no spread). Crude's ~0.10R cost would only lower these further.*

**The single most consistent config** (best DSR on BOTH benchmarks): `d1ema200 24h breakout long after
strong_red_1 RR2` — a **buy-the-dip-in-an-uptrend** (D1-EMA200 bull + 24h breakout the day after a strong
down day), DSR 0.58 (WTI) / 0.51 (Brent), n≈45–52. Closest thing to a real crude edge, but **below bar,
small-sample, gross → not deployable.** If crude is ever revisited, start there.

## Final decisions (crude)
- **CRUDE EDGE: CLOSED — NULL.** The full brute force (~8,500 configs, every family, both benchmarks)
  found **no robust, DSR-clearing edge.** Crude is genuinely **uncorrelated** with our book (kept as a
  fact; data captured 2018→now, reusable) but has **no harvestable edge** by our deployment standard.
- **Thesis CONFIRMED & kept:** crude is genuinely **uncorrelated** with our book (valuable to know; data
  captured 2018→now, reusable).
- **Harvestable edge on H1: NULL.** No robust crude trend/breakout/low-vol edge that travels + clears DSR.
  **Do NOT deploy any crude config.**
- **One remaining angle:** crude **D1/H4 swing trend-following** — the classic home for commodity trend
  edges and the *least* cost-sensitive timeframe (big ATR stops). A reasonable final probe before closing.
- **Otherwise:** move to **Phase 3 (calendar/overnight)**. Broader campaign lesson holding firm:
  *uncorrelation is available (range-fades, crude) but robust positive-expectancy uncorrelated edges are
  scarce — our existing book likely already captures most of the harvestable edge.*
