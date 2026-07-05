# Gold Macro (real-rates / dollar) edge — FALSIFICATION (2026-07-05)

**Question:** is there a tradeable, NON-momentum gold edge from REAL RATES (DFII10 10y TIPS) + the
DOLLAR? Daily gold 2006-2026 + FRED, no-lookahead (macro lagged 1d). Scripts: `gold_macro.py`
(hypothesis scan) + `gold_macro_gauntlet.py` (kill tests on the one survivor, MACRO-B).

## VERDICT: REJECT — real mechanism, but it's de-risking, and the risk dial does it BETTER
The mechanism is genuine (gold vs real-rate corr -0.25, vs USD -0.35) but **CONTEMPORANEOUS, not
predictive** — corr(gold, YESTERDAY's rate move) = -0.02, so there is NO tradeable timing alpha from
the rate signal. The only interesting candidate was **MACRO-B** = "hold gold only when the real rate
is below its 200d MA" (easy-money regime), which appeared to halve gold's drawdown (-44.6% -> -24.9%)
and pay the drought. The gauntlet killed it as an edge:

- **[TEST 1 — the decider] Constant 50%-gold (no timing at all) beats it on BOTH metrics:** Sharpe
  0.69 / maxDD -24.6% vs MACRO-B 0.61 / -24.9%. The DD "halving" is just 50%-less-exposure; the macro
  timing actively COSTS ~0.08 Sharpe (flips out on good days too). MACRO-B does beat RANDOM
  same-exposure timing (91st pct) -> a whisper of real skill, but it loses to the dumbest de-risking.
- **[TEST 4] Parameter-fragile:** L=150/200 ~ok (Sharpe 0.69/0.61) but L=250/300 COLLAPSE (Sharpe
  0.37-0.49, DD back to -40%). Not a robust plateau.
- **[TEST 5] Sharpe DROPS vs buy-hold in BOTH halves** (0.60->0.53, 0.80->0.70) — timing is net
  negative for risk-adjusted return in every sub-period.
- Passes only the weak gates: not solely the 2013-15 window (delete-a-regime OK), DD lower in every
  era — but those are consistent with "just holding less," not skill.

**Lesson (confirms the desk law):** even a REAL macro mechanism (gold genuinely trades off real
rates), tested honestly, loses to simply holding less gold. Want half the gold drawdown? **Turn the
global risk dial to 0.5x** — same DD cut, BETTER Sharpe, no FRED dependency, no overfit lookback.
The lever is CAPITAL / GLOBAL RISK SIZING, not filters. Consistent with [[risk-sizing-drought-stress]],
[[gold-winloss-filter-rejected]], [[gold-meanrev-null]]. Do NOT deploy a gold macro/rate filter.
Note: the real-rate REGIME is still fine as *context* (gold's worst DDs cluster in rate-tightening),
just not as a tradeable overlay that beats the dial.
