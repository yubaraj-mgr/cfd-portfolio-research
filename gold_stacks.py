"""Find the gold position-stacking incidents: peak concurrent open positions, and the
big WINNING stacks (when gold trended up and many stacked longs hit target together)."""
import pandas as pd
from pathlib import Path

csv = Path(r"C:\Users\yubar\AppData\Local\Temp\claude"
           r"\C--Users-yubar-Documents-Codex-2026-06-20-files-mentioned-by-the-user-new"
           r"\b5deec8a-cf6a-4829-90dd-2e8cd65a1eff\scratchpad\parity_tester_costs.csv")
m = pd.read_csv(csv, sep="\t")
m.columns = [c.strip() for c in m.columns]
m = m[m["ea_name"].str.contains("XAUUSD", na=False)].copy()
m["dt"] = pd.to_datetime(m["server_time"], errors="coerce")
for c in ["entry", "position_id", "profit", "commission", "fee", "swap"]:
    m[c] = pd.to_numeric(m[c], errors="coerce")
m["net"] = m[["profit", "commission", "fee", "swap"]].fillna(0).sum(axis=1)

ins = m[m["entry"] == 0][["position_id", "dt"]].rename(columns={"dt": "entry_t"})
outs = m[m["entry"] == 1].groupby("position_id").agg(exit_t=("dt", "last"), net=("net", "sum")).reset_index()
pos = ins.merge(outs, on="position_id", how="inner").dropna()
pos["win"] = pos["net"] > 0

# ── max concurrency via event sweep ──
ev = [(t, 1) for t in pos["entry_t"]] + [(t, -1) for t in pos["exit_t"]]
ev.sort()
cur = peak = 0; peak_t = None
for t, d in ev:
    cur += d
    if cur > peak:
        peak, peak_t = cur, t
print("=" * 78)
print("  GOLD POSITION STACKING")
print("=" * 78)
print(f"  Peak concurrent open positions: {peak}  (around {peak_t})")

# positions open at the peak moment + their outcome
openatpeak = pos[(pos["entry_t"] <= peak_t) & (pos["exit_t"] >= peak_t)]
print(f"  Of those {len(openatpeak)} open at the peak: {openatpeak['win'].sum()} won, "
      f"{(~openatpeak['win']).sum()} lost, net ${openatpeak['net'].sum():,.0f}")

# ── best WINNING stacks: group exits by week, find biggest all-win clusters ──
pos["exit_wk"] = pos["exit_t"].dt.to_period("W")
wk = pos.groupby("exit_wk").agg(n=("net", "size"), wins=("win", "sum"),
                                winrate=("win", "mean"), net=("net", "sum")).reset_index()
print("\n  TOP 8 winning weeks (most $ from stacked gold longs closing together):")
print(f"  {'Week ending':<14}{'closed':>8}{'won':>6}{'win%':>7}{'net $':>12}")
for _, r in wk.sort_values("net", ascending=False).head(8).iterrows():
    print(f"  {str(r['exit_wk'].end_time.date()):<14}{int(r['n']):>8}{int(r['wins']):>6}"
          f"{r['winrate']*100:>6.0f}%{r['net']:>12,.0f}")

# biggest single batch of simultaneous wins (same exit day, high win rate)
pos["exit_day"] = pos["exit_t"].dt.date
day = pos.groupby("exit_day").agg(n=("net", "size"), wins=("win", "sum"),
                                  winrate=("win", "mean"), net=("net", "sum"))
day = day[(day["n"] >= 8) & (day["winrate"] >= 0.8)].sort_values("net", ascending=False)
print(f"\n  Days where 8+ stacked positions closed and 80%+ won (pure windfall days):")
print(f"  {'Day':<14}{'closed':>8}{'won':>6}{'win%':>7}{'net $':>12}")
for d, r in day.head(8).iterrows():
    print(f"  {str(d):<14}{int(r['n']):>8}{int(r['wins']):>6}{r['winrate']*100:>6.0f}%{r['net']:>12,.0f}")
