# -*- coding: utf-8 -*-
"""Decisive control for V2: is ER(20) trend-quality REAL detection, or just a constant
~0.6x dial? Compare V2 vs a constant dial at V2's own average weight, per window, incl.
the R-profit-retention (the honest 'trend profit retained', not the compounding-masked
endEq). If V2 ~= const dial -> de-risking, not chop detection."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

g = pd.read_csv(ROOT / "research/dukascopy/data/XAUUSD.a_Daily.csv")
g["date"] = pd.to_datetime(g["DATE"], format="%Y.%m.%d"); g = g.sort_values("date").reset_index(drop=True)
c = g["CLOSE"]; g["ER20"] = c.diff(20).abs() / c.diff().abs().rolling(20).sum()
feat = g[["date", "ER20"]].copy()

d = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv", parse_dates=["entry_dt", "exit_dt"])
d = d[d.module.str.startswith("XAUUSD")].copy()
d["risk_pct"] = d["module"].map(MODULE_RISK_PCT).fillna(0.25)
d["r_net"] = d["r_net"] - (0.04 / d["stop_dist"])
d["edate"] = d["entry_dt"].dt.normalize()
d = pd.merge_asof(d.sort_values("edate"), feat.rename(columns={"date": "edate"}),
                  on="edate", direction="backward", allow_exact_matches=False)
d = d.sort_values("exit_dt").reset_index(drop=True); d["yr"] = d["exit_dt"].dt.year
d["V2"] = np.clip(d["ER20"] / 0.35, 0.25, 1.0).fillna(1.0)
CONST = d["V2"].mean()   # constant dial at V2's avg exposure

def m(sub, w):
    x = sub.copy(); x["risk_pct"] = x["risk_pct"] * (x["V2"] if w == "V2" else w)
    eq = pbf.portfolio_equity(x, 12000.0, 1.0); ev = eq["equity"].values
    peak = np.maximum.accumulate(ev); dd = float(((ev - peak) / peak).min() * 100)
    yrs = (x.exit_dt.max() - x.entry_dt.min()).days / 365.25
    cagr = (ev[-1] / 12000.0) ** (1 / yrs) - 1
    Rprofit = (x["risk_pct"] * x["r_net"]).sum()   # weighted R profit (size-honest)
    return cagr * 100, (cagr * 100) / abs(dd), dd, Rprofit

print(f"V2 avg weight = {CONST:.3f}  -> control = constant {CONST:.2f}x dial\n")
print(f"{'window':22}{'':>4}{'CAGR':>7}{'Calmar':>8}{'maxDD':>8}{'Rprofit':>9}")
WIN = {"OOS 2018-2026": (2018, 2026), "2012-2018 chop": (2012, 2018),
       "2005-2011 trend": (2005, 2011), "2019-2020 trend": (2019, 2020),
       "2024-2025 trend": (2024, 2025)}
for wn, (lo, hi) in WIN.items():
    sub = d[(d.yr >= lo) & (d.yr <= hi)]
    for tag, w in [("V2", "V2"), ("const", CONST)]:
        cagr, cal, dd, rp = m(sub, w)
        print(f"{wn if tag=='V2' else '':22}{tag:>4}{cagr:>6.1f}%{cal:>8.2f}{dd:>7.1f}%{rp:>9.1f}")

# honest trend-profit retention (R-profit) vs V0, per trend window
print("\nHONEST trend-profit retention (weighted R vs V0=full size):")
for wn, (lo, hi) in [("2005-2011", (2005, 2011)), ("2019-2020", (2019, 2020)), ("2024-2025", (2024, 2025))]:
    sub = d[(d.yr >= lo) & (d.yr <= hi)]
    v0 = (sub["risk_pct"] * sub["r_net"]).sum()
    v2 = (sub["risk_pct"] * sub["V2"] * sub["r_net"]).sum()
    print(f"  {wn}: V2 retains {v2/v0*100:.0f}% of V0 trend profit")
