# -*- coding: utf-8 -*-
"""Weekly trend gate on gold: trade only when WEEKLY close > rising weekly EMA(n).
Tests whether a slower (weekly) regime filter dodges the daily-EMA200 whipsaw in the
2016-17 base. No-lookahead: weekly bar must have CLOSED strictly before entry (allow_exact
=False on the Friday date). Compare V0 vs +weekly-gate vs a static 0.5x dial reference."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

g = pd.read_csv(ROOT / "research/dukascopy/data/XAUUSD.a_Daily.csv")
g["date"] = pd.to_datetime(g["DATE"], format="%Y.%m.%d")
wk = g.set_index("date")["CLOSE"].resample("W-FRI").last().dropna()
def wkbull(span):
    ema = wk.ewm(span=span, adjust=False).mean()
    return ((wk > ema) & (ema.diff(8) > 0)).astype(int)
wf = pd.DataFrame({"wdate": wk.index, "b30": wkbull(30).values, "b50": wkbull(50).values})

d = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv", parse_dates=["entry_dt", "exit_dt"])
d = d[d.module.str.startswith("XAUUSD")].copy()
d["risk_pct"] = d["module"].map(MODULE_RISK_PCT).fillna(0.25)
d["r_net"] = d["r_net"] - (0.04 / d["stop_dist"])
d["edate"] = d["entry_dt"].dt.normalize()
d = pd.merge_asof(d.sort_values("edate"), wf.rename(columns={"wdate": "edate"}),
                  on="edate", direction="backward", allow_exact_matches=False)
d[["b30", "b50"]] = d[["b30", "b50"]].fillna(1)
d = d.sort_values("exit_dt").reset_index(drop=True); d["yr"] = d["exit_dt"].dt.year

def m(sub, w=1.0):
    x = sub.copy(); x["risk_pct"] = x["risk_pct"] * w
    if len(x) < 5: return None
    eq = pbf.portfolio_equity(x, 12000.0, 1.0); ev = eq["equity"].values
    peak = np.maximum.accumulate(ev); dd = float(((ev - peak) / peak).min() * 100)
    yrs = (x.exit_dt.max() - x.entry_dt.min()).days / 365.25
    cagr = (ev[-1] / 12000.0) ** (1 / yrs) - 1
    return dict(N=len(x), CAGR=cagr*100, Calmar=(cagr*100)/abs(dd), maxDD=dd, endEq=ev[-1])

print(f"weekly-gate keeps: b30 {d.b30.mean()*100:.0f}% of trades, b50 {d.b50.mean()*100:.0f}%")
for wn, (lo, hi) in {"FULL 2005-2026": (2005, 2026), "2012-2018 chop": (2012, 2018),
                     "2019-2020 trend": (2019, 2020), "2024-2025 trend": (2024, 2025)}.items():
    s = d[(d.yr >= lo) & (d.yr <= hi)]
    print(f"\n--- {wn} ---   {'N':>6}{'CAGR':>7}{'Calmar':>8}{'maxDD':>8}{'endEq':>12}")
    for tag, sub, w in [("V0 all", s, 1.0), ("+wk EMA30", s[s.b30 == 1], 1.0),
                        ("+wk EMA50", s[s.b50 == 1], 1.0), ("V0 x0.5 dial", s, 0.5)]:
        r = m(sub, w)
        if r: print(f"  {tag:14}{r['N']:>6}{r['CAGR']:>6.1f}%{r['Calmar']:>8.2f}{r['maxDD']:>7.1f}%${r['endEq']:>10,.0f}")
