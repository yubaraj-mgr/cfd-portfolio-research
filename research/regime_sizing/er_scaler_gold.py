# -*- coding: utf-8 -*-
"""KILL SCRIPT (2026-07-06): Kaufman ER(50) as a gold chop size-scaler = NULL.
ER on gold DAILY close, no-lookahead (strict prior daily bar). Path-dependent compounding
via the book's own portfolio_equity. Decisive control = a CONSTANT dial at the SAME
average exposure as the ER scaler (this control catches 'pure de-risking' pretending to
be timing skill). RESULT: ER-scaled MAR 0.21 vs fair control 0.19 (noise); gold ER is
~0.15 in every year, cannot separate the +160R year (ER 0.20) from the -29R year (0.13).
See FINDINGS.md."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

d = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv",
                parse_dates=["entry_dt", "exit_dt"])
d = d[d["module"].str.startswith("XAUUSD")].copy()
d["risk_pct"] = d["module"].map(MODULE_RISK_PCT).fillna(0.25)
d = d.sort_values("entry_dt").reset_index(drop=True)

g = pd.read_csv(ROOT / "research/dukascopy/data/XAUUSD.a_Daily.csv")
g["date"] = pd.to_datetime(g["DATE"], format="%Y.%m.%d")
g = g.sort_values("date").reset_index(drop=True)
n = 50
chg = g["CLOSE"].diff(n).abs()
vol = g["CLOSE"].diff().abs().rolling(n).sum()
g["ER"] = (chg / vol).clip(0, 1)
er = g[["date", "ER"]].dropna()

d["edate"] = d["entry_dt"].dt.normalize()
d = pd.merge_asof(d.sort_values("edate"), er.rename(columns={"date": "edate"}),
                  on="edate", direction="backward", allow_exact_matches=False)
d["ER"] = d["ER"].fillna(d["ER"].mean())
d = d.sort_values("exit_dt").reset_index(drop=True)
Wbar = d["ER"].mean()


def run(weight):
    dd = d.copy()
    dd["risk_pct"] = dd["risk_pct"] * weight
    eq = pbf.portfolio_equity(dd, 12000.0, 1.0)
    ev = eq["equity"].values
    peak = np.maximum.accumulate(ev)
    maxdd = float(((ev - peak) / peak).min() * 100)
    yrs = (dd["exit_dt"].max() - dd["entry_dt"].min()).days / 365.25
    cagr = (ev[-1] / 12000.0) ** (1 / yrs) - 1
    return ev[-1], maxdd, cagr * 100, (cagr * 100) / abs(maxdd), ev.min()


print(f"avg ER weight = {Wbar:.3f}\n")
print(f"{'variant':22} {'endEq':>14} {'maxDD':>8} {'CAGR':>7} {'MAR':>6} {'minEq':>10}")
for name, w in {"baseline (1.0x)": 1.0, "const 0.5x": 0.5,
                f"fair control ({Wbar:.2f}x)": Wbar, "ER(50)-scaled": d["ER"].values}.items():
    endEq, dd_, cagr, mar, mineq = run(w)
    print(f"{name:22} ${endEq:>12,.0f} {dd_:>7.1f}% {cagr:>6.1f}% {mar:>6.2f} ${mineq:>9,.0f}")

d["yr"] = d["exit_dt"].dt.year
d["wR_base"] = d["risk_pct"] * d["r_net"]
d["wR_er"] = d["risk_pct"] * d["ER"] * d["r_net"]
by = d.groupby("yr").agg(base=("wR_base", "sum"), er=("wR_er", "sum"),
                         avgER=("ER", "mean")).round(2)
print("\nper-year gold weighted netR (base vs ER) + avg ER that year:")
print(by.to_string())
