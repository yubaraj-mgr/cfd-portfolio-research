"""
ROBUSTNESS SCORECARD — grade every module on 4 independent tests.

  1. Works in the OLD regime   (avgR > 0 in 2018-2021)
  2. Works in the RECENT regime (avgR > 0 in 2022-2025)
  3. CONSISTENT                 (>=62% of full years 2018-2025 green)
  4. Still ALIVE               (avgR > 0 in 2024-2025, not currently rolling over)

Grade: A=4/4 robust, B=3/4 solid, C=2/4 conditional (often a regime hedge), D<=1 weak.
Size-neutral (R-multiples). 2026 partial -> excluded from the year-green count.
"""
import pandas as pd

df = pd.read_csv("portfolio_trades.csv", parse_dates=["entry_dt"])
df["year"] = df["entry_dt"].dt.year
FULL_YEARS = list(range(2018, 2026))

rows = []
for mod, g in df.groupby("module"):
    e = g[g.year <= 2021]["r_net"].mean()
    l = g[(g.year >= 2022) & (g.year <= 2025)]["r_net"].mean()
    r = g[(g.year >= 2024) & (g.year <= 2025)]["r_net"].mean()
    ysum = g[g.year.isin(FULL_YEARS)].groupby("year")["r_net"].sum()
    pg = (ysum > 0).mean() * 100 if len(ysum) else 0
    c1, c2, c3, c4 = (e > 0.02), (l > 0.02), (pg >= 62), (r > 0)
    score = int(c1) + int(c2) + int(c3) + int(c4)
    grade = "A robust" if score == 4 else "B solid" if score == 3 else "C conditional" if score == 2 else "D weak"
    rows.append((score, mod, g["r_net"].mean(), e, l, r, pg, c1, c2, c3, c4, grade))

rows.sort(key=lambda x: (-x[0], -x[2]))
print("=" * 104)
print("  ROBUSTNESS SCORECARD  (check = pass)   1:old-regime  2:recent-regime  3:consistent  4:still-alive")
print("=" * 104)
print(f"{'Module':<28}{'lifeAvgR':>9}{'old':>4}{'rec':>4}{'cons':>5}{'live':>5}{'%grn':>6}  Grade")
print("-" * 104)
for score, mod, life, e, l, r, pg, c1, c2, c3, c4, grade in rows:
    ck = lambda b: " Y" if b else " ."
    print(f"{mod:<28}{life:>9.3f}{ck(c1):>4}{ck(c2):>4}{ck(c3):>5}{ck(c4):>5}{pg:>5.0f}%  {grade}")

from collections import Counter
c = Counter(r[-1].split()[0] for r in rows)
print("-" * 104)
print(f"  TALLY:  A(robust)={c.get('A',0)}   B(solid)={c.get('B',0)}   "
      f"C(conditional/hedge)={c.get('C',0)}   D(weak)={c.get('D',0)}   of {len(rows)} modules")
