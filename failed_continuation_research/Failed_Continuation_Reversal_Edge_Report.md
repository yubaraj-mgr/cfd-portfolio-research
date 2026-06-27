# Failed-Continuation Reversal — Counter-Edge Research Report

**Status: WEAK BUT INTERESTING — not deployable as-is.** A small, real, no-lookahead short
edge exists after *objective* failure of the profitable USTEC continuation long, but it is
narrow, slippage-thin, target-specific, and **practically entangled with early-exiting the
original trade** (which is out of scope). Research-only; the live strategy is **never** modified,
filtered, or disabled.

_Author: research engine · Date: 2026-06-25 · Anchors: 4 profitable index modules · M15/H1/H4/D1, ICMarkets demo._

---

## 1. Executive summary

Question: when the **profitable** USTEC continuation long fails, is there a separate, diversifying
**short** edge? The original strategy was used only as an **event anchor** (entry time/price/stop —
never its outcome), with objective failure triggers on M15, counter entry on the next bar, full
costs/slippage, and an IS/OOS split. 131,922 counter-trades across 48 configs × 4 triggers.

**Headline:**
- A first version showed PF 2.3 / +0.36R — and that was a **lookahead bug** (the stop used the
  failed-rally peak computed *after* the trigger). Caught and fixed. **Trust only the fixed numbers below.**
- After the fix: triggers **A (no follow-through)** and **B (level rejection)** are **dead**
  (−0.065R, −0.086R). Only **C (structure break)** and **E (exhaustion)** survive, and **only with a
  "target = the original trade's stop level."** A generic short with a fixed RR target *loses*.
- Best honest config **C·atr1.5·orig_sl·t16**: **+0.106R**, PF 1.30, win 61.5%, OOS +259R
  (OOS PF 1.56), n=3,057. Positive in 7/9 years pooled, and **all 9 years on USTEC_EMA20_Reclaim**.
- It is **negatively correlated with the original** (−0.28) and wins 66% of the time the original loses.

**Why it is still not deployable:** the edge is **not** a general reversal. It is specifically a
**stop-cascade to the original stop cluster** (Osler-type) — it only pays when price runs to ≈P−S.
And the counter fires *while the original long is still open and failing*, so on a netting account
running it = **closing the original early** (forbidden), and on a hedging account it merely **offsets
the original's own loss**. So most of its "diversification" is mechanically a hedge/early-exit of the
source strategy's losers — not an independent new alpha. **Verdict: weak but interesting; do not
deploy; one walk-forward + randomized-entry control would settle it, but expected value is low.**

---

## 2. Exact live USTEC example found (MT5 source of truth)

| Field | Value |
|---|---|
| Position / order | `6752034` (open deal `4906387`, close deal `4907688`) |
| Symbol / direction | USTEC.a **BUY** 0.10 lot |
| Entry | **29553.5** @ 2026-06-24 15:00:00 (broker time) |
| SL / TP | **29398.1** / 30485.91 (≈ RR 6.0; stop = 155.4 pts) |
| Strategy / magic | **`USTEC_EMA20_Reclaim_Long`**, magic **26230101** |
| Outcome | hit **SL** at 16:11:37 → −15.55 (−1R), ~1h11m after entry |

Entry and SL match the screenshot to the cent. **Note:** magic `26230101` is an **MQL5 EA**, not the
Python engine (9900xx) — so an EA is still trading USTEC on this demo. Reported only; not touched.

---

## 3. Original profitable strategy identified

`USTEC_EMA20_Reclaim` — H1 EMA20 dip-and-reclaim long in a D1 uptrend (RR≈6). From the source-of-truth
ledger (`portfolio_trades.csv`) it and the other anchor modules are **all profitable**:

| Module | Trades | Orig expectancy_R | Orig sum_R |
|---|---|---|---|
| USTEC_EMA20_Reclaim | 3,769 | +0.256 | +963 |
| USTEC_NR7_Short | 959 | +0.403 | +386 |
| US500_NR7_Short | 1,073 | +0.368 | +395 |
| US500_PDL_Sweep | 161 | +0.476 | +77 |

The live example is a **normal −1R loser from a +0.256R strategy** — exactly as the brief framed it.

---

## 4. Why the original strategy should not be changed

It is profitable (+0.256R/trade, +963R). The −1R example is ordinary variance — at ~38% win rate and
RR≈6, long strings of small losses are *expected and required* for the math to work. Adding a failure
filter would remove losers **and** the winners that share the same early-failure look, almost
certainly lowering net expectancy. This project therefore treats the original as an immutable anchor.

---

## 5. Definition of failed-continuation reversal

After an original entry, if an **objective** failure condition becomes visible from closed candles
only (no use of the original's eventual result), take the **opposite** direction on the next M15 open,
stop beyond the failure structure, target the original stop level or a fixed RR, with a time stop.
For longs → counter **short**; for shorts → counter **long** (mirrored).

---

## 6. Objective failure triggers tested (M15, no hindsight)

| Trig | Definition (long anchor; mirrored for shorts) | Window |
|---|---|---|
| A | fails to reach +0.25R **and** closes below the entry bar low | ≤12 bars |
| B | closes back below the entry/reclaim level P | ≤12 bars |
| C | rolls over (lower high) **and** closes below the last confirmed M15 swing low | ≤16 bars |
| E | entered >1.5·ATR from H1 EMA20 (exhaustion) **and** closes below M15 EMA20 | ≤16 bars |

All triggers use only data up to the trigger bar; counter entry = next M15 open.

---

## 7. Counter-strategy rules

- Entry: next M15 open after the trigger bar.
- **Stops:** `peak` (failed extreme as-of trigger ± buffer) or `atr1.5` (1.5·ATR from the completed
  trigger bar). Buffer = max(0.10·ATR, 2·spread). *(The v1 `peak` used a post-trigger extreme = lookahead; fixed.)*
- **Targets:** fixed 1R / 2R, or **`orig_sl`** = the original trade's stop price (P−S for a long).
- **Time stops:** 16 or 32 M15 bars. SL wins same-bar ties. Costs (spread+commission) in R; slippage stress.
- IS < 2023-01-01 ≤ OOS.

---

## 8. Results by trigger type (after lookahead fix)

| Trigger | Best config | n | win% | exp_R | PF | OOS_sum | OOS_PF | Verdict |
|---|---|---|---|---|---|---|---|---|
| A no-follow-through | atr1.5·orig_sl·t16 | 2,270 | 52.3 | **−0.065** | 0.86 | −72 | 0.85 | **DEAD** |
| B level rejection | atr1.5·orig_sl·t32 | 4,704 | 47.6 | **−0.086** | 0.84 | −218 | 0.81 | **DEAD** |
| C structure break | atr1.5·orig_sl·t16 | 3,057 | 61.5 | **+0.106** | 1.30 | +259 | 1.56 | weak-positive |
| E exhaustion | atr1.5·orig_sl·t16 | 965 | 68.7 | **+0.073** | 1.26 | +50 | 1.52 | weak-positive |

**Pooled across all configs, every trigger is negative** (A −0.085, B −0.120, C −0.024, E −0.010).
The positive numbers live **only** in the `orig_sl`-target configs of C and E. A and B — the "obvious"
failure reads — have **no opposite edge**; a failed continuation does **not** generally reverse.

---

## 9. Results by session (best config C·atr1.5·orig_sl·t16)

| Session (broker EET≈) | n | win% | exp_R | PF | OOS_sum |
|---|---|---|---|---|---|
| ny_pm (NY afternoon) | 626 | 77.3 | **+0.273** | 2.45 | +87 |
| off-hours | 293 | 71.7 | +0.175 | 1.74 | +22 |
| overlap (London PM/NY AM) | 853 | 62.8 | +0.097 | 1.28 | +91 |
| asia | 752 | 49.5 | +0.041 | 1.09 | +61 |
| london | 533 | 52.0 | **−0.021** | 0.96 | −2 |

The edge is a **US-session phenomenon** (NY afternoon, overlap). London is flat/negative. Consistent
with US-index liquidity and late-US-session mean reversion.

---

## 10. Results by regime (best config)

| D1 regime | n | win% | exp_R | PF | OOS_sum |
|---|---|---|---|---|---|
| mid (ADX 20–25) | 749 | 65.3 | +0.166 | 1.53 | +115 |
| trend (ADX>25) | 1,212 | 62.8 | +0.129 | 1.37 | +84 |
| range (ADX<20) | 1,096 | 57.4 | +0.040 | 1.10 | +59 |

**Notably, it is NOT a range/chop edge** — it is weakest in range and strongest in mid/trend. So this
is *not* "the original chops out in a range"; it is a stop-run that works in directional regimes too.

---

## 11. Results by asset / anchor module (best config)

| Module | n | win% | exp_R | PF | OOS_sum |
|---|---|---|---|---|---|
| USTEC_EMA20_Reclaim | 1,926 | 60.5 | **+0.131** | 1.36 | +203 |
| USTEC_NR7_Short | 496 | 65.1 | +0.103 | 1.32 | +18 |
| US500_NR7_Short | 561 | 61.3 | +0.040 | 1.12 | +35 |
| US500_PDL_Sweep | 74 | 62.2 | **−0.022** | 0.94 | +3 |

It is **mainly a USTEC effect.** US500 is flat-to-negative. The live example's exact strategy
(USTEC_EMA20_Reclaim) carries it.

---

## 12. IS/OOS robustness (best config C·atr1.5·orig_sl·t16)

Year-by-year expectancy_R: 2018 +0.03 · 2019 +0.06 · 2020 −0.01 · 2021 +0.11 · 2022 −0.07 ·
2023 +0.20 · 2024 +0.10 · 2025 +0.23 · 2026 +0.24. **Positive 7/9 years** (negative 2020 small, 2022
−0.07); clearly **stronger post-2022** (OOS +259 vs IS +66 — OOS-heavy, a mild recency flag).

On **USTEC_EMA20_Reclaim alone**, it is **positive in all 9 years** (+0.04 to +0.29) — the most
robust slice. The pooled negative years come from the other (US500/NR7) modules.

---

## 13. Slippage / cost sensitivity (best config)

| Added slippage | 0.00× | 0.25× | 0.50× | 1.00× spread |
|---|---|---|---|---|
| expectancy_R | +0.106 | +0.095 | +0.083 | +0.060 |
| OOS sum_R | +259 | +246 | +234 | +209 |

Survives, but thins ~45% by a full extra spread. It is a **small** edge with real cost sensitivity.

---

## 14. Correlation versus the original strategy (best config)

- **corr(original R, counter R) = −0.28** (negative — the diversification property the brief wanted).
- Counter expectancy when the **original LOST**: **+0.192** (n=2,812); when the original **WON**: **−0.879** (n=245).
- **P(counter wins | original lost) = 0.66.**
- **92% of counter-C trades fire on originals that go on to lose** — i.e. the structure-break trigger
  strongly (but legitimately, no-lookahead) selects failing originals.

---

## 15. Combined portfolio impact (and the decisive caveat)

The counter fires **while the original long is still open and losing**, and its target (P−S) is the
**original's own stop level**. Therefore:

- On a **netting** account, opening the counter short **reduces/closes the original long** — i.e. it
  *is* an early exit of the original, which the brief explicitly forbids touching.
- On a **hedging** account, you hold both; the counter's gain (≈P→P−S) **offsets** the original's
  loss (entry→SL) on that trade. Net effect ≈ "the original's losers bleed less."

So the measured "diversification" is **largely a mechanical hedge/early-exit of the source strategy's
own losers**, not an independent new return stream. As a *standalone* short (run without the original,
on its own sizing) it is the thin +0.06–0.11R edge above — real but small, narrow, and US-session/
USTEC-specific. Rough scale: ~+30–50R/year on USTEC, vs the original's +963R lifetime.

---

## 16. Top candidate configurations

| Rank | Config | n | exp_R | PF | OOS_sum | OOS_PF |
|---|---|---|---|---|---|---|
| 1 | C · atr1.5 · orig_sl · t16 | 3,057 | +0.106 | 1.30 | +259 | 1.56 |
| 2 | C · atr1.5 · orig_sl · t32 | 3,057 | +0.103 | 1.27 | +242 | 1.47 |
| 3 | E · atr1.5 · orig_sl · t16 | 965 | +0.073 | 1.26 | +50 | 1.52 |
| 4 | E · atr1.5 · orig_sl · t32 | 965 | +0.074 | 1.26 | +47 | 1.46 |

Plateau across **time-stop** (16≈32) and across **modules/years on USTEC** — but **NOT across target**
(only `orig_sl` works) or fully across stop (`atr1.5` > `peak`). The target-specificity is the main fragility.

---

## 17. Rejected configurations

- **Triggers A and B** — negative in every config. A failed continuation does not generically reverse.
- **Fixed-RR targets (1R, 2R)** on C and E — **negative** (C·atr1.5: 1R −0.065, 2R −0.097 vs orig_sl +0.105).
  This is the key control: a *generic* short at the trigger loses; only running to the **stop cluster** pays.
- **`peak` stop** (now correctly computed) — weaker than `atr1.5` (the v1 ranking was a lookahead artifact).
- **US500_PDL_Sweep counter** — negative. **London/Asian sessions** — flat/negative.

---

## 18. Final verdict

**WEAK BUT INTERESTING — not a deployable independent diversifier.**

- It is **not dead**: there is a small, real, no-lookahead short edge (+0.06–0.11R after costs) after
  *structure-break* or *exhaustion* failure of a USTEC continuation long, in US sessions, robust across
  9 years on USTEC_EMA20_Reclaim, and negatively correlated (−0.28) with the original.
- It is **not a general "fade the failure" edge**: triggers A/B are dead and fixed-RR targets lose. The
  effect is specifically a **stop-cascade to the original stop level** — consistent with FX
  microstructure (Osler: clustered stops beyond entry levels drive cascades), now observed on the
  *failure* side.
- It is **practically entangled with early-exiting the original** (§15): on a netting account the
  counter *is* an early exit; on a hedging account it offsets the original's own loss. So most of its
  portfolio value is a hedge of the source strategy's losers, not new alpha — and it brushes against the
  one thing the brief forbids (touching the original).
- It is **narrow and thin**: target-specific, USTEC-specific, US-session-specific, ~45% slippage erosion,
  OOS-heavy (recency flag), and we already caught one lookahead bug here — so trust is earned, not assumed.

**Recommendation: do not deploy.** Catalogue the mechanism (stop-cascade to prior-trade stop clusters)
as a genuine, literature-consistent finding, but treat the "counter-strategy" as what it mechanically is
— an early-exit/hedge of the original's losers — which is out of scope.

---

## 19. Next steps (only if the user wants to pursue it)

1. **Randomized-entry control** — short at a random M15 bar in the same window/session (no structure
   break) with the orig_sl target. If that is *also* positive, the C-trigger adds nothing and this dies.
2. **Walk-forward** (rolling IS/OOS) to confirm the post-2022 strength is not a single regime.
3. **Execution reality** — decide netting vs hedging; if netting, reframe explicitly as an *early-exit
   study of the original* (requires the user to lift the "don't touch the original" constraint).
4. **Independent sizing test** — run the C/E short on its own account/risk, measure standalone Sharpe and
   true combined-equity smoothing vs simply not trading it.
5. Only after 1–2 pass should triggers D (wick) / F (range-trap) and other indices (US30/GER40) be added.

Reproduce: `python failed_continuation_research/run_failed_continuation_reversal_research.py`
(anchors from `portfolio_trades.csv`; M15/H1/H4/D1 in `failed_continuation_research/data/`).
Outputs: `counter_trades.csv` (131,922 rows). **No live files are touched.**
