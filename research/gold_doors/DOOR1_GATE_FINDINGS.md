# Door-1 GATE on the H1 gold book — FALSIFICATION (2026-07-05)

**User idea:** "Let Door 1 (daily 55d breakout) run first. Only ACTIVATE the H1 gold modules when
Door 1 is winning (hit TP); DEACTIVATE when Door 1 hits SL. Keep toggling." A regime GATE on the
live gold book, driven by an external causal signal (daily breakout outcomes).

Tested on the REAL frozen H1 gold ledger from `assemble()` (no refit). Two readings:
- **GATE-A (literal toggle):** state ON after a Door-1 WIN-exit, OFF after a LOSS-exit, persists.
- **GATE-B (charitable regime):** H1 ON only while a Door-1 long is live.
No-lookahead: gate state at each H1 `entry_dt` uses only Door-1 exits that closed strictly before it.
Scripts: `door1_gate.py` (build) + `door1_gate_gauntlet.py` (kill battery).

## Headline (ret/DD in % of $12k, fixed sizing)
| book | n | ret | maxDD | MAR | PF |
|---|---|---|---|---|---|
| UNGATED gold | 9,957 | 423.8% | **−110.4%** | 3.84 | 1.32 |
| **GATE-A** (toggle) | 4,961 | 312.8% | **−27.6%** | **11.32** | 1.51 |
| GATE-B (live-only) | 5,336 | 284.5% | −68.4% | 4.16 | 1.40 |

GATE-A survived every cheap kill — and that is exactly why it needed the hard one:
- **Not lookahead** (causal state), **not curve-fit** (MAR 7.6–13.9 across Door-1 45/55/65 × ATR
  1.5/2.0/2.5), **not fragile timing** (MAR 11–15 even with the state applied 20–60 days late).
- **Beats the flat dial fairly:** at the gate's own −27.6% DD, constant de-risking returns only
  106% vs the gate's 312% (MAR is scale-invariant, so it genuinely times, not just shrinks).

## VERDICT: PARK — the entire "win" is deleting ONE drought (n=1)
Era decomposition is decisive:
| era | UNGATED ret/DD | GATE-A ret/DD | gate ON |
|---|---|---|---|
| drought 2011–17 | −61.0% / **−86.8%** | +2.3% / **−15.9%** | 20% |
| 2018–2022 | +50.5% / −38.3% | **+8.0%** / −27.6% | 55% |
| 2023–2026 | +230.2% / −31.1% | +213.0% / −20.1% | 76% |

- **All of the DD collapse is the 2011–2019 gold drought** (the single −110.4% ungated window; the
  gate was OFF for 81% of it). Outside it the gate does nothing (2023–26 ~unchanged) or **HURTS**
  (2018–22: return cut +50.5% → +8.0% by switching off during a good regime = the misfire cost).
- **n(independent droughts avoided) = 1.** Exactly one gold drought exists in 21 years of deep
  data; the switch is fitted to it. Causal + robust ≠ generalizes when the event count is one.
- This is CLAUDE.md trap #1 (**delete-a-regime**) wearing a causal signal, and the SAME n=1 wall
  that parked the equity-MA drought-dial and the per-sleeve gold-dial. It is the best-behaved of
  the three drought-detectors (only one that beats a flat dial) — so it PARKS, it doesn't die.

**Do not build the live gate.** For less drought drawdown the proven lever stays the STATIC 0.5×
global risk dial (halves drought DD, no timing risk, no n=1 bet). Revisit the Door-1 gate only if a
SECOND independent gold drought ever gives us n=2. [[drought-dial-null]] [[gold-macro-null]]
[[gold-doors-null]] [[risk-sizing-drought-stress]] [[portfolio-edge-concentration]]

## Addendum — the "hard-dump" gate variant (same idea, 4th costume) — `dump_gate.py`
User refined it: "switch OFF when gold dumps hard, stay off until it makes new highs." Same shape,
same n=1 wall, plus a new visible cost:
- OFF@-15%/ON@1yr-high: ret 445.0% (beats ungated 423.8%!) / DD **-41.9%** (vs -110.4%) / MAR 10.6.
  Looks good AGAIN — and again the era table shows 100% of it is the 2011-17 drought (drought DD
  -86.8% -> -15.9%; 2018-22 return HALVED +50.5% -> +23.0% = misfire; 2023-26 unchanged).
- **The kill = it MISSES the buyable dumps.** 2020 (best gold year) ungated +48.6% -> gated **+8.8%**
  (at -10% threshold, +0.2%): the March-2020 COVID dump tripped the OFF switch and the book didn't
  re-arm until the run was over. 2008-09 recovery also cut (+26.0% -> +15.7%).
- **Hit-rate table (why):** of gold's hard (-20%) dumps, ~half recovered to new highs within ~14mo
  (2008 13mo, 2022 14mo = BUYABLE) and ~half became droughts (2013 88mo). At the moment of the dump
  a drought and a buyable dip are INDISTINGUISHABLE. Switching off = a coin flip that costs your best
  recoveries. Static 0.5x remains the only drought-DD lever that doesn't gamble on the call.

## Addendum 5 — the "opposite gate" (fast re-entry) — best-looking config, still n=1 — `reentry_gate.py` + `reentry_2droughts.py` + `check_2026.py`
User: "now we know when to use the dump-gate; build the OPPOSITE gate to re-arm early and catch the
recoveries the dump-gate misses." Swept re-entry speed (OFF at -15% dump; ON at new k-day high / MA
cross / bounce%). Best config **hi100** (re-arm on a new 100-day high): ret **+488.7%** (> ungated
424%), DD **-35.5%**, MAR **13.75** - the best in-sample number of the whole thread. BUT:
1. **Failed its stated job.** 2020 stays lost at every drought-preserving speed (hi100 2020 = +8.8
   vs ungated +48.6); the only way to claw 2020 back (sma50 = +24) re-arms into the 2013-17 drought
   bounces (-0.2 -> -21.7) and blows DD to -62%. A recovery and a dead-cat bounce are identical at
   the start - the needle can't be threaded.
2. **Still n=1 (DECISIVE).** `reentry_2droughts.py`: at EVERY re-entry speed (k=5/6/12mo), in BOTH
   WB bears, STATIC half-sizing gives the SMALLER drawdown (1980-2001 gate -17% vs static -14/-16%;
   2012-19 gate -16% vs static -11/-12%). hi100's MAR 13.75 was memorizing the single deep-data
   drought again.
3. **2026 is an OPEN bet** (`check_2026.py`): gold +5415 Jan peak -> -26% to 3998 by Jun, still
   underwater. GATE-A did NOTHING in 2026 (Door 1 won its last trade in Mar and never took a loss,
   so the switch stayed 100% ON through the whole dump - lagging protection failed live). Dump-gate
   currently +16.7% vs ungated +2.4% (DD -5.8% vs -20.1%) - but it's mid-episode: if gold V-recovers
   it stays OFF (new-high far up at 5415) and misses it = 2020 redux. We do NOT "know when to use it."

**Whole gate family CLOSED.** 8 tests (GATE-A/B, dump, EV split, 2-drought, attribution, re-entry
sweep, 2026): every version reduces to timing the regime = telling a drought from a dip in real time
= impossible on n=1. Static global sizing wins because it times nothing. Don't build any gate.

## Addendum 4 — "H1 only makes money when Door 1 does" = 74% true, not 100% — `h1_vs_door1_attribution.py`
Partition the H1 gold profit by Door-1 state at entry: Door-1 WINNING = +314.5% (74% of H1 profit),
Door-1 LOSING = -30.0% (-7%), Door-1 FLAT = **+139.3% (33%)**. So a full THIRD of H1's profit is made
while Door 1 holds no position (trends too small/fast to trip a 55d daily breakout; 2007 Door 1 LOST
while H1 +69%; 2020 Door 1 +0.7R while H1 +48.6%). Same-sign years 17/21 BUT annual correlation only
**0.24** - they agree on direction, disconnected on size, because H1 fires ~10,000x vs Door 1's 53x.
That low correlation is the resolution-level reason the gate fails: Door 1 is a coarse SHADOW of the
H1 engine, not the engine; gating on it forfeits the +139% flat-bucket profit. Same edge, yes; "only
when Door 1 wins," no.

## Addendum 3 — the DECIDER: dump-gate on TWO droughts vs static — `dump_gate_2droughts.py`
User's strongest point: "less return but drawdown improved MASSIVELY" (TRUE on the deep book, where
the gate even BEAT static de-risking - conceded). But the -110% DD it dodges IS the one 2011-19
drought (n=1). Tested the SAME dump-gate on World Bank monthly gold (2 independent bears) vs static
half-sizing at the same avg exposure (0.47x). Per-drought DD (same avg exposure, apples-to-apples):
- 1980-2001 bear: always -29% -> GATE -17% -> **STATIC -14%** (static protects MORE; ret -3% vs -2%).
- 2012-2019 bear: always -22% -> GATE -16% -> **STATIC -11%** (static protects MORE; ret -8% vs -4%).
- bull 2002-2011: GATE chopped ret 284% -> 178% (-106%) with DD UNCHANGED (-16%) = pure cost, no
  protection in the good times.
**In BOTH out-of-sample droughts a flat static dial gave a SMALLER drawdown AND lost less than the
gate.** The gate's drawdown edge was n=1 memorization of the single deep-data drought; on a
different-shaped drought it protects less than a brainless constant dial. DECISIVE: for less drought
DD, static de-risk wins - it cuts DD more across droughts and never costs a bull. (Monthly proxy =
suggestive not conclusive, but it's the only 2nd-drought evidence that exists, and it's unambiguous.)

## Addendum 2 — EV decomposition rebuts "missing just 2020 is fine" — `dump_gate_ev.py`
Split the dump-gate into its two halves: IN the drought (2011-19) it added **+93.0%**; in EVERY
non-drought year it COST **-71.8%** (the 37 separate switch-offs that fired on dips, throwing away
recovery runners worth **316% of base**). Full-history net = **+21.2%** (~1%/yr) - positive ONLY
because the single drought call barely outweighs the recurring cost. The asymmetry is fatal: the
-72% cost is GUARANTEED and recurring (every dump, ~half wrong); the +93% benefit is a ONE-OFF that
needs an actual multi-year drought to exist AND be correctly called. Remove the n=1 call (or run a
stretch with dumps but no clean drought) and the rule bleeds -72%. "Just 2020" is really "a chunk of
every recovery, forever, hoping a drought bails you out." Static 0.5x has none of this fragility.
