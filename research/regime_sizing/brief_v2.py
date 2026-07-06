# -*- coding: utf-8 -*-
"""BACKTEST BRIEF rung V2 (ER trend-quality) tested on V0 (V1 was dropped).
m = clamp(ER(20)/0.35, 0.25, 1.0), de-risk only. Neighbors: ER(10), regression R2(90d),
floor 0.15. Same no-lookahead / IS-OOS / cost model / acceptance gates as brief_v0_v1.py."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

g = pd.read_csv(ROOT / "research/dukascopy/data/XAUUSD.a_Daily.csv")
g["date"] = pd.to_datetime(g["DATE"], format="%Y.%m.%d")
g = g.sort_values("date").reset_index(drop=True)
c = g["CLOSE"]
def ER(n): return (c.diff(n).abs() / c.diff().abs().rolling(n).sum())
g["ER20"] = ER(20); g["ER10"] = ER(10)
t = pd.Series(np.arange(len(g)), index=g.index)
g["R2_90"] = np.log(c).rolling(90).corr(t) ** 2
feat = g[["date", "ER20", "ER10", "R2_90"]].copy()

d = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv",
                parse_dates=["entry_dt", "exit_dt"])
d = d[d.module.str.startswith("XAUUSD")].copy()
d["risk_pct"] = d["module"].map(MODULE_RISK_PCT).fillna(0.25)
d["r_net"] = d["r_net"] - (0.04 / d["stop_dist"])
d["edate"] = d["entry_dt"].dt.normalize()
d = pd.merge_asof(d.sort_values("edate"), feat.rename(columns={"date": "edate"}),
                  on="edate", direction="backward", allow_exact_matches=False)
d = d.sort_values("exit_dt").reset_index(drop=True)
d["yr"] = d["exit_dt"].dt.year

def clamp(x, lo, hi=1.0): return np.clip(x, lo, hi)
d["V0"] = 1.0
d["V2"] = clamp(d["ER20"] / 0.35, 0.25).fillna(1.0)
d["V2_ER10"] = clamp(d["ER10"] / 0.35, 0.25).fillna(1.0)
d["V2_R2"] = clamp(d["R2_90"] / 0.35, 0.25).fillna(1.0)
d["V2_floor15"] = clamp(d["ER20"] / 0.35, 0.15).fillna(1.0)

def metrics(sub, wcol):
    x = sub.copy(); x["risk_pct"] = x["risk_pct"] * x[wcol]
    if len(x) < 5: return None
    eq = pbf.portfolio_equity(x, 12000.0, 1.0); ev = eq["equity"].values
    peak = np.maximum.accumulate(ev); dd = float(((ev - peak) / peak).min() * 100)
    yrs = (x.exit_dt.max() - x.entry_dt.min()).days / 365.25
    cagr = (ev[-1] / 12000.0) ** (1 / yrs) - 1
    s = pd.Series(ev, index=pd.to_datetime(eq["exit_dt"])).resample("B").last().ffill()
    dr = s.pct_change().dropna(); sh = (dr.mean()/dr.std()*np.sqrt(252)) if dr.std() > 0 else np.nan
    r = x["r_net"]; pf = r[r > 0].sum()/abs(r[r < 0].sum()) if (r < 0).any() else np.inf
    return dict(N=len(x), CAGR=cagr*100, Sharpe=sh, Calmar=(cagr*100)/abs(dd),
                PF=pf, maxDD=dd, avgR=r.mean(), endEq=ev[-1], avgW=x[wcol].mean())

WIN = {"OOS 2018-2026": (2018, 2026), "  2012-2018 (chop)": (2012, 2018),
       "  2005-2011 (trend)": (2005, 2011), "  2019-2020 (trend)": (2019, 2020),
       "  2024-2025 (trend)": (2024, 2025)}
VARS = ["V0", "V2", "V2_ER10", "V2_R2", "V2_floor15"]
print(f"avg weights: V2(ER20)={d['V2'].mean():.2f} ER10={d['V2_ER10'].mean():.2f} "
      f"R2={d['V2_R2'].mean():.2f} floor15={d['V2_floor15'].mean():.2f}")
for wn, (lo, hi) in WIN.items():
    sub = d[(d.yr >= lo) & (d.yr <= hi)]
    print(f"\n--- {wn} ---")
    print(f"{'var':11}{'N':>6}{'CAGR':>7}{'Shrp':>6}{'Calmar':>7}{'PF':>6}{'maxDD':>8}{'avgR':>7}{'avgW':>6}")
    for v in VARS:
        m = metrics(sub, v)
        if m: print(f"{v:11}{m['N']:>6}{m['CAGR']:>6.1f}%{m['Sharpe']:>6.2f}{m['Calmar']:>7.2f}"
                    f"{m['PF']:>6.2f}{m['maxDD']:>7.1f}%{m['avgR']:>7.3f}{m['avgW']:>6.2f}")

print("\n" + "=" * 70, "\nV2 ACCEPTANCE (OOS, vs V0):")
o0, o2 = metrics(d[d.yr >= 2018], "V0"), metrics(d[d.yr >= 2018], "V2")
ch0 = metrics(d[(d.yr >= 2012) & (d.yr <= 2018)], "V0")
ch2 = metrics(d[(d.yr >= 2012) & (d.yr <= 2018)], "V2")
tr0 = metrics(d[(d.yr >= 2019) & (d.yr <= 2020)], "V0")
tr2 = metrics(d[(d.yr >= 2019) & (d.yr <= 2020)], "V2")
print(f"  [1] Calmar/Sharpe OOS:  V0 {o0['Calmar']:.2f}/{o0['Sharpe']:.2f} -> V2 {o2['Calmar']:.2f}/{o2['Sharpe']:.2f}")
print(f"  [2] 2012-18 DD cut>=30%: {ch0['maxDD']:.1f}% -> {ch2['maxDD']:.1f}% ({(1-ch2['maxDD']/ch0['maxDD'])*100:+.0f}%)")
print(f"  [3] trend retain>=80%:  2019-20 endEq V0 ${tr0['endEq']:,.0f} -> V2 ${tr2['endEq']:,.0f} ({tr2['endEq']/tr0['endEq']*100:.0f}%)")
