# GAP-TAIL STUDY — go-live gate #2

**Date:** 2026-07-02 | **Scripts:** `research/gap_tail/gap_tail_study.py` (outputs in `research/gap_tail/out/`)
**Inputs:** honest deep ledger `research/dukascopy/output/portfolio_trades.csv` (regenerated post honesty
re-cost, 26,178 live-module trades ex-CUT, 2000-02 -> 2026-06), Dukascopy H1 for the 9 book symbols +
`research/diversifier/commodity_deep_data/WTI_H1.csv`, `MODULE_RISK_PCT` at RISK_SCALE=1.0.
Per-trade notional/equity = (risk%/100) x entry_px / stop_dist (capital-independent, same identity as
`reports/broker_specs/compute_margin.py`). A gapped stop fills at the open, so gap% x exposure is the
exact loss — stops give NO protection inside a gap.

---

## VERDICT

**No exposure cap for live. Caps do not defend the gap tail — the gap lever is the global RISK_SCALE,
plus NBP with a minimal broker float.**

1. **History never came close to a -100% gap event at RISK_SCALE=1.0.** Worst live-realistic stacked
   weekend gap = **-17.3% of equity (2019-05-06, tariff-tweet Sunday)**. Worst-case reading of any
   discontinuity = -45.7% (Brexit morning 2016, partly a short-session-feed artifact, see below).
   A -100% event needs a ~-8% index weekend gap against a ~12x stacked index-long book — never observed
   in 26 years, but structurally possible (a 1987-style -20% Monday would do it). NBP is the only real
   backstop for that.
2. **Gross exposure caps FAIL as gap defense** (tested 60x/40x/20x/10x/5x, all open positions scaled
   proportionally when binding). The worst events occurred at only **10-12x gross** — concentrated 2-symbol
   index-long stacks — so 60x/40x are cosmetic, 20x costs 27.5% of total return and leaves the worst event
   *unchanged*, and the ~5x needed to cap the worst at -25% destroys the book (return goes negative).
   This re-confirms the settled null: exposure caps lose to uniform downsizing
   (memory: loss-clustering-pattern).
3. **The gap tail scales 1:1 with RISK_SCALE.** At 0.5x the worst weekend is -8.7% and the 1-per-13yr
   event is ~-8%. The go-live RISK_SCALE re-derivation (module_meta hard gate) must budget for a
   **~1-per-decade -10..-17% weekend event on top of the honest -38.5% path drawdown**, plus the Friday
   sleeve add-on below.
4. **Optional, free:** a 40x gross margin-sanity cap costs 0.9% of return and guarantees margin fits at
   1:200 (40/200 = 20% of equity). That is margin hygiene, NOT gap protection — do not book it as such.
5. **Broker cash:** with NBP, keep only the operating float at the broker (~$12K lot floor + ~20% margin
   headroom); reserves stay at the bank; sweep profits monthly. NBP converts the un-modelable black swan
   from "-100%+ of everything at the broker" into "lose the float."

---

## 1. Per-symbol gap tails (2000-2026, data holes > 120h excluded)

Weekend gaps = Fri close -> Sun/Mon open (plus holiday-extended weekends). Session gaps = intra-week
closures (holidays, daily session breaks). Full worst-20 tables: `out/gaps_worst20_per_symbol.csv`.

| Symbol | Weekend gaps | median \|gap\| | p99 \|gap\| | worst weekend | worst any gap (dated) |
|---|---|---|---|---|---|
| AUDJPY | 1,315 | 0.13% | 1.19% | +5.78% (2008-10-13) | -7.8% excl. as data hole; +5.78% clean |
| GBPJPY | 1,329 | 0.11% | 1.19% | -3.27% (2000-04-03) | -2.38% Brexit weekend 2016-06-27 |
| USDJPY (2018+) | 453 | 0.06% | 0.73% | +1.42% (2025-10-06) | — |
| EURUSD | 1,225 | 0.07% | 0.80% | +1.66% (2017-04-24, FR election) | — |
| USDCHF | 1,277 | 0.08% | 0.70% | -3.31% (2015-01-19, post-SNB) | SNB itself is INTRABAR -1.7% (see caveat) |
| XAUUSD | 1,150 | 0.10% | 1.54% | -2.76% (2010-11-15) | -2.24% (2026-04-13) |
| US500 (2011+) | 797 | 0.10% | 1.58% | -2.98% (2020-03-23) | -7.0% session 2020-03-16 (COVID limit-down) |
| USTEC (2011+) | 804 | 0.13% | 1.93% | -4.86% (2025-04-07 tariffs) | -6.1% session 2020-03-16 |
| BTCUSD (2021+) | 321 | 0.01% | 1.39% | -4.38% (2021-05-24) | trades weekends; gaps rare |
| WTI (2011+) | 880 | 0.11% | 6.31% | +35.3% (2020-04-20)* | -21.2% (2020-03-09 OPEC war) |

*WTI's +35% "gap" is the April-2020 contract-roll jump (May contract went negative); partly a CFD roll
artifact, but the -21.2% OPEC-war Sunday and +12.0% Abqaiq-attack Sunday (2019-09-16) are real weekend
discontinuities. WTI has by far the fattest weekend tail in the book's universe.

**Method caveat (SNB-class events):** H1 open-vs-prior-close does not capture intra-hour liquidity holes.
SNB 2015 shows as only a -1.7% intrabar gap because the -13% collapse happened inside one hour of quotes.
Continuous-market crashes are slippage/drawdown risk, not gap risk — this study measures the latter.
Data-hole exclusions (missing months in the feed, e.g. AUDJPY/GBPJPY 2020, EURUSD 2014) were removed from
the gap tables so they don't fake multi-percent "gaps."

## 2. Stacked exposure timeline (deep ledger, live modules, RISK_SCALE=1.0)

- **Peak concurrent gross notional = 64.9x equity** (2024-05-14). The 82.5x number in memory comes from
  the root 2018-2026 ledger via `compute_margin.py`; both are true — different eras. Order of magnitude
  confirmed: the book routinely stacks tens of equity-multiples.
- Peak per-symbol |net|: EURUSD 44.6x, USDCHF 36.5x, USDJPY 35.1x, US500 34.3x, USTEC 23.1x.
- **Held over weekends** (what gap risk actually sees): median 1.8x gross, p90 10.3x, p99 24.2x, max 44.5x.
  The book is usually near-flat into weekends; the danger is the occasional deep index-long stack.
- Notional concentration by module (median / p99 / max single-trade, x equity):
  **US500_ORB_Long 5.5 / 19.4 / 34.3**, US500_PDL_Sweep 6.0 / 17.5 / 21.6, **USTEC_ORB_Long 4.0 / 14.2 / 19.9**,
  EURUSD_MR 5.1 / 10.9 / 15.0 — vs gold reclaim at 0.33 / 0.79 / 1.5. The 1.00%-risk tight-stop modules
  (ORB, PDL sweep, EURUSD MR) carry the notional; gold carries the P&L.

## 3. The killer table — worst stacked-gap events (% of equity, RISK_SCALE=1.0)

37,372 historical gaps priced against the actual open book (8,651 weekend, 11,943 session, 16,778
intrabar >= 0.05%). Weekend gaps grouped per-weekend across symbols. Full tables:
`out/stacked_events_worst25.csv`, `out/weekend_event_distribution.csv`.

| # | Reopen | Type | Book P&L | What happened / main contributors |
|---|---|---|---|---|
| 1 | 2016-06-24 08:00 | session | **-45.7%** | BREXIT overnight. US500 +5.3x and USTEC +4.3x ORB longs held across the feed's 21:00->08:00 closure; indices reopened -4.8% |
| 2 | 2020-02-18 01:00 | session | -17.7% | Presidents' Day 2020 (COVID onset). USTEC +17.5x, US500 +23.4x held across the US holiday |
| 3 | 2019-05-06 00:00 | weekend | **-17.3%** | Trump tariff-tweet Sunday. USTEC +5.2x, US500 +6.1x ORB longs over the weekend, indices -1.4/-1.7% |
| 4 | 2016-01-04 00:00 | weekend | -16.0% | China-crash New Year weekend. US500 +5.0x, USTEC +4.1x |
| 5 | 2015-11-27 09:00 | session | -15.8% | Thanksgiving 2015. USTEC +18.0x, US500 +17.6x across the holiday |
| 6 | 2010-11-15 00:00 | weekend | -6.9% | Gold +2.5x, XAU -2.76% weekend gap |
| 7 | 2026-04-13 00:00 | weekend | -6.3% | Gold +2.4x (-2.24%) + USTEC (-1.41%) |
| 8 | 2017-02-21 09:00 | session | -4.8% | Presidents' Day 2017, 33x index stack, tiny gap |

**Live-realism grading matters here.** The 2016-era Dukascopy index feed closed ~11h overnight; a modern
23h feed (BlackBull) quotes through the night, so Brexit would have stopped the ORB longs out overnight at
~-1R each (~-2%, worse with limit-down slippage) instead of gapping -45.7%. US-holiday gaps (#2, #5, #8)
are partially softened the same way (Globex trades reduced holiday hours). **Pure weekend events (#3, #4,
#6, #7) are fully live-realistic — nobody quotes through a weekend.** So the honest worst-case for the
live book is **~-17% (observed) with the -45.7% reading as the halted-market bound.**

**Distribution over all 1,376 weekends (uncapped):**

| Threshold | Count | Frequency |
|---|---|---|
| worse than -1% | 80 | ~3 per year |
| worse than -2% | 33 | ~1 per 0.8 years |
| worse than -5% | 4 | ~1 per 6.6 years |
| worse than -10% | 2 | ~1 per 13 years |

p95 weekend loss 1.1%, p99 3.2%; worst -17.3%, 2nd -16.0%, 3rd -6.9%. Median weekend is 0.
Note: weekend gap P&L **nets +15.3 %-pts over 26 years** — the book is *paid* on average for weekend
exposure (consistent with the Friday-drift edge); the cost is the fat left tail above.

## 4. Exposure caps — tested and rejected as gap defense

Event-driven sim: when a new entry pushes gross notional/equity above the cap, ALL open positions scale
down proportionally (never scale back up). Return cost model is conservative (trimmed fraction earns
nothing thereafter). `out/cap_scan.csv`:

| Cap | Worst event | p99 weekend loss | Return kept | Binds |
|---|---|---|---|---|
| none | -45.7% | 3.2% | 100% (1,175.8 pts) | 0 |
| 60x | -45.7% | 3.2% | 100.0% | 5 |
| 40x | -45.7% | 3.2% | 99.1% | 44 |
| 20x | -45.7% | 2.9% | 72.5% | 784 |
| 10x | -45.7% | 2.3% | 1.6% | 3,350 |
| 5x | -23.0% | 1.8% | -70.9% (negative) | 7,311 |

Why caps fail: the worst events sat at **10-12x gross** — two concentrated index-long positions — far below
any cap that leaves the book alive. To force the worst event to -25% you need ~5x gross, which flips total
return negative. A cap is the wrong shape: the tail is *concentration x closure*, not *total size*.

**The obvious targeted fix is also dead.** "Flatten ORB before the close" was checked against the ledger:
32-33% of ORB trades span a market closure and those trades carry **all** of ORB's profit
(+1,061 wR combined vs **-851 wR** for the intraday-only remainder; span avg +0.93..+1.03R vs -0.37..-0.39R
non-span). The overnight/weekend hold IS the ORB edge — the gap tail is the price of that edge. This is
the book's fat-tail law again: filter the tail, kill the winners (memory: exit-rules-rejected,
loss-clustering-pattern). Also note: the 2026-06-29 risk-tune doubled ORB risk 0.5% -> 1.0% (best Ret/DD);
that same doubling doubled events #1-#5. It predates this study — an input for the go-live scale decision,
NOT a recommendation to selectively re-weight (per-module reweighting is a settled OOS-loser).

**What works: RISK_SCALE.** Every number in Section 3 scales linearly. At 0.5x: worst live-realistic
weekend -8.7%, 1-per-decade event ~-8%, p99 -1.6%.

## 5. Not in the deep ledger — must be added to the go-live weekend stack

- **EQ_Friday_Long (0.50%/index):** enters Friday close, exits +72h — deliberately held over EVERY weekend
  it fires. Notional median ~2.4x (US500) + ~1.8x (USTEC), p90 combined ~8x. Layered on event #3
  (2019-05-06) it would have added ~4.2x x ~-1.5% = ~-6%, taking the worst observed weekend to **~-23%**.
  The sleeve's edge is being paid for exactly this risk, but the go-live RISK_SCALE derivation must count it.
- **Carry_Long (3 pairs x 0.06%):** ~0.2x combined notional held continuously — negligible gap risk.
- **WTI_Donchian55_Short (0.50%):** WTI has the fattest weekend tail (worst adverse for a short: +12%
  Abqaiq 2019, +35% roll-affected 2020). At typical Donchian stop widths (~2-4% of price) notional is
  ~0.13-0.25x, so a +12% Sunday costs ~-1.5..-3% equity. Modest, but it is the one module whose *symbol*
  can gap double digits routinely.

## 6. Negative Balance Protection and cash at the broker

BlackBull (retail) advertises NBP; it must be confirmed in writing for the account type before go-live
(module_meta hard gate lists broker NBP status as an input). Implications:

- With NBP, the maximum loss of any gap event = cash at the broker. Without NBP, a beyond-observed event
  (-8% index weekend into a 12x stack, or an SNB-class open) can produce a NEGATIVE balance owed.
- **Keep at the broker only the operating float**: the ~$11-12K lot floor for the full book at current
  sizing, plus ~20% margin headroom (peak margin at 1:500 is ~13-17% of equity). Everything else stays at
  the bank; sweep profits monthly. Funding rule stands: small deposit -> test withdrawal -> scale.
- At a $12K float and RISK_SCALE=1.0, the worst observed live-realistic weekend (-17.3%, or ~-23% with the
  Friday sleeve) is ~-$2.1-2.8K — painful, survivable. The unobserved black swan costs the float, not the
  net worth. That, not an exposure cap, is the tail defense.

## 7. Bottom line for the RISK_SCALE re-derivation

At 1.0 the gap study alone does not force a cut (worst observed weekend -17.3%, ~-23% with Friday sleeve,
~1-per-decade). But it stacks on the honest ledger's -38.5% root maxDD / net-negative drought: a -20%
weekend landing mid-drawdown at 1.0 puts the account near -60% territory, where the compounding math and
the operator both break. This study therefore supports the standing expectation in `module_meta.py`:
**go-live RISK_SCALE materially below 1.0**, with the exact number set by the drawdown budget, this gap
tail (scaled 1:1), the Friday-sleeve add-on, and confirmed NBP.

---
*Reproduce: `PYTHONUTF8=1 python research/gap_tail/gap_tail_study.py`. Descriptive risk measurement —
no lookahead concerns. Caveats: exposures rebuilt from the honest deep ledger at today's MODULE_RISK_PCT;
sleeves absent from that ledger are handled in Section 5; H1 gap granularity understates intra-hour
liquidity holes (SNB-class); 2011-era index/WTI data holes excluded (>120h rule).*
