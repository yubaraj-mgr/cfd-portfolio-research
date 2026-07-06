# -*- coding: utf-8 -*-
"""MARTINGALE reality check on the REAL gold book. Martingale = double the bet after every loss,
reset on a win ('a win recovers everything + 1 unit'). The seduction: you almost always grind small
gains. The trap: a losing STREAK doubles the bet past your whole account, and ruin is a HARD barrier
- once you can't place the next bet, game over, no matter what the next trade would have been.
Our gold book is ~15% win rate = 85% LOSS rate = long streaks. Simulate it and show the ruin."""
import pathlib
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "mini_v5"))
from build_pressure import assemble

d = assemble()
d["exit_dt"] = pd.to_datetime(d["exit_dt"])
g = d[d.module.astype(str).str.startswith("XAUUSD") & pd.notna(d.r_net)].sort_values("exit_dt")
r = g.r_net.values                       # real R outcomes (~-1 loss, +7 win runners)
win_rate = (r > 0).mean()
# longest real losing streak
streak = mx = 0
for x in r:
    streak = streak + 1 if x <= 0 else 0; mx = max(mx, streak)
print(f"gold trades: {len(r)}   win rate {100*win_rate:.1f}%  (loss rate {100*(1-win_rate):.1f}%)")
print(f"longest ACTUAL losing streak in the book: {mx} in a row\n")

# how many doublings before the bet exceeds the account, per base risk %
E0 = 12000.0
print("doubling ceiling (consecutive losses until base x 2^k > whole $12k account):")
for basef in (0.005, 0.01, 0.02):
    base = basef * E0; k = 0
    while base * (2 ** k) <= E0:
        k += 1
    p_streak = (1 - win_rate) ** k
    print(f"  base {100*basef:.1f}% (${base:.0f}): ruin at {k} losses in a row  "
          f"(P of {k}-loss streak at any point = {100*p_streak:.1f}%)")


def martingale(seq, basef, cap_reset=True):
    eq = E0; base = basef * E0; cl = 0; maxbet = base
    for i, x in enumerate(seq):
        bet = base * (2 ** cl)
        if bet > eq:                       # can't fund the next bet = RUIN
            return i, eq, maxbet, "cannot fund bet"
        maxbet = max(maxbet, bet)
        eq += bet * x                      # P&L = risk$ * R
        if eq <= 0:
            return i, eq, maxbet, "equity <= 0"
        cl = cl + 1 if x <= 0 else 0
    return None, eq, maxbet, "survived"


print("\nMARTINGALE on the REAL gold sequence (double after loss, reset on win):")
for basef in (0.005, 0.01, 0.02):
    idx, eq, mb, why = martingale(r, basef)
    tag = f"RUINED at trade #{idx} of {len(r)} ({why}); peak bet ${mb:,.0f}" if idx is not None else f"survived, eq ${eq:,.0f}"
    print(f"  base {100*basef:.1f}%: {tag}")

print("\nMONTE CARLO - ruin probability over random orderings of the SAME trades (N=2000):")
rng = np.random.default_rng(20260706)
for basef in (0.005, 0.01, 0.02):
    ruins = 0; trades_to_ruin = []
    for _ in range(2000):
        idx, eq, mb, why = martingale(rng.permutation(r), basef)
        if idx is not None:
            ruins += 1; trades_to_ruin.append(idx)
    med = int(np.median(trades_to_ruin)) if trades_to_ruin else -1
    print(f"  base {100*basef:.1f}%: ruin in {100*ruins/2000:.1f}% of runs; median ruin by trade #{med}")

# contrast: our ACTUAL fixed-fractional book never ruins
print("\nCONTRAST - our ACTUAL flat/fixed sizing on the same trades:")
eq = E0
for x in r:
    eq += 0.01 * E0 * x                    # constant 1% risk, no doubling
print(f"  fixed 1% risk: final eq ${eq:,.0f}, never a funding-ruin (bet never grows past account).")
print("  Martingale = POSITIVE win rate of tiny gains + one catastrophic wipeout = NEGATIVE skew.")
print("  Our momentum edge = the OPPOSITE (small losses, rare big wins = positive skew). Bolting")
print("  martingale on INVERTS the book from survivable to ruinous.")
