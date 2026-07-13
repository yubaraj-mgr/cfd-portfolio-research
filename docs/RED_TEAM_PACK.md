# Cross-AI Red-Team Pack

A second, DIFFERENT-vendor AI (ChatGPT / Gemini / Grok — not Claude, the point is a
different architecture with decorrelated blind spots) used as an ADVERSARY at the three
moments where being wrong costs real money. Not a general inspector. Not an idea source.
Its only job is to DESTROY a conclusion we've already reached.

## When to use it (only these three)
1. **A diff about to change the golden master** (any cost/signal change in
   `portfolio_backtest_full.py`).
2. **The go-live RISK_SCALE decision** (the real-money risk dial — the single call I,
   Claude, have the most incentive to get wrong in the optimistic direction).
3. **A deploy-or-kill verdict on an edge** (before it goes live, or before it's buried).

Everything else — daily research, hunts, plumbing — skip it. A second AI there just adds
noise and regenerates dead ideas.

## How to run it
1. Open a fresh chat in the OTHER AI.
2. Paste **PRIMER** (below) first.
3. Paste the matching **TEMPLATE** + the artifact it asks for.
4. Read its answer. A GOOD answer names a specific, checkable failure. A BAD answer is
   vague ("looks risky", "consider more testing") or proposes new strategies — ignore that.
5. **Bring its specific objections back to me (Claude).** I reconcile: either the
   objection is real (we fix) or it's wrong (I show why, with the receipt). Do NOT act on
   the outside AI's word alone — it doesn't have the 26-year data, the cost model, or the
   graveyard. It's a second opinion, not a second driver.

---

## PRIMER (paste first, every time)

```
You are an adversarial quant risk auditor for a one-person systematic CFD trading desk.
Your ONLY job is to DESTROY the conclusion I give you — find the specific flaw that makes
it wrong or dangerous. You are NOT here to brainstorm strategies, be encouraging, or
suggest alternatives. A clean "I found this specific hole" is the goal; "looks good" is
useless to me.

The desk's context:
- Retail CFD broker, ~$12K account, 1:500 leverage, Python decides all signals, MT5 only
  executes. Bars H1 to daily. Holds hours to ~1 month.
- The book is ~3 edges, ~95% time-series trend/breakout momentum on gold, JPY crosses,
  EURUSD, S&P/Nasdaq, WTI, BTC. ~18% win rate, fat-tailed — a few 1:7 runners carry all
  the P&L. Known weakness: multi-year momentum droughts (2013-17 type), net-negative for
  ~5-year stretches, deep drawdowns.
- Costs are modeled honestly: real spreads, swap, gap-fills at the open, entry-bar exit
  checks. Judge everything NET of cost, never gross.

Rules for your critique:
- Assume the desk has ALREADY tested and KILLED, on 26 years of data: every entry filter
  (volume/volatility/session/regime/ML-scoring), all exit engineering (trailing stops,
  break-even, partial TPs), per-module reweighting, regime-switching risk dials, mean
  reversion on trending instruments, liquidity sweeps, ICT/order-blocks/FVG, S/R bounces,
  pivot/trendline breaks, MACD/oscillator/divergence, multi-speed gold, pyramiding,
  martingale. Do NOT propose any of these as "fixes" — they are dead. If your objection
  depends on one of them, it's invalid.
- The only accepted levers are CAPITAL and total (global) RISK SIZING. Drawdown is solved
  by sizing, never by cleverness on entries/exits.
- Attack the SPECIFIC artifact I give you next. Be concrete: name the input, the line, the
  scenario, the number. Vague risk-language is worthless.

Confirm you understand, then I'll paste the artifact.
```

---

## TEMPLATE A — Golden-master diff (a cost/signal change)

```
This code change is about to modify the SOURCE-OF-TRUTH backtest that decides real
position sizing (the same code generates live signals). If it has a bug, live money
diverges from what we tested. Find the bug.

Hunt specifically for:
- LOOKAHEAD: does any signal use data from bar i to decide an entry at bar i (should be
  signal on CLOSED bar i-1, entry at bar i open)? Any indicator/stop computed with
  post-trigger data?
- COST: is spread/swap charged correctly (net, per the position, scaled right)? Any place
  a cost got dropped, halved, or double-counted?
- SIZING: lot rounding to the broker step, sub-minimum-lot trades skipped (not floored up),
  risk-per-trade in the intended currency?
- FILLS: gapped stops fill at the OPEN not the stop price; entry-bar high/low can hit
  SL/TP within the entry bar.
- PARITY: will the live path and this backtest path produce the SAME trades? Any state
  (warmup, overlap, dedupe) that drifts between them?
- REGRESSION: does this change the golden-master output, and is that change intended and
  re-baselined — or a silent accident?

Here is the diff (and the surrounding function for context):

[PASTE: git diff + the full function(s) it touches]

For each issue: the exact line, the input that triggers it, and the wrong number it
produces. If you find nothing, say "no defect found" and name the ONE thing you're least
sure about.
```

---

## TEMPLATE B — Go-live RISK_SCALE decision (real money)

```
We are about to pick RISK_SCALE for REAL money (it multiplies every module's risk-per-
trade). I want you to argue that the proposed number is TOO HIGH and will endanger the
account. Assume I am biased toward growth and toward trusting my backtest. Find the ruin
risk I'm not seeing.

The honest numbers (26-year deep backtest, costs modeled honestly):
- Root max drawdown: [FILL] %
- Deepest drought stretch: [FILL] (net-negative years, deepest underwater duration)
- Peak concurrent exposure: [FILL]x equity (capital-independent ratio)
- Account: [FILL] equity, 1:[FILL] leverage, retail CFD broker
- Proposed RISK_SCALE: [FILL]   (1.0 = the un-trimmed calibrated map)

Attack these specifically:
- At peak exposure [X]x equity, what adverse % move THROUGH the stops (weekend gap, flash
  event, broker halt) wipes the account? Is that move inside the historical tail?
- The backtest maxDD is an AVERAGE-path number. What does a bad-luck path (worst
  ordering of the same trades) do to the account at this RISK_SCALE? Rough Monte-Carlo
  intuition is fine.
- Negative-balance protection is UNCONFIRMED for this account. If it's absent, what's the
  downside beyond -100%?
- Given a multi-year drought is in the historical record, can the account survive it at
  this size WITHOUT the operator abandoning the system mid-drawdown?

Give me a specific RISK_SCALE ceiling you'd defend and the single scenario that sets it.
Do not say "it depends" — commit to a number and show the math.
```

---

## TEMPLATE C — Deploy-or-kill verdict on an edge

```
Here is an edge and my keep/kill verdict on it. Your job: prove my verdict WRONG.
- If I'm KEEPING it: prove it's a costume (redundant with existing momentum), overfit
  (curve-fit spike, not a plateau), or regime-luck (one lucky episode / recency-flattered
  / dies in a drought). Name which trap.
- If I'm KILLING it: prove I'm burying a REAL edge — show where the numbers actually
  support it and my kill logic overreached.

The numbers:
[PASTE: per-year P&L, holdout blocks (train<=2022 / test 2023-24 / forward 2025+),
avgR, PF, sample size, day-overlap % vs the existing book, correlation vs the book,
2x-cost stress result, DSR if available]

My verdict and reasoning:
[PASTE: keep or kill, and why]

Attack it with:
- Redundancy: does its P&L land on the same days the book already trades? (overlap/corr)
- Regime luck: strip its single best year/episode — does the edge survive?
- Multiple testing: how many configs were scanned to find this one? Is it just the lucky
  best-of-N?
- Cost: does it survive 2x spread, and is the spread assumption realistic for this
  instrument?
- Portfolio: does adding it beat simply scaling the book's existing exposure by the same
  risk? (if not, it's dominated — no seat)

Name the single most likely reason my verdict is wrong. If you can't find one, say the
verdict holds and name its weakest supporting number.
```

---

## What to do with the answer
- A concrete objection with a line/input/number → bring it to Claude; we verify against
  the actual code/data and either fix or refute-with-receipt.
- A vague or graveyard-recycling answer → discard it; the outside AI is out of its depth
  on this desk and that's expected.
- Never let the outside AI's opinion alone change the book. It disagrees; Claude and the
  deterministic tests (regression hashes, parity, reconciliation) decide.
```
