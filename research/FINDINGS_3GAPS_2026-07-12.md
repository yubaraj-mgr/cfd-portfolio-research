# 3 genuinely-open gaps — all NULL (2026-07-12)

Pre-registered spec: `research/PREREG_3GAPS_2026-07-12.md` (written before any number
existed). Triggered by a fair user challenge ("you're being lazy") after a fast
memory-pattern-match answer to three generic strategy descriptions turned out to gloss
over real mechanism differences from what was previously killed. Re-audit of the actual
codebase confirmed the gaps were real; all three were then built and tested honestly.
**Result: NULL on all three, for concrete, verified reasons — not assumed ones.**

## Study 1 — Supply/demand BASING zones (gold H1 deep, `research/supply_demand/`)
Multi-bar consolidation ("base") + directional displacement + re-entry on first return,
long AND short, 3 (B,K,M,D) configs x RR{3,5,7} = 18 configs (12 with enough data to
simulate). **0/12 clear the holdout.** The lenient setting has ample data (600+ trades
each direction) and simply loses money outright: avgR −0.07 to −0.33, PF 0.66-0.97. The
tight setting has too few trades to judge (129 total over 22 years) and shows no
consistent edge even in that thin sample. Distinct geometry from the killed single-candle
ICT order-block family ([[ict-fvg-ob-hunt-null]]) — tested on its own merits, still dead.

## Study 2 — Break-and-retest as a CONFIRMATION filter (gold H1 deep, `research/break_retest/`)
Only enter a Donchian N-bar breakout if price actually retests the level within W bars
(skip if it never comes back) — distinct selection mechanism from the killed
resting-limit-order pullback ([[pullback-limit-entry-rejected]]). 9 configs (N x W).
**8/9 fail the holdout; the 1 pass is far worse than its own baseline** (avgR +0.084 vs
+0.262 unconditional). Every single config underperforms simply entering the breakout
immediately, by 0.13-0.32R per trade. Mechanism confirmed directly: waiting for a retest
selects OUT the fastest, strongest trends (the ones that never look back) and keeps the
weaker, choppier ones that do return — the same fat-tail-killing failure mode as the
resting-limit version, via a different route.

## Study 3 — D1 trend gate on the 5 structure modules (own instruments deep,
## `research/mtf_structure_gate/`)
Verified against the live code first: gold + AUDJPY_Long + USDJPY_Long already carry a
D1 EMA200 bull gate; US500_ORB had one tried and it was catastrophic
([[orb-regime-filter-null]]); EURUSD_MR_DipFade explicitly wants a FLAT regime (excluded,
incoherent with its premise). The real gap: US500_BOS/CHOCH, GBPJPY_BOS/CHOCH,
AUDJPY_CHOCH have ZERO daily filter today. Added a D1 EMA200-bull gate (bos_only and
both-signal-types variants) and ran the isolated-vs-portfolio trap check.

**Standalone:** no module improved. Several were untouched (gate never fired for their
signal type in bos_only mode, correctly). Where the gate DID bite (both-signal mode, and
BOS-only for the 2 BOS modules), avgR fell in every case and maxDD did not improve —
AUDJPY_CHOCH was hit hardest (avgR +0.364 -> +0.063, 2013-17 flips +0.8 -> −12.5). The
reversal (CHOCH) signals suffered most, which has a clean mechanistic explanation: a
CHOCH is a bet that the trend is ABOUT to change — gating it to "only fire when the
daily trend is already bullish" contradicts the trade's own premise.

**Full portfolio (the decisive test):** book-as-is (today's live truth) sumR +878.6,
maxDD −52.3, ret/DD 16.81. Swapping in the gated structure trades: bos_only sumR +866.4 /
maxDD −53.2 / ret/DD 16.29 (worse on both axes); both-signals sumR +820.6 / maxDD −62.6 /
ret/DD 13.11 (materially worse on every axis). Not even the "helps alone, hurts the
book" isolated-vs-portfolio trap that killed the gold gate — this is uniformly worse at
every level of analysis. Pre-registered verdict rule requires improvement on BOTH the
module AND the book to deploy; neither happened on any variant.

## What this settles
All three were real, previously-untested variants — verified against the actual code
and killed on their own merits this time, not by pattern-matching a memory description.
Do not re-open any of the three without a genuinely new construction (not a parameter
retune of what's here). Standing lesson for future "is this the same as X" checks:
memory-description matching is a starting hypothesis, not a substitute for reading the
actual mechanism when the stakes are "should we spend real effort testing this."
