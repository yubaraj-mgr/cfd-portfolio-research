"""
Shared harness for the drought-filler experiments (research only).
Replays a risk map through both feeds and scores it on the drought scorecard:
  - DEEP full MaxDD%        (26-yr worst case)
  - DEEP drought MaxDD%     (2013-2017 slice)
  - IC MaxDD% + return      (the era we actually trade — must not be wrecked)
  - crash-year SumR         (2008/2020/2022 — must keep crash protection)
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.strategy.module_meta import MODULE_RISK_PCT

INITIAL = 3000.0
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
CRASH_YEARS = [2008, 2020, 2022]

def load(feed):
    p = (ROOT/"research"/"dukascopy"/"output"/"portfolio_trades.csv") if feed == "DEEP" \
        else (ROOT/"portfolio_trades.csv")
    t = pd.read_csv(p)
    t["entry_dt"] = pd.to_datetime(t["entry_dt"]); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    t["base_risk"] = t["module"].map(MODULE_RISK_PCT).fillna(1.0)
    return t.sort_values("entry_dt").reset_index(drop=True)

def _dd_pct(equity, initial):
    e = np.asarray(equity, float)
    if len(e) == 0: return 0.0
    pk = np.maximum.accumulate(np.concatenate([[initial], e]))[1:]
    return float(((e - pk) / pk * 100).min())

def simulate(trades, scale=1.0, risk_override=None):
    """Concurrent compound sim (mirrors pbf.portfolio_equity). risk_override = {module: risk_pct}
    replaces base_risk for those modules; everything else uses base_risk*scale.
    Returns (curve_df[exit_dt,equity], rp_series)."""
    t = trades.reset_index(drop=True)
    rp = (t["base_risk"].values * scale).copy()
    if risk_override:
        for i, m in enumerate(t["module"].values):
            if m in risk_override:
                rp[i] = risk_override[m]
    events = []
    for i in range(len(t)):
        events.append((t.at[i, "entry_dt"], 1, i)); events.append((t.at[i, "exit_dt"], 0, i))
    events.sort(key=lambda x: (x[0], x[1]))
    equity = float(INITIAL); entry_eq = {}; rows = []
    for dt, et, i in events:
        if et == 1:
            entry_eq[i] = equity
        else:
            eq0 = entry_eq.pop(i, equity)
            rn = float(t.at[i, "r_net"]) if pd.notna(t.at[i, "r_net"]) else 0.0
            equity += eq0 * rp[i] / 100.0 * rn
            rows.append((dt, equity))
    return pd.DataFrame(rows, columns=["exit_dt", "equity"]), rp

def scorecard(label, deep, ic, scale=1.0, risk_override=None):
    cd, rp_d = simulate(deep, scale, risk_override)
    ci, _    = simulate(ic,   scale, risk_override)
    full_dd  = _dd_pct(cd["equity"].values, INITIAL)
    w = cd[(cd.exit_dt >= D0) & (cd.exit_dt < D1)]
    if len(w):
        e = w["equity"].values; pk = np.maximum.accumulate(e); dr_dd = float(((e - pk) / pk * 100).min())
    else:
        dr_dd = 0.0
    ic_dd = _dd_pct(ci["equity"].values, INITIAL); ic_ret = ci["equity"].iloc[-1] / INITIAL
    # crash-year risk-weighted SumR (compounding-free, robust across maps)
    dy = deep.copy(); dy["y"] = dy.exit_dt.dt.year; dy["rw"] = dy["r_net"] * rp_d
    crash = dy[dy.y.isin(CRASH_YEARS)].groupby("y")["rw"].sum()
    crash_str = " ".join(f"{y}:{crash.get(y,0):+.1f}" for y in CRASH_YEARS)
    print(f"  {label:26} DEEP_DD={full_dd:6.1f}%  DROUGHT_DD={dr_dd:6.1f}%  "
          f"IC_DD={ic_dd:5.1f}%  IC_ret=x{ic_ret:7.1f}  crash[{crash_str}]")
    return dict(label=label, full_dd=full_dd, drought_dd=dr_dd, ic_dd=ic_dd, ic_ret=ic_ret)
