# -*- coding: utf-8 -*-
"""KILL SCRIPT (2026-07-06): PRO-vol sizing (the FLIP: size UP in high vol, DOWN in low
vol) on gold = ties/loses to flat. Tests the user's 'if inverse-vol is backwards, flip
it' idea. No-lookahead causal vol; path-dependent; control = constant dial at the SAME
average exposure. RESULT: PRO-vol MAR 0.24 (20d) / 0.25 (60d) vs fair control 0.25 - no
edge. WHY: vol is a NOISY proxy - it sizes up 2020/2024/2025 (good) but ALSO the losing
2015/2016 whipsaws, and sizes down the great 2007. High vol occurs in BOTH winning
breakouts and losing whipsaws, so timing washes out (reverse-signal-fallacy: flipping a
low-info signal gives a low-info signal, not the inverse edge). META (3rd confirmation
w/ ER + inverse-vol): every conditional sizing scheme lands on MAR ~ 0.25 = flat sizing
is the efficient frontier; the fair control at 1.10x made MORE money at the SAME MAR =
'just run bigger flat size' (static dial / capital) is the only lever. See FINDINGS.md."""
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
    tgt = rv.rolling(252).median()
    g[f"pv{w}"] = (rv / tgt).clip(0.25, 2.0)          # PRO-vol: high vol -> size UP
av = g[["date", "pv20", "pv60"]].copy()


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
    return ev[-1], dd_, cagr * 100, (cagr * 100) / abs(dd_), ev.min()


d20 = attach("pv20"); d60 = attach("pv60")
print(f"{'variant':26} {'avgW':>5} {'endEq':>13} {'maxDD':>8} {'CAGR':>7} {'MAR':>6} {'minEq':>9}")
for name, dd, w in [("baseline (1.0x)", d20, 1.0),
                    (f"fair control(={d20['pv20'].mean():.2f})", d20, d20["pv20"].mean()),
                    ("PRO-vol 20d (flip)", d20, d20["pv20"].values),
                    ("PRO-vol 60d (flip)", d60, d60["pv60"].values)]:
    e, x, c, m, mn = stats(dd, w); aw = np.mean(w) if np.ndim(w) else w
    print(f"{name:26} {aw:>5.2f} ${e:>11,.0f} {x:>7.1f}% {c:>6.1f}% {m:>6.2f} ${mn:>8,.0f}")

d20["yr"] = d20["exit_dt"].dt.year
by = d20.groupby("yr").agg(base=("r_net", lambda s: (d20.loc[s.index, "risk_pct"] * s).sum()),
                          pv20=("pv20", "mean")).round(2)
print("\nper-year PRO-vol weight (pv20>1 = size UP, <1 = size DOWN):")
print(by.to_string())
