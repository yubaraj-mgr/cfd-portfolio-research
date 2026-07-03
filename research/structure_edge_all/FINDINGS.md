# Market-structure hunt — ALL remaining live symbols (2026-07-03)

Same protocol as gold/US500 (confirmed-pivot swings k=3/8, 6 families, RR 3/5/7,
pbf.sim + baseline-9 costs incl. short-SL ask surcharge, structural stops floored 1x ATR14,
allow_overlap=False). Symbols: USTEC, BTCUSD, EURUSD, USDJPY, AUDJPY, GBPJPY, USDCHF
(WTI excluded — no root/deep H1 in the golden path). Root screen: 51/252 pass ->
deep gate + 2x cost. Full log: `hunt_output.txt`. Redundancy: `redundancy_check.py`.

## Dead (do not re-hunt)
- **EURUSD**: everything. Longs bleed root (PF 0.34-0.90); the 2 short screen-passers die deep.
- **USDCHF**: everything (1 screen passer, fails deep halves).
- **BTCUSD**: no real claim — Dukascopy "deep" is only 2021-05+, the one passer
  (bos_long k3 rr7) is halves +43.9/+2.0 spike on N=109. Not tradeable evidence.
- **ALL shorts, ALL symbols**: bos_short/choch_short/premium_short PF 0.36-1.29, nothing
  survives both gates. FIFTH consecutive market where structure shorts bleed.
- **discount_long (buy-the-dip)**: dead or 2x-cost-fail everywhere. Now the 5th+ independent
  pullback null on this desk (incl. gold x2, US500).

## Survivors — structure LONGS again, on the trending symbols
| symbol | leaders (deep 2x-pass) | deep window | deep PF / sumR | drought 13-17 | corr vs own live module |
|---|---|---|---|---|---|
| **GBPJPY** | choch_long k8 rr3/5/7, bos_long k8 rr5/7, k3 rr7, choch k3 rr5 | 2000-26 (GFC incl.) | 1.45-1.61 / +83..+129R | **+14.5..+35.0R PAID** | +0.26 (GBPJPY_Long), book ~0 |
| **AUDJPY** | choch_long k8 rr3/5/7, bos_long k8 rr3/5 | 2000-26 | 1.17-1.64 / +43..+73R | ~flat (-1..+1R) | +0.23, book +0.11 |
| **USTEC** | choch_long k3 rr3/5, k8 rr5, bos_long k8 rr3 | 2011-26 only | 1.16-1.42 / +16..+73R | ~flat | +0.11..+0.34, book ~0 |
| USDJPY | bos_long + choch_long (13 variants) | **2018-26 ONLY — not deep** | 1.13-2.38 | no data | bos +0.58 = costume flag; choch +0.26 |

- **GBPJPY is the find of this hunt** — the only true-26yr symbol whose structure longs
  PAID the 2013-17 drought window (like US500 paid it on its shorter history), plateau
  across both k and all RRs, 2x-cost pass with margin, ~zero corr with the whole book.
  ~3-4.4R/yr per variant. Deep halves 2000-12 both positive on the k8 leaders.
- **AUDJPY k8 longs**: real on 26yr but modest (~2-3R/yr), drought-neutral.
- **USTEC**: mirrors the US500 finding on the sister index (expected — same underlying).
  Deep starts 2011; halves recent-tilted (choch k3 rr5: +6.8 / +65.7). If US500 structure
  ever deploys, USTEC version is a correlated sibling, NOT a diversifier.
- **USDJPY: PARK — unresolvable.** Dukascopy USDJPY H1 starts 2018-01, so its 13
  "deep passes" are just a second-source confirmation of the same momentum-tailwind era,
  and bos_long corr +0.58 vs live USDJPY_Long = momentum costume. No drought-era data
  exists in-repo to break the tie.

## Pattern (3rd confirmation)
Across gold, US500, and now 7 more symbols: **structure BREAK LONGS on trending
instruments are the only family that survives; shorts and dip-buys die everywhere.**
The edge is long trend-persistence harvested at structural break points — a cousin of
the book's momentum, kept honest only where corr stays low (GBPJPY/AUDJPY ~0.2).

## Disposition
NOT deployed. NOT in the mini. Candidates ranked: GBPJPY choch_long k8 rr5 (+ bos_long
k8 rr7) > AUDJPY choch_long k8 rr5 > USTEC (sibling of US500) > USDJPY (parked).
Next formal step if user wants: DSR screen + one-resolution rule (k8 for JPY crosses),
paper track alongside the US500 pair. Deploy-ONE-resolution rule applies per symbol.
