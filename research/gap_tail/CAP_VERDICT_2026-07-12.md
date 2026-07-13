# Exposure-cap verdict — measured, NOT worth it (2026-07-12)

Ran `research/gap_tail/gap_tail_study.py` (existing infra) to answer "should we put an
exposure cap?" — it prices every 2000-2026 gap against the real stacked book and tests
gross-notional caps 60x/40x/20x/10x/5x for BOTH worst-gap protection AND return cost.
Full console: `cap_run_2026-07-12.txt`; CSVs in `out/`.

## The key measured facts (they revise the raw "82.5x -> 1.2% gap = wipe" fear)
- **The book is almost never stacked when gaps actually happen.** Gross notional held
  OVER WEEKENDS (when gap risk is real): **median 0.5x, p90 6.2x, p99 15.1x, max 23.1x.**
  The ~57x peak this run is a brief INTRADAY instant, not a weekend-held position.
- **Worst stacked-gap event in 26 years = -25.3% of equity** (Brexit, 2016-06-24) — and
  it was US500 at only **5.3x** exposure x a -4.77% gap. NOT a wipe. Survivable.
- **Worst WEEKEND event ever = -8.3%.** p99 weekend event loss = -2.1%. Median 0.0%.

## The cap scan (the decisive table)
| cap | peak gross | worst event | p99 weekend loss | return kept | maxDD |
|---|---|---|---|---|---|
| none | 57.5x | -25.3% | -2.10% | 100% | 58.5 |
| 40x | 40x | -25.3% | -2.10% | 100.2% | 58.5 |
| 20x | 20x | -25.3% | -2.09% | **92.9%** | 58.5 |
| 10x | 10x | -25.3% | -1.83% | **53.6%** | 55.5 |
| 5x | 5x | -23.8% | -1.45% | **-6.1%** | 143.7 |

## Verdict: a gross exposure cap is a BAD trade — do NOT add one
- **The cap does NOT fix the worst gap.** Down to a 10x cap the worst event is still
  -25.3%, UNCHANGED — because Brexit happened when exposure was only 5.3x, so the cap
  never binds during the event that actually mattered. The big historical gaps did NOT
  coincide with high stacking.
- **The cap costs a fortune in return for almost no tail reduction.** A 10x cap keeps
  only ~54% of return (halves the book) while cutting p99 weekend loss just 2.10% ->
  1.83%. A 5x cap turns the book NEGATIVE (-6% return) and TRIPLES the drawdown (58 ->
  144) — because it starves the clustered winners. A 20x cap costs 7% return for
  essentially zero tail improvement.
- This CONFIRMS the standing "exposure caps rejected" result ([[loss-clustering-pattern]],
  [[overlap-is-leverage]]) — now specifically for the GAP-RUIN objective, not just
  drawdown-smoothing. The peaks carry the winners; the gaps don't hit the peaks.

## What actually protects against the wipe (the right tools, ranked)
1. **Global RISK_SCALE < 1.0** — scales ALL exposure uniformly (incl. the rare
   single-instrument spike a cap misses), and it's the proven lever. Set it from this
   gap-tail evidence at go-live.
2. **Confirm negative-balance protection** — caps the true tail at -100%, not worse.
3. A per-SYMBOL cap is marginally more targeted than gross (helped the 2015-11-27 US500
   17.6x spike: -6.9% -> -2.7% at 10x) but the data says even that buys little for its
   cost — the residual risk is a NOVEL single-instrument mega-gap (> anything in 26yr)
   landing at that symbol's peak (gold peak 10.9x, US500 17.6x), best handled by #1+#2.

## Honest caveat
This prices HISTORICAL gaps. A 2015-CHF-scale novel gap (30%+ on one instrument) at that
instrument's peak exposure is still an unmodeled tail — but a gross cap doesn't fix it
(the global dial + NBP do), so it doesn't change the verdict. Also: the deep ledger omits
the Friday/Carry standing sleeves (both CUT from the live book, so not a live concern).
