# Robustness Grid — H1 Compression Breakout Runner v1.0 (spec section 28)

- **Run**: 2026-07-02, `research/breakout_runner/robustness_grid.py` on `engine.py` (spec-exact,
  house honesty overlay). Version A, cost model **CM2** (max(real, snapshot) spread x1.5 friction
  + FX commission + swap), **0.25% risk**, equity base $12,000, compounding, per-symbol runs
  (no portfolio caps), window 2018-01-01 -> data end (2026-06-26/27).
- **One-at-a-time from base** (range=20, stopmult=1.8, buffer=0.2, compmult=3.0, timestop=8).
  NO optimization, NO winner-picking. The 19 grid cells contain the base value once per
  parameter row; base was SIMULATED once = **15 unique configs x 8 symbols = 120 runs**
  (long-form data: `out/robustness_grid.csv`).
- Sanity: the grid's base row reproduces the standalone base run exactly (XAUUSD n=540,
  +22.86R, PF 1.090, maxDD -42.96R = `summary_XAUUSD_A_CM2_0.25pct.json`).
- **Actual data coverage** (ASSUMPTIONS.md sec 1): BTCUSD genuine H1 only from **2023-05**,
  USDJPY only from **2022-10** — those two columns cover ~3 / ~3.7 years, not 2018+.
  NAS100/US500 from 2013 (window starts 2018), others full.

## Headline matrix — total R (CM2) per config x symbol

| param | value | XAUUSD | BTCUSD | NAS100 | US500 | USOIL | USDJPY | GBPJPY | EURUSD | BOOK sum |
|---|---|---|---|---|---|---|---|---|---|---|
| Range length | 15H | +8.2 | +23.6 | +3.0 | -59.8 | -211.0 | -1.5 | -0.4 | -30.6 | -268.4 |
| Range length | 20H (base) | +22.9 | +30.1 | +1.0 | -22.8 | -149.8 | +5.8 | +11.0 | +0.4 | -101.4 |
| Range length | 30H | +50.0 | +10.7 | +14.5 | -32.5 | -140.0 | -6.1 | -3.7 | -14.9 | -121.9 |
| Range length | 40H | +37.5 | +8.1 | +17.1 | -21.5 | -147.1 | -2.2 | +2.5 | -8.8 | -114.2 |
| ATR stop mult | 1.5 | +22.0 | +24.8 | +28.9 | +1.3 | -216.5 | +12.1 | +25.7 | -55.5 | -157.2 |
| ATR stop mult | 1.8 (base) | +22.9 | +30.1 | +1.0 | -22.8 | -149.8 | +5.8 | +11.0 | +0.4 | -101.4 |
| ATR stop mult | 2.0 | -0.4 | +24.2 | -10.5 | -15.0 | -142.6 | +21.7 | +16.1 | +8.7 | -97.8 |
| ATR stop mult | 2.5 | -9.7 | -4.8 | +5.1 | -17.6 | -121.1 | +32.9 | +10.8 | -24.2 | -128.5 |
| Breakout buffer | 0.1 | +40.5 | +35.5 | +6.2 | -29.6 | -165.8 | +6.3 | +5.4 | -6.7 | -108.3 |
| Breakout buffer | 0.2 (base) | +22.9 | +30.1 | +1.0 | -22.8 | -149.8 | +5.8 | +11.0 | +0.4 | -101.4 |
| Breakout buffer | 0.3 | +25.7 | +21.9 | +8.7 | -27.3 | -121.8 | +2.7 | +5.0 | +1.3 | -83.8 |
| Breakout buffer | 0.5 | +20.2 | +27.8 | +7.4 | -8.7 | -83.0 | -1.0 | +18.0 | -2.5 | -21.8 |
| Compression mult | 2.5x | +23.6 | +30.1 | +3.2 | -22.9 | -157.0 | +7.1 | +11.4 | -1.9 | -106.5 |
| Compression mult | 3.0x (base) | +22.9 | +30.1 | +1.0 | -22.8 | -149.8 | +5.8 | +11.0 | +0.4 | -101.4 |
| Compression mult | 3.5x | +39.8 | +31.2 | -2.8 | -26.0 | -149.8 | +3.6 | +12.2 | +6.5 | -85.2 |
| Time stop | 6 | +20.5 | +28.6 | +0.3 | -11.3 | -165.8 | +4.2 | +5.6 | -7.9 | -125.9 |
| Time stop | 8 (base) | +22.9 | +30.1 | +1.0 | -22.8 | -149.8 | +5.8 | +11.0 | +0.4 | -101.4 |
| Time stop | 12 | +17.9 | +26.3 | +0.0 | -15.1 | -151.0 | +5.2 | +20.0 | +6.9 | -89.8 |
| Time stop | none | +11.1 | +22.1 | -4.0 | -15.1 | -157.8 | +1.6 | +16.4 | +0.4 | -125.3 |

Book sum ex-USOIL, for reference (USOIL is a catastrophic bleeder in every cell and swamps
the sum): base +48.4; range15 -57.4; range30 +18.1; range40 +32.8; stop1.5 +59.3; stop2.0
+44.8; stop2.5 -7.4; buf0.1 +57.5; buf0.3 +38.1; buf0.5 +61.2; comp2.5 +50.5; comp3.5 +64.6;
ts6 +39.9; ts12 +61.2; ts_none +32.5. Even the best ex-USOIL cell is ~+65R over ~2,600
trades (~+0.025R/trade) — friction-level, not an edge.

## Full grid — n / total R / PF / maxDD(R), CM2

### Range length

| value | XAUUSD | BTCUSD | NAS100 | US500 | USOIL | USDJPY | GBPJPY | EURUSD |
|---|---|---|---|---|---|---|---|---|
| 15H | 585 / +8.2 / 1.03 / -48.9 | 271 / +23.6 / 1.20 / -19.2 | 650 / +3.0 / 1.01 / -36.9 | 662 / -59.8 / 0.84 / -67.2 | 695 / -211.0 / 0.60 / -220.2 | 250 / -1.5 / 0.99 / -13.8 | 522 / -0.4 / 1.00 / -26.9 | 637 / -30.6 / 0.90 / -46.6 |
| 20H (base) | 540 / +22.9 / 1.09 / -43.0 | 233 / +30.1 / 1.31 / -11.8 | 600 / +1.0 / 1.00 / -32.3 | 623 / -22.8 / 0.93 / -40.3 | 599 / -149.8 / 0.66 / -157.4 | 230 / +5.8 / 1.06 / -15.2 | 465 / +11.0 / 1.05 / -17.9 | 580 / +0.4 / 1.00 / -32.6 |
| 30H | 471 / +50.0 / 1.24 / -44.8 | 198 / +10.7 / 1.12 / -11.6 | 533 / +14.5 / 1.05 / -27.8 | 539 / -32.5 / 0.89 / -44.0 | 541 / -140.0 / 0.65 / -150.2 | 199 / -6.1 / 0.93 / -21.2 | 410 / -3.7 / 0.98 / -20.4 | 511 / -14.9 / 0.94 / -41.7 |
| 40H | 433 / +37.5 / 1.19 / -42.8 | 169 / +8.1 / 1.10 / -13.6 | 511 / +17.1 / 1.07 / -25.7 | 526 / -21.5 / 0.93 / -39.0 | 514 / -147.1 / 0.61 / -162.1 | 179 / -2.2 / 0.97 / -16.6 | 373 / +2.5 / 1.01 / -20.2 | 476 / -8.8 / 0.96 / -37.6 |

### ATR stop mult

| value | XAUUSD | BTCUSD | NAS100 | US500 | USOIL | USDJPY | GBPJPY | EURUSD |
|---|---|---|---|---|---|---|---|---|
| 1.5 | 556 / +22.0 / 1.08 / -56.4 | 244 / +24.8 / 1.21 / -19.7 | 609 / +28.9 / 1.08 / -34.9 | 626 / +1.3 / 1.00 / -34.7 | 619 / -216.5 / 0.58 / -224.1 | 234 / +12.1 / 1.11 / -15.9 | 476 / +25.7 / 1.11 / -22.3 | 590 / -55.5 / 0.83 / -77.3 |
| 1.8 (base) | 540 / +22.9 / 1.09 / -43.0 | 233 / +30.1 / 1.31 / -11.8 | 600 / +1.0 / 1.00 / -32.3 | 623 / -22.8 / 0.93 / -40.3 | 599 / -149.8 / 0.66 / -157.4 | 230 / +5.8 / 1.06 / -15.2 | 465 / +11.0 / 1.05 / -17.9 | 580 / +0.4 / 1.00 / -32.6 |
| 2.0 | 519 / -0.4 / 1.00 / -44.6 | 231 / +24.2 / 1.26 / -11.2 | 603 / -10.5 / 0.96 / -32.9 | 610 / -15.0 / 0.95 / -50.5 | 595 / -142.6 / 0.64 / -153.0 | 225 / +21.7 / 1.26 / -10.9 | 461 / +16.1 / 1.09 / -13.8 | 579 / +8.7 / 1.03 / -31.6 |
| 2.5 | 501 / -9.7 / 0.95 / -35.5 | 233 / -4.8 / 0.94 / -12.5 | 597 / +5.1 / 1.02 / -25.9 | 609 / -17.6 / 0.93 / -29.8 | 581 / -121.1 / 0.64 / -133.8 | 228 / +32.9 / 1.46 / -8.2 | 454 / +10.8 / 1.07 / -16.1 | 572 / -24.2 / 0.89 / -46.6 |

### Breakout buffer

| value | XAUUSD | BTCUSD | NAS100 | US500 | USOIL | USDJPY | GBPJPY | EURUSD |
|---|---|---|---|---|---|---|---|---|
| 0.1 | 571 / +40.5 / 1.15 / -42.5 | 255 / +35.5 / 1.34 / -13.3 | 630 / +6.2 / 1.02 / -37.5 | 648 / -29.6 / 0.92 / -44.7 | 640 / -165.8 / 0.64 / -173.0 | 242 / +6.3 / 1.06 / -17.9 | 501 / +5.4 / 1.03 / -19.6 | 622 / -6.7 / 0.98 / -34.8 |
| 0.2 (base) | 540 / +22.9 / 1.09 / -43.0 | 233 / +30.1 / 1.31 / -11.8 | 600 / +1.0 / 1.00 / -32.3 | 623 / -22.8 / 0.93 / -40.3 | 599 / -149.8 / 0.66 / -157.4 | 230 / +5.8 / 1.06 / -15.2 | 465 / +11.0 / 1.05 / -17.9 | 580 / +0.4 / 1.00 / -32.6 |
| 0.3 | 494 / +25.7 / 1.11 / -33.3 | 207 / +21.9 / 1.24 / -10.4 | 557 / +8.7 / 1.03 / -32.2 | 567 / -27.3 / 0.91 / -38.7 | 537 / -121.8 / 0.69 / -139.0 | 210 / +2.7 / 1.03 / -15.8 | 426 / +5.0 / 1.03 / -18.9 | 522 / +1.3 / 1.00 / -29.7 |
| 0.5 | 389 / +20.2 / 1.10 / -24.6 | 175 / +27.8 / 1.35 / -10.9 | 483 / +7.4 / 1.03 / -27.5 | 482 / -8.7 / 0.97 / -37.8 | 449 / -83.0 / 0.75 / -103.5 | 169 / -1.0 / 0.99 / -13.0 | 338 / +18.0 / 1.11 / -18.9 | 434 / -2.5 / 0.99 / -31.0 |

### Compression mult

| value | XAUUSD | BTCUSD | NAS100 | US500 | USOIL | USDJPY | GBPJPY | EURUSD |
|---|---|---|---|---|---|---|---|---|
| 2.5x | 532 / +23.6 / 1.09 / -42.6 | 233 / +30.1 / 1.31 / -11.8 | 596 / +3.2 / 1.01 / -32.7 | 602 / -22.9 / 0.93 / -41.4 | 590 / -157.0 / 0.64 / -164.6 | 226 / +7.1 / 1.07 / -14.7 | 454 / +11.4 / 1.06 / -17.2 | 566 / -1.9 / 0.99 / -31.2 |
| 3.0x (base) | 540 / +22.9 / 1.09 / -43.0 | 233 / +30.1 / 1.31 / -11.8 | 600 / +1.0 / 1.00 / -32.3 | 623 / -22.8 / 0.93 / -40.3 | 599 / -149.8 / 0.66 / -157.4 | 230 / +5.8 / 1.06 / -15.2 | 465 / +11.0 / 1.05 / -17.9 | 580 / +0.4 / 1.00 / -32.6 |
| 3.5x | 562 / +39.8 / 1.15 / -36.4 | 240 / +31.2 / 1.32 / -11.0 | 622 / -2.8 / 0.99 / -32.8 | 647 / -26.0 / 0.93 / -44.6 | 618 / -149.8 / 0.66 / -157.4 | 239 / +3.6 / 1.04 / -15.7 | 478 / +12.2 / 1.06 / -18.2 | 591 / +6.5 / 1.02 / -27.7 |

### Time stop

| value | XAUUSD | BTCUSD | NAS100 | US500 | USOIL | USDJPY | GBPJPY | EURUSD |
|---|---|---|---|---|---|---|---|---|
| 6 | 553 / +20.5 / 1.08 / -38.6 | 237 / +28.6 / 1.30 / -9.9 | 625 / +0.3 / 1.00 / -33.4 | 637 / -11.3 / 0.97 / -38.8 | 613 / -165.8 / 0.62 / -175.2 | 234 / +4.2 / 1.04 / -11.6 | 472 / +5.6 / 1.03 / -22.0 | 590 / -7.9 / 0.97 / -28.1 |
| 8 (base) | 540 / +22.9 / 1.09 / -43.0 | 233 / +30.1 / 1.31 / -11.8 | 600 / +1.0 / 1.00 / -32.3 | 623 / -22.8 / 0.93 / -40.3 | 599 / -149.8 / 0.66 / -157.4 | 230 / +5.8 / 1.06 / -15.2 | 465 / +11.0 / 1.05 / -17.9 | 580 / +0.4 / 1.00 / -32.6 |
| 12 | 523 / +17.9 / 1.07 / -50.6 | 234 / +26.3 / 1.26 / -14.6 | 582 / +0.0 / 1.00 / -32.1 | 612 / -15.1 / 0.96 / -40.1 | 597 / -151.0 / 0.66 / -158.7 | 226 / +5.2 / 1.05 / -16.2 | 449 / +20.0 / 1.10 / -21.2 | 571 / +6.9 / 1.02 / -31.4 |
| none | 515 / +11.1 / 1.04 / -51.8 | 231 / +22.1 / 1.21 / -14.6 | 563 / -4.0 / 0.99 / -33.4 | 581 / -15.1 / 0.96 / -41.2 | 585 / -157.8 / 0.65 / -164.8 | 217 / +1.6 / 1.02 / -12.6 | 443 / +16.4 / 1.08 / -17.9 | 559 / +0.4 / 1.00 / -33.9 |

## Per-symbol cell stats (15 unique configs)

| symbol | cells R>0 | R range | PF range | read |
|---|---|---|---|---|
| XAUUSD | 13/15 | -9.7 .. +50.0 | 0.95 .. 1.24 | positive plateau, but DIES at stopmult >= 2.0 |
| BTCUSD | 14/15 | -4.8 .. +35.5 | 0.94 .. 1.35 | most consistent — but only ~3 yrs of data |
| NAS100 | 12/15 | -10.5 .. +28.9 | 0.96 .. 1.08 | noise band around zero (PF 0.96-1.08) |
| US500 | 1/15 | -59.8 .. +1.3 | 0.84 .. 1.00 | loses in essentially every cell |
| USOIL | 0/15 | -216.5 .. -83.0 | 0.58 .. 0.75 | catastrophic in ALL cells |
| USDJPY | 11/15 | -6.1 .. +32.9 | 0.93 .. 1.46 | sign-flips on range; best cell is a spike (~3.7 yrs data) |
| GBPJPY | 13/15 | -3.7 .. +25.7 | 0.98 .. 1.11 | thin positive, base is the best range cell (spike) |
| EURUSD | 6/15 | -55.5 .. +8.7 | 0.83 .. 1.03 | noise around zero, violent stop-mult swings |

## Per-parameter stability read (does the edge survive neighbor cells?)

**Range length — NOT stable.** The gradient points in opposite directions per symbol:
XAUUSD wants longer (8 -> 23 -> 50 -> 38), BTCUSD wants shorter (24 -> 30 -> 11 -> 8),
NAS100 wants longer, GBPJPY/EURUSD/USDJPY are positive ONLY at the base 20H cell and flip
negative on both neighbors (GBPJPY +11.0 vs -0.4/-3.7; EURUSD +0.4 vs -30.6/-14.9). When
three symbols' profitability exists only in the exact base cell, that cell is a spike, not
a plateau. 15H is the worst cell book-wide (-268R) — more signals, more cost bleed.

**ATR stop mult — NOT stable, and it exposes the gold result as fragile.** XAUUSD dies
above 1.8 (+22.9 -> -0.4 -> -9.7): the base stop is sitting on the edge of its profitable
zone. USDJPY runs the OPPOSITE gradient (monotone up, best at 2.5 with PF 1.46 — its best
cell anywhere, classic small-sample artifact on 3.7 yrs of data). EURUSD swings -55.5 ->
+0.4 -> +8.7 -> -24.2 with no pattern. Opposite gradients across symbols on the same knob =
the knob is fitting noise, not shaping an edge.

**Breakout buffer — the most stable knob, but stability of a near-zero edge.** XAUUSD,
BTCUSD, NAS100 stay positive in all 4 cells; USOIL improves monotonically as the buffer
rises (-166 -> -150 -> -122 -> -83) simply because fewer trades = less bleed, and US500's
"best" cell (buf 0.5, -8.7R) is still negative. The book-sum improvement toward buf 0.5
(-21.8) is almost entirely "trade USOIL less". Direction is consistent (bigger buffer =
fewer trades, smaller DD, similar thin R), which is the one genuinely robust finding —
and it is a cost/turnover statement, not an edge statement.

**Compression mult — inert.** Changing 2.5x/3.0x/3.5x moves n by only ~1-4% and R by a few
R on every symbol (BTCUSD 2.5x is literally identical to base — the constraint never binds
tighter). The "range < k x ATR" test is almost never the binding compression filter; the
other 4 compression conditions decide. Neither fragile nor helpful — this filter could be
any of the three values and nothing changes materially.

**Time stop — mild and mostly consistent.** Effects are small (a few R). XAUUSD/BTCUSD/
NAS100 degrade slightly as the time stop loosens toward none (gold +22.9 -> +11.1, DD
-43 -> -52); GBPJPY prefers 12/none (+20.0/+16.4 vs +5.6 at 6). No cell flips any symbol's
sign except NAS100 at none (-4.0, from ~0). The time stop is a modest DD-trimmer, not an
edge source.

## Bottom line (no sugarcoat)

1. **There is no robust edge to protect.** The base book at CM2 sums to **-101R across the
   8 per-symbol runs** (and the previously-run true portfolio with caps was -131R, PF 0.92).
   Robustness analysis of a negative-expectation system is academic.
2. **The only cells that look alive are XAUUSD and BTCUSD** (PF ~1.1-1.35), and each fails a
   robustness smell test: gold's profit vanishes one stop-mult step away (2.0 -> break-even,
   2.5 -> negative), and BTC rests on ~3 years of genuine H1 data (2023-05+) — too short to
   call anything. NAS100/EURUSD are PF~1.00 noise. US500 and USOIL lose in essentially
   every cell; USOIL is a -83 to -216R disaster no parameter setting fixes.
3. **Neighbor-cell test verdict: spike, not plateau**, for every symbol whose base cell is
   positive except (weakly) BTCUSD and XAUUSD-on-buffer. GBPJPY/EURUSD/USDJPY are positive
   only at the exact base range setting. Opposite per-symbol gradients on range and stop
   mult are the signature of a system fitting noise.
4. **The one consistent monotone effect is turnover**: bigger buffer -> fewer trades ->
   less cost bleed -> shallower DD. That is arithmetic, not alpha.
5. This is consistent with the desk's priors: the strategy is another momentum-breakout
   costume, and its five score filters do not rescue it from spread+swap at CM2. No
   parameter cell in this grid produces something worth taking to the next gate.

*Caveats: per-symbol runs (no portfolio caps interaction); CM2 charges today's swap levels
across all history (forward-looking convention); maxDD in R at trade granularity; BTCUSD/
USDJPY columns cover only ~3/~3.7 years of genuine H1 (data-vendor artifact, see
ASSUMPTIONS.md sec 1).*
