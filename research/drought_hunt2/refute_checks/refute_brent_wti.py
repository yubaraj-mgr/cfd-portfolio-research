"""Adversarial refute checks for BRENT_WTI_RV_MR (lens: lookahead + data integrity).
ASCII only. Does NOT modify hunter files.

Checks:
A. Recompute survivor stats independently from trades_BRENT_WTI_RV_MR.csv.
B. Data integrity: weekend bars, duplicate dates, gaps, SPREAD col median 2024+.
C. Reproduce the hunter sim exactly; confirm claimed numbers.
D. THE BIG ONE: the hunter's P&L uses the time-varying-beta spread series
   (move = sp_t_exit - sp_t_entry with sp_t = a_t - beta_t*b_t). A real position
   holds FIXED legs (1 unit A, b0 units B set at entry). Recompute P&L fixed-leg
   and compare. Difference = untradable rebalancing-ghost P&L.
E. Same-bar (MOC) convention sensitivity: execute at NEXT day's close instead
   (signal on close t, trade close t+1) and see if the edge survives.
"""
import pathlib
import importlib.util
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[3]
HUNT = ROOT / "research/drought_hunt2"
spec = importlib.util.spec_from_file_location("crv", HUNT / "commodity_rv_hunt.py")
crv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(crv)

D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
M0 = pd.Timestamp("2018-01-01")

print("=" * 100)
print("A. INDEPENDENT RECOMPUTE FROM trades CSV")
print("=" * 100)
t = pd.read_csv(HUNT / "trades_BRENT_WTI_RV_MR.csv", parse_dates=["dt_entry", "dt_exit"])
r = t["r_net"]
dr = r[(t.dt_exit >= D0) & (t.dt_exit < D1)]
mo = r[t.dt_exit >= M0]
print(f"n={len(t)}  full={r.sum():+.1f}R  drought={dr.sum():+.1f}R (claim +19.6)  modern={mo.sum():+.1f}R (claim +38.1)")
lo, hi = t.dt_exit.min(), t.dt_exit.max()
edges = pd.date_range(lo, hi, periods=4)
for j in range(3):
    m = (t.dt_exit >= edges[j]) & (t.dt_exit <= edges[j + 1])
    print(f"  B{j+1} {edges[j].date()}..{edges[j+1].date()}: {r[m].sum():+.1f}R (n={int(m.sum())})")
print("weekday of entries (0=Mon..6=Sun):")
print(t.dt_entry.dt.dayofweek.value_counts().sort_index().to_string())

print()
print("=" * 100)
print("B. DATA INTEGRITY: BRENT/WTI daily files")
print("=" * 100)
for sym in ("BRENT", "WTI"):
    df = pd.read_csv(ROOT / f"research/diversifier/commodity_deep_data/{sym}_Daily.csv")
    df["dt"] = pd.to_datetime(df["DATE"] + " " + df["TIME"], format="%Y.%m.%d %H:%M:%S")
    df = df.sort_values("dt")
    dow = df.dt.dt.dayofweek.value_counts().sort_index()
    dups = df.dt.duplicated().sum()
    gaps = df.dt.diff().dt.days
    big = gaps[gaps > 7]
    sp24 = df[df.dt >= "2024-01-01"]["SPREAD"]
    # point size: prices ~2-3 decimals; SPREAD col is in points
    print(f"{sym}: {df.dt.min().date()}..{df.dt.max().date()} n={len(df)} dups={dups}")
    print(f"  day-of-week counts: {dow.to_dict()}")
    print(f"  gaps >7d: {len(big)}  worst: {gaps.max():.0f}d at {df.dt[gaps.idxmax()].date() if len(gaps.dropna()) else 'na'}")
    print(f"  gaps 3-7d (ex-weekend anomalies): {int(((gaps>3)&(gaps<=7)).sum())}")
    print(f"  SPREAD col 2024+: median={sp24.median()} n_nonzero={(sp24>0).sum()}/{len(sp24)}  zero-before-2024={(df[df.dt<'2024-01-01']['SPREAD']==0).mean()*100:.0f}%")

print()
print("=" * 100)
print("C. REPRODUCE HUNTER SIM (win=20, entry=2.0)")
print("=" * 100)
a, b = crv.cdaily("BRENT"), crv.cdaily("WTI")
th = crv.run_pair("BRENT", "WTI", a, b, 20, 2.0)
rh = crv.netR(th, 1)
drh = rh[(th.dt_exit >= D0) & (th.dt_exit < D1)]
print(f"reproduced: n={len(th)} full={rh.sum():+.1f}R drought={drh.sum():+.1f}R modern={rh[th.dt_exit>=M0].sum():+.1f}R")
print(f"CSV matches rerun: {np.allclose(sorted(rh.round(4)), sorted(t.r_net)) if len(th)==len(t) else 'LEN MISMATCH'}")

print()
print("=" * 100)
print("D. FIXED-LEG P&L (tradable) vs HUNTER'S TIME-VARYING-BETA SPREAD P&L")
print("=" * 100)
df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
beta = (df["a"].rolling(20).cov(df["b"]) / df["b"].rolling(20).var()).shift(1)
sp = df["a"] - beta * df["b"]
mu = sp.rolling(20).mean().shift(1)
sd = sp.rolling(20).std().shift(1)
z = (sp - mu) / sd
idx = df.index
av, bv = df["a"].values, df["b"].values


def sim(exec_lag=0):
    """Replicates hunter loop but books BOTH the hunter move and the fixed-leg move.
    exec_lag=0 -> hunter MOC convention; exec_lag=1 -> trade at next bar close."""
    trades = []
    pos = None
    i = 22
    n = len(df)
    while i < n:
        zi = z.iloc[i]
        if not np.isfinite(zi):
            i += 1
            continue
        if pos is None:
            if abs(zi) >= 2.0:
                side = -1 if zi >= 2.0 else +1
                j = min(i + exec_lag, n - 1)
                pos = (side, j, sp.iloc[i], sd.iloc[i], beta.iloc[i], av[j], bv[j])
        else:
            side, ei, sp0, sd0, b0, a0, bb0 = pos
            held = i - ei
            if (side == 1 and zi >= 0) or (side == -1 and zi <= 0) or abs(zi) >= 3.5 or held >= 40:
                j = min(i + exec_lag, n - 1)
                move_h = (sp.iloc[j] - sp0) * side          # hunter-style (varying beta)
                move_f = ((av[j] - a0) - b0 * (bv[j] - bb0)) * side  # fixed legs
                nights = max((idx[j].normalize() - idx[ei].normalize()).days, 0)
                spr = crv.META["BRENT"]["spread"] + abs(b0) * crv.META["WTI"]["spread"]
                swp = crv.night_cost("BRENT", "WTI", side, abs(b0)) * nights
                risk = max(sd0, 1e-9)
                trades.append(dict(dt_exit=idx[j], rh=(move_h - spr - swp) / risk,
                                   rf=(move_f - spr - swp) / risk))
                pos = None
        i += 1
    return pd.DataFrame(trades)


for lag, lab in ((0, "MOC same-close (hunter conv)"), (1, "next-day close exec")):
    s = sim(lag)
    for col, name in (("rh", "varying-beta P&L"), ("rf", "FIXED-LEG P&L")):
        rr = s[col]
        d = rr[(s.dt_exit >= D0) & (s.dt_exit < D1)].sum()
        m = rr[s.dt_exit >= M0].sum()
        print(f"{lab:28s} {name:20s}: n={len(s)} full={rr.sum():+7.1f}R drought={d:+6.1f}R modern={m:+6.1f}R")
    print()
