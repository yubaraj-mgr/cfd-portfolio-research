# -*- coding: utf-8 -*-
"""CAPPED martingale (user 2026-07-06): a STANDALONE grid, pre-sized so the whole ladder risks at
most 80% of the account -> even if the asset goes to ZERO you keep 20%. Question: does the 80% cap
make it safe/good? Two hidden killers:
  (1) RECOVERY: an 80% loss needs a 5x (400%) gain just to get back to even.
  (2) GEOMETRIC DRAG: the account COMPOUNDS, so a rare -80% is multiplied, not added. Even a tiny
      loss frequency destroys the compound return regardless of arithmetic EV.
Model each grid 'cycle': with prob w it completes for a small grind +g; else the asset falls through
the whole ladder = -80%. Compound over cycles; find the win rate you'd actually need."""
import numpy as np

L = 0.80   # capped loss (keep 20%)

print("(1) RECOVERY MATH - what an 80% loss costs you:")
print(f"   after a -80% loss you have 20% left; to get back to even you need a {1/(1-L):.0f}x (+{100*(1/(1-L)-1):.0f}%) gain")
for g in (0.02, 0.05, 0.10):
    n = np.log(1 / (1 - L)) / np.log(1 + g)
    print(f"   at +{100*g:.0f}% grind per winning cycle: need {n:.0f} straight wins to recover ONE 80% loss")

print("\n(2) REQUIRED WIN RATE - for the grid to COMPOUND positively (geometric mean >= 1):")
print(f"   {'grind g':>9}{'break-even win rate':>22}{'  (lose 80% only rarer than this)'}")
for g in (0.02, 0.05, 0.10, 0.20):
    # geometric mean = (1+g)^w * (1-L)^(1-w) >= 1  ->  w*ln(1+g) + (1-w)*ln(0.2) >= 0
    a, b = np.log(1 + g), np.log(1 - L)
    w_be = -b / (a - b)
    print(f"   +{100*g:>5.0f}%{100*w_be:>20.1f}%")

print("\n(3) SIMULATE - median COMPOUND account multiple after 100 grid cycles:")
print(f"   {'win rate':>9}" + "".join(f"{'g='+str(int(100*g))+'%':>10}" for g in (0.02, 0.05, 0.10)))
rng = np.random.default_rng(20260706)
for w in (0.80, 0.90, 0.95, 0.98, 0.99):
    row = f"   {100*w:>7.0f}%"
    for g in (0.02, 0.05, 0.10):
        finals = []
        for _ in range(4000):
            wins = rng.random(100) < w
            mult = np.prod(np.where(wins, 1 + g, 1 - L))
            finals.append(mult)
        med = np.median(finals)
        row += f"{med:>10.2f}"
    print(row)
print("   (1.00 = break-even; <1 = you LOST money even though you 'only' lose 80% and keep 20%)")

print("\n(4) P(you EVER hit the -80% wipe) over many cycles, at 95% per-cycle win rate:")
for cycles in (20, 50, 100, 250):
    p = 1 - 0.95 ** cycles
    print(f"   over {cycles:>3} cycles: {100*p:.1f}%")
print("   -> run it long enough and the 80% loss is a CERTAINTY, not a tail.")
