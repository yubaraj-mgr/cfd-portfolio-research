# -*- coding: utf-8 -*-
"""KILL SCRIPT (2026-07-06): inverse-vol sizing (volatility targeting) on gold = WORSE
than flat. Tests the memo's #1 (Moreira-Muir 2017 / Barroso-Santa-Clara 2015) against
OUR finding 'high vol is better for gold' (wide-ATR-filter-rejected). No-lookahead causal
vol; path-dependent; decisive control = constant dial at the SAME average exposure.
RESULT: inverse-vol MAR 0.23 vs fair control 0.25 (worse return AND worse DD). It sizes UP
the low-vol drought (2012 +35%, 2014 +34%) and DOWN the high-vol breakouts (2020 -17%,
2024 -8%) - exactly backwards. WHY: vol-targeting fixes NEGATIVE-skew (equity momentum
crashes in high vol); gold trend is POSITIVE-skew (wins ARE the high-vol tail), so it
trims the winner tail. See FINDINGS.md."""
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

g = pd.read_csv(ROOT / "research/dukascopy/data/XAUUSD.a_Daily.csv")
g["date"] = pd.to_datetime(g["DATE"], format="%Y.%m.%d")
g = g.sort_values("date").reset_index(drop=True)
g["ret"] = np.log(g["CLOSE"]).diff()
for w in (20, 60):
    rv = g["ret"].rolling(w).std()
    tgt = rv.rolling(252).median()                    # causal vol target
    g[f"w{w}"] = (tgt / rv).clip(0.25, 2.0)           # inverse-vol weight, capped
av = g[["date", "w20", "w60"]].copy()


def attach(col):
    m = av[["date", col]].dropna().rename(columns={"date": "edate"})
    dd = d.copy(); dd["edate"] = dd["entry_dt"].dt.normalize()
    dd = pd.merge_asof(dd.sort_values("edate"), m, on="edate",
                       direction="backward", allow_exact_matches=False)
    dd[col] = dd[col].fillna(dd[col].mean())
    return dd.sort_values("exit_dt").reset_index(drop=True)


def stats(dd, weight):
    x = dd.copy(); x["risk_pct"] = x["risk_pct"] * weight
    eq = pbf.portfolio_equity(x, 12000.0, 1.0); ev = eq["equity"].values
    peak = np.maximum.accumulate(ev); dd_ = float(((ev - peak) / peak).min() * 100)
    yrs = (x["exit_dt"].max() - x["entry_dt"].min()).days / 365.25
    cagr = (ev[-1] / 12000.0) ** (1 / yrs) - 1
    return ev[-1], dd_, cagr * 100, (cagr * 100) / abs(dd_)


d20 = attach("w20"); d60 = attach("w60")
print(f"{'variant':26} {'avgW':>5} {'endEq':>13} {'maxDD':>8} {'CAGR':>7} {'MAR':>6}")
for name, dd, w in [("baseline (1.0x)", d20, 1.0), ("const 0.5x", d20, 0.5),
                    (f"fair control(={d20['w20'].mean():.2f})", d20, d20["w20"].mean()),
                    ("inverse-vol 20d", d20, d20["w20"].values),
                    ("inverse-vol 60d", d60, d60["w60"].values)]:
    e, x, c, m = stats(dd, w); aw = np.mean(w) if np.ndim(w) else w
    print(f"{name:26} {aw:>5.2f} ${e:>11,.0f} {x:>7.1f}% {c:>6.1f}% {m:>6.2f}")

d20["yr"] = d20["exit_dt"].dt.year
by = d20.groupby("yr").agg(base=("r_net", lambda s: (d20.loc[s.index, "risk_pct"] * s).sum()),
                          w20=("w20", "mean")).round(2)
print("\nper-year inverse-vol weight (w20>1 = calm=size UP, <1 = volatile=size DOWN):")
print(by.to_string())
