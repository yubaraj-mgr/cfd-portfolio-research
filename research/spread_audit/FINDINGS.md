# Spread-by-hour + rollover-execution audit (2026-07-12)

Closes the standing OPEN item "measure live gold spread by hour" ([[monthly-bias-null]])
and tests deep-research finding #5 (the "rollover spread leak / free money"). READ-ONLY
MT5 pull, no orders. Scripts: measure_spread_by_hour.py (PART A), entry_hour_leak.py
(PART B). Data: BlackBullMarkets-Demo 912225, 60 days M1, 2026-07-12.

## Headline: the rollover "free money" is mostly a NON-issue for our book — but the
## audit surfaced a real, different leak: US500 (and EURUSD) spreads are UNDER-MODELED.

## PART A — measured spread by server hour (server 00:00 = 17:00 NY = rollover)
- **Gold: NO damaging spike.** Median 0.12 all day, peaks 0.16 at hour 23; hour 00 has
  ~no M1 bars (the daily gold break). Our backtest models a FLAT 0.19 — i.e. MORE than
  even the worst gold hour. Gold cost is modeled CONSERVATIVELY. The "gold rollover
  spike will hurt us" fear is FALSE.
- **The pairs that DO spike are the JPY crosses:** GBPJPY x2.5 (0.019 -> 0.048 at
  rollover), AUDJPY x1.9, CADJPY x1.9, NZDJPY x1.5. Real, but see Part B.
- EURUSD / USDJPY / USDCHF / WTI: flat, no rollover spike. NAS100/US500: mild.

## PART B — do our LIVE modules enter in the expensive hours? (16,030 live trades)
| symbol | modeled | trade-wt measured | ratio | % entries in spike | verdict |
|---|---|---|---|---|---|
| XAUUSD.a | 0.19 | 0.127 | **0.67** | 7% | CONSERVATIVE (over-charged 33%) |
| AUDJPY.a | 0.024 | 0.024 | 0.99 | 13% | fine (entries cluster 1-5h, cheap) |
| GBPJPY.a | 0.020 | 0.021 | 1.07 | 8% | fine (entries cluster 10-11h London) |
| USDJPY.a | 0.012 | 0.013 | 1.06 | 7% | fine |
| **US500.a** | **0.41** | **0.61** | **1.48** | 3% | **UNDER-MODELED +48%** |
| **EURUSD.a** | 0.00010 | 0.00016 | **1.63** | 36% | **UNDER-MODELED +63%** (tiny abs, low-risk module) |

**The rollover spike is real but we DODGE it:** the JPY crosses that spike at 23-00
enter their trades in the London morning / early hours where spread is cheap (AUDJPY
ratio 0.99, GBPJPY 1.07). Gold — 62% of the book — is over-modeled. So there is NO
rollover execution money to harvest by rescheduling: our strategies already don't trade
the spike. Deep-research finding #5, as a "reschedule around rollover" lever, is a
non-actionable NULL for this book.

## The REAL finding (a live-vs-backtest cost drift, not an hour problem)
- **US500 spread on the demo measures ~0.61 vs our modeled 0.41 (+48%).** It's a FLAT
  under-model (only 3% of US500 entries are near rollover; they cluster 17-20h US
  session). US500 modules = ORB + BOS/CHOCH structure. Live US500 will run WORSE than
  backtest on cost by ~0.20 index-pts/trade. This is a reconcile-the-two-engines flag.
- **EURUSD +63%** but the absolute gap (0.00006) is trivial and the only live EURUSD
  module (MR_DipFade) is sized 0.5% — immaterial, note only.
- **Gold is over-charged by 33%** — we could tighten 0.19 -> ~0.13 to be accurate, but
  conservative-on-cost is the safe error; leave it.

## Recommendation (NOT auto-applied — cost-model change touches the golden master)
1. **US500 is the one worth acting on.** Before changing pbf's SPREAD_PRICE["US500.a"]
   0.41 -> ~0.6, CONFIRM on a funded/raw account: demo spreads are frequently marked up
   vs live-raw, so the 0.61 may not be the real trading cost. If it holds, raise it and
   regenerate + re-baseline the golden master (per CLAUDE.md cost-change rule). This
   LOWERS backtested US500 module returns (honesty fix), it does not add money.
2. Gold / JPY / rollover: no action — model is conservative or accurate; close the item.
3. Swap (triple-Wed) was NOT re-measured here (spread-only audit); our swap model
   already charges Wed-3x, so no open gap there.

Net: the audit found no free money (we already avoid the spike) but did its real job —
caught a ~50% US500 spread under-model that makes the backtest optimistic on that sleeve.
That's a reconciliation win, pending a funded-spread confirm before touching the master.
