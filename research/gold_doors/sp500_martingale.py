# -*- coding: utf-8 -*-
"""'Martingale on S&P 500 = 100% win rate, only lose if it goes to zero.' Falsify honestly - S&P IS
special (drift, always recovered in US history), so the ZERO tail is remote. But three killers:
  (1) MARGIN CALL (fatal for CFDs): a LEVERAGED grid gets force-liquidated DURING the drawdown,
      before the recovery. 'S&P always recovers' only helps someone who can hold to the bottom.
  (2) TIME UNDERWATER: S&P recoveries take YEARS (dot-com ~7yr, GFC ~5yr, 1929 ~25yr). You hold a
      huge loss for years, not grind quick profits. And 1929 fell -86% > the 80% cap.
  (3) SURVIVORSHIP: 'index always recovers fast' is US-specific. Japan's Nikkei peaked 1989 and took
      ~35 YEARS to reclaim it. Betting 80% on uninterrupted recovery is one country's luck, not a law.
Plus: unleveraged, this is just BUY-AND-HOLD with extra steps (and CFD swap bleed)."""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")

print("(1) MARGIN CALL - the S&P drop that force-liquidates a LEVERAGED CFD grid:")
print("    (you're wiped at roughly a 1/leverage drop, BEFORE any recovery)")
for lev in (1, 2, 3, 5, 10, 20):
    print(f"    {lev:>2}x leverage -> liquidated at a -{100/lev:.0f}% S&P move")
print("    S&P routinely falls -20% (corrections) and has fallen -34% (2020), -49% (2000),")
print("    -57% (2008), -86% (1929). So above ~1-2x you're liquidated in a NORMAL selloff.")

# (2) real drawdowns + recovery time in the data we have (US500 2011-2026)
df = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "US500.a_Daily.csv")
df.columns = [c.lower() for c in df.columns]
df["dt"] = pd.to_datetime(df["date"].str.replace(".", "-", regex=False))
df = df.sort_values("dt").reset_index(drop=True)
c = df.close.values; dt = df.dt.values
peak = np.maximum.accumulate(c); dd = c / peak - 1
print(f"\n(2) US500 in our data ({pd.Timestamp(dt[0]).date()}..{pd.Timestamp(dt[-1]).date()}): "
      f"worst drawdown {100*dd.min():.0f}%")
# recovery time for the worst dip
tr = dd.argmin(); pk = c[:tr+1].argmax()
rec = next((i for i in range(tr, len(c)) if c[i] >= c[pk]), None)
if rec:
    yrs = (dt[rec]-dt[pk])/np.timedelta64(365,'D')
    print(f"    worst dip {pd.Timestamp(dt[pk]).date()} (peak) -> trough {100*dd.min():.0f}% -> "
          f"recovered {pd.Timestamp(dt[rec]).date()} = {yrs:.1f} yr underwater")
print("    HISTORICAL (outside our data, well documented):")
for name, drop, yrs in [("2000 dot-com", -49, 7), ("2007-09 GFC", -57, 5), ("1929 crash", -86, 25),
                        ("Japan Nikkei 1989", -80, 35)]:
    flag = "  <- EXCEEDED the 80% cap" if drop <= -80 else ""
    print(f"      {name:20} {drop:>4}%   ~{yrs:>2} yrs to recover{flag}")

print("\n(3) THE PUNCHLINE:")
print("    - Leveraged (needed to make a grid meaningful): margin-called in the drawdown -> you")
print("      NEVER reach the recovery. '100% win rate' assumes you survive to the bottom; you don't.")
print("    - Unleveraged: you CAN hold to recovery - but then it's just BUY-AND-HOLD. You'd get the")
print("      same ~7-10%/yr by simply owning the index, with none of the grid's tail risk or swap.")
print("    - So 'S&P martingale' is either (a) leveraged = liquidated before the win, or")
print("      (b) unleveraged = plain buy-and-hold wearing a costume. There's no free 100% in between.")
print("    - And 1929 (-86%) + Nikkei (35 yrs) show even the '80% cap / it recovers' both fail live.")
