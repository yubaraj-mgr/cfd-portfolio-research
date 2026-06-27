# US-Session ORB-Long (Indices) — Edge Discovery & Validation Report

**Date:** 2026-06-27
**Origin:** GitHub strategy hunt (`GITHUB_HUNT_REPORT.md`) → the one candidate that cleared every gate.
**Status:** **INTEGRATED into the live Python book 2026-06-27** (user-approved) as `USTEC_ORB_Long`
+ `US500_ORB_Long`, RR5 / 1.25×ATR / **20-bar hold** / 0.25% risk each. New book: **PF 1.55, MaxDD
−30.2% (down from −30.9%), N 15,449.** MQL5 EA `Indices_ORB_Session_Breakout_EA.mq5` built + headless
parity-proven (count within 0.5% of Python). **Not yet on the VPS** (user's manual migrate step).

**Hold = 20 (5h) is deliberate — a 7th gate.** A time-stop sweep showed longer holds earn MORE
standalone avgR (48-bar/12h = 0.170 vs 0.136) but go overnight and LOSE the negative book-correlation
that is ORB's entire value → the 12h variant WORSENED portfolio DD (−30.9%→−33.2%) and dropped Ret/DD
below baseline. So the hold is fixed at 20 to keep ORB intraday and uncorrelated. Standalone-optimal
≠ portfolio-optimal.

---

## 0. What it is
A **session Opening-Range Breakout, long only, on indices** (USTEC + US500):
- **Opening range (OR):** the high of the M15 bars in **16:00–17:00 server time** (= the US cash
  equity open, 9:30 ET — located empirically: range spikes to ~2.2× the daily average there).
- **Entry:** during **17:00–21:00**, when an M15 bar **closes above the OR high**, enter the **next
  bar's open** (no-lookahead). **One trade per day.**
- **Stop:** **1.25 × ATR14**. **Target:** **RR 5** (TP = 5 × stop). **Long only** (shorts rejected).
- Built and judged in our engine (`sim` next-bar-open + SL-wins, `apply_costs`, `portfolio_equity`).

## 1. Why it was pursued
The GitHub hunt found **no magic edge** — but flagged session breakouts as a family we *don't* run.
Two new candidates were tested in our engine: US-session ORB and London Breakout. **London Breakout
was rejected** (EURUSD long was a textbook recency mirage: −0.17 train / +0.26 forward; the rest thin).
**US-session ORB-long on indices survived** and then cleared five further gates below.

## 2. Methodology
| Item | Setting |
|---|---|
| Data | `CandleExports_2018` M15, 2018-01 → 2026-06 |
| Entry | close-of-bar breakout signal → **next-bar open**. No lookahead (OR window fully precedes breakout window, same day). |
| Stop / Target | 1.25×ATR14 / RR5 (both swept — see §4–5) |
| Costs | `apply_costs` — spread/stop_dist deducted into `r_net` (USTEC 0.97, US500 0.41 price-units) |
| Holdout | **train ≤2022 / test 2023-24 / forward ≥2025** (3-block; forward untouched) |
| Survivor | avgR>0 in all three blocks, min samples (train≥30, test≥15, fwd≥8) |
| Portfolio test | whole book through the real engine; $3,000 base, per-module fixed risk |

## 3. The six gates — all cleared

### Gate 1 — Screening (3-block holdout)
ORB-long survives on **USTEC, US500, and gold**; shorts mostly fail. The index longs are positive in
**all three blocks and balanced** (train ≈ test, forward NOT inflated) → not a recency mirage.

### Gate 2 — Session-window robustness (PLATEAU, not pinned)
Sweeping the OR anchor 15:00→17:00 (net of costs): **USTEC all 5 windows survive (avgR 0.14–0.24);
US500 4 of 5 survive** (only the 15:00 edge window fails on a −0.02 test block). A smooth plateau, not
a magic hour. *(Integrity check: the 16:00 window = 0.136 net, exactly matching the screening run.)*

### Gate 3 — Redundancy / correlation (genuinely ADDITIVE)
| ORB book | vs same-asset modules (monthly-R corr) | vs WHOLE BOOK |
|---|---|---|
| USTEC ORB-long | D1EMA50 +0.09, NR7 −0.14 | **−0.18** |
| US500 ORB-long | NR7 −0.20, PDL −0.06 | **−0.24** |
Return correlation is **near-zero with same-asset modules and NEGATIVE with the whole book** — the
opposite of the gold-M15 trap (which was ~1.0 correlated). ORB makes money when the book is flat/down.

### Gate 4 — Portfolio impact (improves the book)
| scenario | N | PF | SumR | MaxDD% | Ret/DD |
|---|---|---|---|---|---|
| Baseline (Book C) | 12,895 | 1.61 | 5,963 | −30.9% | 193 |
| + ORB @0.10% | 15,449 | 1.55 | 6,332 | −30.6% | 207 |
| + ORB @0.25% | 15,449 | 1.55 | 6,332 | **−30.2%** | **210** |
Adds **+369R (+6.2%)**, **lowers drawdown** (more ORB risk → *less* DD, the signature of real negative
correlation), lifts **Ret/DD 193→210**. PF dips 1.61→1.55 = expected thin-edge dilution (same as the
validated USTEC re-add). A genuine **diversifier**, not added risk. *(Ignore the $-return column — the
uncapped-compounding fantasy.)*

### Gate 5 — RR robustness (smooth plateau; RR5 earned)
RR swept 2→10: avgR **rises RR2→RR5 then plateaus flat RR5–10**, all survive. Peak **RR5 (USTEC) /
RR6 (US500)**, interior, not boundary-pinned. Unlike gold (which wanted ever-higher RR), ORB
*plateaus* at ~RR5 → **RR5 is the efficient pick** (captures the full edge, highest win rate).

### Gate 6 — Stop robustness (1.25× verified, boundary peak rejected)
Stop swept 0.75×→3.0× ATR at RR5: all survive. avgR rises toward *tighter* stops, peaking at **0.75×**
— but that peak is **boundary-pinned** (edge of range), a **geometry change** (tighter stop at fixed
RR = closer absolute target = a different strategy), and **cost/R doubles** (0.104 at 0.75× US500 =
fragile to slippage). **1.25× ATR is the robust, defensible choice** (solid avgR, moderate cost, book
consistency). Honest note: **1.0× ATR** is a mild non-overfit improvement (avgR 0.155/0.185) if ever
desired. Same conclusion as the gold stop-sweep: don't chase the boundary peak.

## 4. Honest limitations
1. **Low-octane.** Net avgR ~0.13–0.15R, ~37% win at RR5 — a *thin* edge (PF ~1.3 standalone), like
   USTEC's existing modules. Its value is the **negative correlation / DD reduction**, not raw R.
2. **DD improvement is modest** (~0.3–0.7pp). It does NOT solve the ~31% floor (that floor is the gold
   momentum engine); it nudges it the right way while paying R.
3. **Session-time dependence.** OR anchored to 16:00–17:00 server. ET vs EU DST shift by ~3 weeks/year
   makes the exact open wobble ±1h; the window-robustness plateau covers this, but a live EA must map
   the session correctly (the broker is the same that produced the CSVs, so it should hold).
4. **Shorts rejected** — long only. **Gold ORB-long** survived screening but is thinner/recency-leaning
   → excluded; indices only.
5. **No walk-forward / Deflated-Sharpe** run. The 3-block holdout + 5 robustness gates are the bar
   cleared; walk-forward remains optional hardening before any larger sizing.

## 5. Recommendation
**Validated as an `add-module` candidate (not deployed):**
- **USTEC_ORB_Long** + **US500_ORB_Long**, long only, **16:00 OR window**, breakout 17:00–21:00,
  **1.25×ATR stop, RR5**, one-per-day, **0.10–0.25% risk** (0.25% gave the best Ret/DD).
- Expected book effect: **+~6% R, MaxDD −30.9%→−30.2%, Ret/DD 193→210, PF 1.61→1.55** (thin-edge
  dilution offset by drawdown reduction).
- If deployed: Python source-of-truth first (`add-module` skill) → mirror to an MQL5 EA (`mql5-parity`
  skill: the OR is a session-time range, breakout = close>OR_high, 1.25×PyATR stop, RR5) → headless
  parity → user re-migrates the VPS. **None of this is started.**

**Do NOT** deploy the shorts, the gold ORB, the 0.75× stop, or any RR>5 (no benefit).
