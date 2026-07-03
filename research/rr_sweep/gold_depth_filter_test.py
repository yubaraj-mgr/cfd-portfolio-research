"""USER PROPOSAL TEST (2026-07-03): trade ONLY gold reclaim at stack depth >=10 and
InsideBreakout at depth 4-9; skip everything else. Buckets chosen from the in-sample
depth table (post-hoc). Honest checks: total R kept vs discarded, DD, year
concentration, EPISODE count (deep-stack trades share one trend = correlated, the
effective N is episodes not trades), forward halves, and the deep-data drought view
(does the filter's 'auto-off in droughts' property pay?). Read-only."""
import heapq
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")

def add_depth(t):
    depths = pd.Series(0, index=t.index)
    for mod, g in t.groupby("module"):
        g = g.sort_values(["entry_dt", "exit_dt"])
        heap = []
        for idx, row in g.iterrows():
            while heap and heap[0] <= row["entry_dt"]:
                heapq.heappop(heap)
            depths[idx] = len(heap) + 1
            heapq.heappush(heap, row["exit_dt"])
    t["depth"] = depths
    return t

def pick(t):
    a = (t.module == "XAUUSD_EMA20_Reclaim") & (t.depth >= 10)
    b = (t.module == "XAUUSD_InsideBreakout") & (t.depth.between(4, 9))
    return t[a | b]

def max_dd_r(r):
    c = np.cumsum(np.asarray(r, dtype=float))
    peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
    return float((c - peak[1:]).min()) if len(c) else 0.0

def episodes(sel):
    sel = sel.sort_values("entry_dt")
    n, cur_end, sums, cur_sum = 0, None, [], 0.0
    for _, r in sel.iterrows():
        if cur_end is None or r["entry_dt"] > cur_end:
            if cur_end is not None:
                sums.append(cur_sum)
            n += 1
            cur_sum = 0.0
            cur_end = r["exit_dt"]
        else:
            cur_end = max(cur_end, r["exit_dt"])
        cur_sum += r["r_net"]
    if cur_end is not None:
        sums.append(cur_sum)
    return n, sorted(sums, reverse=True)

for label, path in [("ROOT 2018-2026", ROOT / "portfolio_trades.csv"),
                    ("DEEP 2000-2026", ROOT / "research/dukascopy/output/portfolio_trades.csv")]:
    t = pd.read_csv(path)
    t = t[t.symbol == "XAUUSD.a"].copy()
    t["entry_dt"] = pd.to_datetime(t["entry_dt"])
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    t = add_depth(t)
    t = t[t.module.isin(["XAUUSD_EMA20_Reclaim", "XAUUSD_InsideBreakout"])]
    full, sel = t, pick(t)
    print("=" * 92)
    print(f"{label}: FULL gold (2 modules) vs FILTERED (reclaim>=10 + IB 4-9)")
    print("=" * 92)
    for name, d in [("FULL    ", full), ("FILTERED", sel)]:
        d = d.sort_values("exit_dt")
        r = d["r_net"]
        print(f"  {name} N={len(d):5d}  win={float((r>0).mean()*100):5.1f}%  "
              f"sumR={r.sum():+9.1f}  maxDD_R={max_dd_r(r.values):8.1f}  "
              f"ret/DD={r.sum()/abs(max_dd_r(r.values)):5.2f}")
    kept = sel["r_net"].sum(); tot = full["r_net"].sum()
    print(f"  -> filter KEEPS {kept:+,.1f}R and THROWS AWAY {tot - kept:+,.1f}R "
          f"({(tot - kept) / tot * 100:.0f}% of gold profit)")
    sel_y = sel.copy(); sel_y["y"] = sel_y["exit_dt"].dt.year
    yr = sel_y.groupby("y")["r_net"].sum().round(1)
    print(f"  filtered per-year: {dict(yr)}")
    top_y = yr.idxmax()
    print(f"  concentration: best year {top_y} = {yr.max():+,.1f}R "
          f"({yr.max() / kept * 100:.0f}% of the filtered total)")
    n_ep, ep_sums = episodes(sel)
    top3 = sum(ep_sums[:3])
    print(f"  EPISODES (independent stacks): {n_ep} — top-3 episodes = {top3:+,.1f}R "
          f"({top3 / kept * 100:.0f}% of filtered total); trades per episode ~{len(sel) / max(n_ep,1):.1f}")
    if "DEEP" in label:
        D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
        for name, d in [("FULL    ", full), ("FILTERED", sel)]:
            dr = d[(d.exit_dt >= D0) & (d.exit_dt < D1)]["r_net"]
            pre = d[d.exit_dt < D0]["r_net"]
            print(f"  {name} drought 2013-17: {dr.sum():+8.1f}R (N={len(dr)})   "
                  f"pre-2013: {pre.sum():+8.1f}R (N={len(pre)})")
    print()
