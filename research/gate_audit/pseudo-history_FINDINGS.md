# GATE AUDIT — PSEUDO-HISTORY BACKTEST OF THE GAUNTLET ITSELF

**Key:** `pseudo-history`. **Date:** 2026-07-03.
**Question:** are the gates too tight (rejecting real, tradeable edges)? Method: the gate is the model, out-of-sample is the target.
**Script:** `research/gate_audit/pseudo_history_gate_backtest.py` (parity-checked vs `pbf.sim`, honest post-audit engine).
**Data:** all 448 drought-hunt configs regenerated with FULL per-trade history (1,447,144 trades; spread/commission and swap costs separated so the 2x stress can be applied cleanly). Per-config gate tables saved: `pseudo_history_gates_end2017.csv`, `pseudo_history_gates_end2020.csv`; trades cache `pseudo_history_trades.parquet`.
Secondary grids: `research/squeeze/squeeze_scan.csv` (216 configs, saved train/test/fwd splits), `research/diversifier/commodity_drought_results.csv` (256 configs, saved 1x/2x/3x drought + post columns).

## Method

1. Regenerate every drought-hunt config's trade list with the current honest engine (`drought_hunt_helpers.fast_sim`, entry-bar exit check + gap fills) and current measured costs (spread+commission via `pbf.cost_in_r`, scale-free swap via `SWAP_FRAC_NIGHT`). Sanity vs the saved 2026-06-28 grid: 448/448 matched, corr(avgR_new, avgR_old) = 0.923, mean trade-count ratio 1.019 (the saved grid predates the honesty re-cost).
2. At two cutoffs — **end-2017** (OOS = 2018-2026, ~8.5yr) and **end-2020** (OOS = 2021-2026, ~5.5yr) — compute every gate using ONLY pre-cutoff trades:
   - `cost1x`: pre-cutoff avg r_net (measured spread+comm+swap) > 0
   - `cost2x`: pre-cutoff avg r at 2x spread (swap 1x) > 0
   - `blocks`: pre-cutoff span in 3 equal calendar blocks, avgR>0 and n>=8 in ALL
   - `regime`: net sumR > 0 in every regime window with n>=15 (pre-2013; 2013-17 drought; +2018-20 at the second cutoff)
   - `dsr`: DSR > 0 across the 448-grid from pre-cutoff moments (the hunt's G6); DSR>=0.95 reported separately
   - `trade`: n >= 40 pre-cutoff
   - `corr`: |monthly corr to the deep book| < 0.30, pre-cutoff months only
3. Classify each config PASS-ALL / marginal-fail (exactly one gate) / multi-fail; measure post-cutoff OOS avgR net at 1x measured cost. Per-gate calibration read: configs failing ONLY gate X vs pass-all — if the marginal-failers matched or beat passers OOS, that gate is too tight.

## Headline: the stack as a whole is NOT too tight

| Cutoff | PASS-ALL | OOS avgR (pooled t) | multi-fail (>=2 gates) | OOS avgR (pooled t) |
|---|---|---|---|---|
| end-2017 | 57 cfgs | **+0.030 (t = +4.11)**, 72% of cfgs OOS-positive, +1,436R | 358 cfgs | **-0.042 (t = -19.0)**, 29% pos, -21,359R |
| end-2020 | 25 cfgs | **+0.051 (t = +4.15)**, +883R | 360 cfgs | **-0.052 (t = -19.4)**, -17,672R |

What the gauntlet rejects overwhelmingly bleeds OOS; what it passes earns OOS with t > 4 at both cutoffs. The owner's suspicion is NOT supported in general. It IS supported in three specific places below.

## Per-gate verdicts

### (1) Net-of-real-cost 1x — CALIBRATED (the workhorse)
Zero marginal-failers at both cutoffs (it is never the lone killer — anything failing cost fails more). Unconditional split: pass +0.034 vs fail -0.072 OOS (end2017); +0.039 vs -0.084 (end2020). Strongest single separator in the stack. History agrees: both recalibrations (gold 0.09→0.19, honesty re-cost) moved it UP and were vindicated.

### (2) 2x cost stress — MILDLY TOO TIGHT as a lone hard kill; fine as a flag
Configs failing ONLY 2x (passing everything else incl. 1x cost):
- end-2017: 5 cfgs (USTEC/XAU don_break_L20 k1 tight-stop longs) — OOS **+0.142 avgR, 5/5 positive, +1,318R foregone**, best t = +5.07.
- end-2020: 4 cfgs — OOS +0.073, 3/4 positive, +337R.
Both times the 2x-only failers BEAT the passers (+0.032 / +0.022). Counter-evidence from the commodity grid (saved columns, no rerun): among 58 drought-positive configs, 2x-passers postAvg -0.005 (64% pos) vs 2x-failers -0.027 (34% pos) — there it discriminated correctly. And the gold 0.09→0.19 episode is exactly the measurement error the 2x buffer insures against. Net read: keep the stress, but when 2x is the ONLY failed gate on a tight-stop trend config, that is "park / re-measure the spread", not "kill". n is small (9 configs) and both OOS windows are momentum-friendly — treat as a lean, not a proof.

### (3) 3-block "help in EVERY block" — CALIBRATED (with long blocks)
Marginal-failers underperform passers at both cutoffs: +0.016 vs +0.032 (end2017), -0.042 vs +0.022 (end2020). Squeeze grid confirms with saved data: gating on train>0 AND test>0 (97/216) predicts fwd +0.104 (82% pos) vs -0.005 (50% pos) for failers. The every-block rule earns its keep **when blocks are >= ~4-5 years**. See gate 4/8 for what happens with short windows.

### (4) Deep-data regime gate — CALIBRATED with long windows; TOO TIGHT when a short window can kill
Two-faced result, and the split is window length:
- end-2017 (windows 10yr + 5yr): regime-only failers OOS **-0.005, 33% positive** vs passers +0.032/72% — gate added value.
- end-2020 (adds a 3-yr 2018-20 window): **42** regime-only failers went **+0.099 avgR OOS, 90% positive, +2,669R** — 3x the OOS profit of everything the stack passed (+883R). Killer window breakdown: **23/42 killed by the short 2018-20 window**, 10 by pre-2013, 9 by the drought window. And these 42 were NOT drought bleeders: their 2013-17 sum was **+1,996R** (avgR +0.095) — as drought-positive as the passers (+1,379R, +0.094). A 3-year sub-sample mean had kill authority and mostly killed real edges.
Verdict: the regime CONCEPT is right; the failure mode is granting kill authority to short windows.

### (5) DSR / multiple-testing deflation — BROKEN AS A THRESHOLD, USEFUL AS A SCORE
- As used in hunt 1 (DSR > 0): passed **448/448** at both cutoffs — zero filtering power. (The saved grid's G6 was equally toothless; the "146/448 = too loose" self-flag traces largely to this.)
- At the documented strict tier (DSR >= 0.95): passes **0/448** here (max 0.004 end2017, 0.013 end2020), 0/216 squeeze (best 0.88), 0/~8,577 crude (best 0.58). **DSR>=0.95 has never passed a single config in the desk's history** — it is a ban, not a gate, and the desk already breached it knowingly (WTI accepted at DSR = 0).
- As a continuous score it works: spearman(DSR, OOS avgR) = +0.28/+0.32 here; **+0.62** in the squeeze grid, where top-quartile DSR fwd = +0.237 vs bottom-quartile +0.019. But plain pre-cutoff avgR outranks it here (+0.59/+0.62).
Verdict: neither "too tight" nor "too loose" — **non-informative as thresholded**. The two-tier practice is real and undocumented.

### (6) Portfolio-impact / corr gate — CALIBRATED FOR ITS PURPOSE (will always look "too tight" on return-only scoring)
Corr-only failers: end-2017 9 cfgs OOS +0.114, 9/9 positive (+999R); end-2020 8 cfgs +0.087, 8/8 positive (+428R). Sounds too tight — until you look at WHO they are: every one is a XAUUSD/USTEC LONG breakout clone with pre-cutoff corr +0.30..+0.51 to the book — exposure the book already owns at scale. Per the settled overlap-is-leverage result, adding them raises return AND drawdown in proportion (same ret/DD). The squeeze case is the same shape from saved data: fwd-positive standalone (+0.104) yet rejected on corr +0.245 / MaxDD -30.2→-38.4% — return-positive, diversification-negative. A gate whose objective is book shape cannot be falsified by standalone OOS return; on its own objective it did exactly its job.

### (7) Adversarial verify (new this week) — NOT PSEUDO-HISTORY-TESTABLE; record so far supports it
No saved grid carries refuter decisions over time. Record to date: 3 major applications, 3 kills (RV USTEC-US500 +67.0R booked → -1.3R fixed-lot; XAU-WTI +35.5R → +2.4R; BRENT-WTI +68.1R → -24.5R), each a mechanically reproducible accounting artifact, zero known false refutations. Watch item: "default to refuted when uncertain" has not yet been observed killing something later shown real — keep a log so this audit becomes possible.

### (8) Drought-hunt G2+G3 pair — G2 fine; G3 needs a minimum-evidence rule
This is gate 4's finding restated in CAGE terms. G2 (drought-positive) behaved: the end-2020 stack's passers were genuinely drought-positive. G3 ("modern-flat-or-better") is exactly the short-window kill switch that cost +2,669R at end-2020 when "modern" was only 3 years long. Today's modern window (2018-2026, 8.5yr) is long enough; the rule should carry a floor so it never again kills on a 3-year sub-sample.

## Recalibration proposals (concrete, smallest-change)

1. **Regime/G3 windows need a floor to kill:** a regime window may only VETO (vs park) when it spans >= 5 years or >= 100 trades. Estimated cost of the current rule at the end-2020 pseudo-date: +2,669R OOS foregone across 42 configs vs +883R passed.
2. **2x stress demoted from lone-kill to park-and-remeasure:** if 2x is the ONLY failed gate, re-measure the live spread (the 0.19 lesson) and park; do not kill. Evidence: 9/9 lone-failers OOS-positive-or-better-than-passers across two cutoffs (+1,655R), while the commodity grid shows the stress still ranks correctly — so keep it in the stack, remove only its solo kill authority.
3. **Document the DSR two-tier and stop using 0.95 as if it were operative:** 0.95 has passed 0 configs across every grid ever run (448 + 216 + ~8,577). Use DSR as a within-grid RANK (top-quartile evidence in squeeze: +0.237 vs +0.019 fwd), and set the hard line somewhere attainable and pre-registered (in the squeeze grid dsr > 0.5 passed 4/216) — or state plainly that the desk's real gate is the empirical real-spread tester plus adversarial verify, with DSR advisory.
4. **No change** to net-of-cost 1x, every-block (long blocks), portfolio-impact/corr, adversarial verify.

## Honesty caveats (read before acting)

- **Regime confound is structural:** both OOS windows (2018-26, 2021-26) are momentum tailwinds. Gates that lean anti-momentum (regime, corr, 2x-on-tight-stop-longs) are structurally penalized by this target; the insurance they buy pays only in a drought, which the OOS does not contain. I quantified the premium; the payout side is counterfactual. Notably the end-2020 42 were drought-positive anyway, so for THAT finding the confound argues the same direction.
- **Config non-independence:** the 448 configs cluster by asset/family (e.g. the 42 are mostly GBPJPY/AUDJPY/USTEC longs); "% of configs positive" overstates effective n. Pooled trade-level t-stats are reported for the main groups.
- **As-of realism is imperfect:** today's measured spreads and TODAY'S swap-rate level are applied to pre-cutoff history (as the honest engine does). This is the same for passers and failers, so comparisons stand, but absolute pre-cutoff numbers are not what the desk would have computed at the time.
- **Operationalization:** my as-of stack is stricter than hunt-1's shipped 6 gates (57/448 vs their 146/448 full-sample) because blocks/regime are implemented as hard window positivity. Where my implementation choices drive a finding (the 3-yr window), I said so explicitly.
- The end-2017 and end-2020 tests share data and are not independent replications.

## Artifacts

- `research/gate_audit/pseudo_history_gate_backtest.py` — regeneration + gating + report (rerunnable; parity gate inside)
- `research/gate_audit/pseudo_history_trades.parquet` — 1,447,144 regenerated trades, cost components split
- `research/gate_audit/pseudo_history_gates_end2017.csv`, `pseudo_history_gates_end2020.csv` — per-config gate booleans + pre/OOS stats
