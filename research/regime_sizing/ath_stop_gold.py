# -*- coding: utf-8 -*-
"""User rule: after gold drops >=30% from its all-time high, STOP all gold trading until
it prints a NEW all-time high (clean break), then resume. No-lookahead (state on closed
daily bar, applied next day). Compare V0 (all trades) vs ATH-stop."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

g = pd.read_csv(ROOT / "research/dukascopy/data/XAUUSD.a_Daily.csv")
g["date"] = pd.to_datetime(g["DATE"], format="%Y.%m.%d"); g = g.sort_values("date").reset_index(drop=True)
ath = -1.0; stopped = False; state = []
for cl in g["CLOSE"].values:
    ath = max(ath, cl)
    dd = cl / ath - 1
    if not stopped and dd <= -0.30:
        stopped = True
    if stopped and cl >= ath:          # new ATH -> resume
        stopped = False
    state.append(0 if stopped else 1)  # 1 = active/allowed, 0 = stopped
g["active"] = state
# report the stop windows
g["blk"] = (g["active"].diff() != 0).cumsum()
stops = g[g.active == 0].groupby("blk")["date"].agg(["min", "max"])
print("STOPPED windows (no gold trades):")
for _, r in stops.iterrows():
    print(f"  {r['min'].date()} .. {r['max'].date()}  ({(r['max']-r['min']).days/365.25:.1f} yrs)")
print(f"total stopped days: {(g.active==0).sum()} / {len(g)} ({(g.active==0).mean()*100:.0f}%)\n")

feat = g[["date", "active"]].copy()
d = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv", parse_dates=["entry_dt", "exit_dt"])
d = d[d.module.str.startswith("XAUUSD")].copy()
d["risk_pct"] = d["module"].map(MODULE_RISK_PCT).fillna(0.25)
d["r_net"] = d["r_net"] - (0.04 / d["stop_dist"])
d["edate"] = d["entry_dt"].dt.normalize()
d = pd.merge_asof(d.sort_values("edate"), feat.rename(columns={"date": "edate"}),
                  on="edate", direction="backward", allow_exact_matches=False)
d["active"] = d["active"].fillna(1)
d = d.sort_values("exit_dt").reset_index(drop=True); d["yr"] = d["exit_dt"].dt.year

def m(sub):
    if len(sub) < 5: return None
    eq = pbf.portfolio_equity(sub, 12000.0, 1.0); ev = eq["equity"].values
    peak = np.maximum.accumulate(ev); dd = float(((ev - peak) / peak).min() * 100)
    yrs = (sub.exit_dt.max() - sub.entry_dt.min()).days / 365.25
    cagr = (ev[-1] / 12000.0) ** (1 / yrs) - 1
    return dict(N=len(sub), CAGR=cagr*100, Calmar=(cagr*100)/abs(dd), maxDD=dd, endEq=ev[-1])

print(f"{'window':18}{'':>9}{'N':>6}{'CAGR':>7}{'Calmar':>8}{'maxDD':>8}{'endEq':>13}")
for wn, (lo, hi) in {"FULL 2005-2026": (2005, 2026), "2012-2018 chop": (2012, 2018),
                     "2019-2020": (2019, 2020), "2024-2025": (2024, 2025)}.items():
    for tag, sub in [("V0 all", d[(d.yr >= lo) & (d.yr <= hi)]),
                     ("ATH-stop", d[(d.yr >= lo) & (d.yr <= hi) & (d.active == 1)])]:
        r = m(sub)
        if r: print(f"{wn if tag=='V0 all' else '':18}{tag:>9}{r['N']:>6}{r['CAGR']:>6.1f}%"
                    f"{r['Calmar']:>8.2f}{r['maxDD']:>7.1f}%${r['endEq']:>11,.0f}")
