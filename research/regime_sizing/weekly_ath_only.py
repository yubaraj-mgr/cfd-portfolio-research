# -*- coding: utf-8 -*-
"""User rule (weekly, 0% threshold): STOP as soon as a WEEKLY candle closes below the
all-time high; RESUME only when a weekly candle closes at a NEW all-time high. Trade only
in the week after an 'active' weekly bar. No-lookahead (uses last completed weekly bar)."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

g = pd.read_csv(ROOT / "research/dukascopy/data/XAUUSD.a_Daily.csv")
g["date"] = pd.to_datetime(g["DATE"], format="%Y.%m.%d")
wk = g.set_index("date")["CLOSE"].resample("W-FRI").last().dropna()
ath = -1.0; active = True; st = []
for cl in wk.values:
    is_new = cl > ath
    ath = max(ath, cl)
    if is_new: active = True
    elif cl < ath: active = False
    st.append(1 if active else 0)
wf = pd.DataFrame({"wdate": wk.index, "active": st})
print(f"weekly bars active (new-high regime): {np.mean(st)*100:.0f}% of weeks")

d = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv", parse_dates=["entry_dt", "exit_dt"])
d = d[d.module.str.startswith("XAUUSD")].copy()
d["risk_pct"] = d["module"].map(MODULE_RISK_PCT).fillna(0.25)
d["r_net"] = d["r_net"] - (0.04 / d["stop_dist"])
d["edate"] = d["entry_dt"].dt.normalize()
d = pd.merge_asof(d.sort_values("edate"), wf.rename(columns={"wdate": "edate"}),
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

for wn, (lo, hi) in {"FULL 2005-2026": (2005, 2026), "2012-2018 chop": (2012, 2018),
                     "2019-2020 trend": (2019, 2020), "2024-2025 trend": (2024, 2025)}.items():
    s = d[(d.yr >= lo) & (d.yr <= hi)]
    print(f"\n--- {wn} ---  {'N':>6}{'CAGR':>8}{'Calmar':>8}{'maxDD':>8}{'endEq':>12}")
    for tag, sub in [("V0 all", s), ("weekly-ATH-only", s[s.active == 1])]:
        r = m(sub)
        if r: print(f"  {tag:16}{r['N']:>6}{r['CAGR']:>7.1f}%{r['Calmar']:>8.2f}{r['maxDD']:>7.1f}%${r['endEq']:>10,.0f}")
