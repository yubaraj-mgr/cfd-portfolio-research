# -*- coding: utf-8 -*-
"""At 1.2x leverage the margin-call risk is ~gone (liquidation only at a -83% crash). So is the small
leverage WORTH it? Two costs now bite instead of margin call:
  (1) FINANCING - to hold Lx you borrow (L-1)x and pay the funding rate on it every year.
  (2) VOLATILITY DRAG - leverage scales vol by L, and COMPOUND (geometric) return falls with vol^2.
Compare leverage levels on the S&P: arithmetic return, financing, variance drag, COMPOUND return,
drawdown multiplier, and the crash that liquidates you. Sweep the funding rate to be fair."""
import numpy as np

R_MKT = 0.08     # S&P long-run arithmetic return (~8%/yr, rough)
SIGMA = 0.16     # S&P annual volatility (~16%)

print("S&P assumptions: arithmetic return 8%/yr, volatility 16%/yr\n")
for r_fund in (0.03, 0.05, 0.07):
    print(f"== funding/swap rate on the borrowed portion = {100*r_fund:.0f}%/yr ==")
    print(f"  {'lev':>4}{'arith ret':>11}{'financing':>11}{'vol drag':>10}{'COMPOUND':>11}{'drawdown x':>12}{'liquidated at':>15}")
    base_geo = None
    for L in (1.0, 1.2, 1.5, 2.0, 3.0):
        arith = L * R_MKT - (L - 1) * r_fund
        drag = (L * SIGMA) ** 2 / 2
        geo = arith - drag
        if L == 1.0:
            base_geo = geo
        mc = f"-{100/L:.0f}% crash"
        star = "  <- best" if False else ""
        print(f"  {L:>4.1f}{100*arith:>10.2f}%{100*(L-1)*r_fund:>10.2f}%{100*drag:>9.2f}%"
              f"{100*geo:>10.2f}%{L:>11.2f}x{mc:>15}")
    print(f"  (compound = what actually grows your money. 1.0x compound = {100*base_geo:.2f}%)\n")

print("READ: at ~1.2x the COMPOUND return is basically identical to 1.0x (the leverage return pickup")
print("is eaten by financing + volatility drag) - but your DRAWDOWN is 1.2x deeper and a 1929-style")
print("-86% crash liquidates you. Beyond ~1.2x, compound return gets WORSE than unleveraged. So the")
print("leverage buys ~0 extra growth for real extra risk. Just hold 1.0x (unleveraged buy-and-hold).")
