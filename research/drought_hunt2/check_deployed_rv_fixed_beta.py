"""Does the DEPLOYED USTEC-US500 RV edge survive fixed-lot (entry-beta) accounting?
The intl hunt found the drifting-beta spread P&L (sp_i - sp_ei with time-varying beta)
contains an untradeable term -(beta_i - beta_ei)*b_i. For the unstable-beta intl pairs that
term IS the profit. Here: replicate relative_value_hunt.py's exact deployed config
(win=20, entry=2.5, stop=3.5, hold=40, cost=2.0, stats INCLUDE current bar, shift=0)
and compare drifting-beta vs fixed-beta accounting. Read-only diagnostic.
"""
import pathlib, importlib.util
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]
H = importlib.util.spec_from_file_location("dh", ROOT / "research/dukascopy/drought_hunt_helpers.py")
HH = importlib.util.module_from_spec(H); H.loader.exec_module(HH)

def bdaily(sym):
    return HH.load_h1(sym).set_index("dt")["close"].resample("1D").last().dropna()

def spread_trades(a, b, win, entry, stop, hold, cost, fixed_beta):
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1, sort=False).dropna()
    beta = (df["a"].rolling(win).cov(df["b"]) / df["b"].rolling(win).var())
    sp = df["a"] - beta * df["b"]
    z = (sp - sp.rolling(win).mean()) / sp.rolling(win).std()
    sd = sp.rolling(win).std()
    trades = []; i = win + 1; n = len(df); pos = None
    idx = df.index; av = df["a"].values; bv = df["b"].values; bev = beta.values
    while i < n:
        if pos is None:
            if z.iloc[i] >= entry: pos = (-1, i)
            elif z.iloc[i] <= -entry: pos = (+1, i)
        else:
            side, ei = pos
            zi = z.iloc[i]; held = i - ei
            if (side == 1 and zi >= 0) or (side == -1 and zi <= 0) or abs(zi) >= stop or (hold > 0 and held >= hold):
                if fixed_beta:
                    move = ((av[i] - av[ei]) - bev[ei] * (bv[i] - bv[ei])) * side
                else:
                    move = (sp.iloc[i] - sp.iloc[ei]) * side
                risk = max(sd.iloc[ei], 1e-9)
                trades.append((idx[i], move / risk - cost / risk, side))
                pos = None
        i += 1
    return pd.DataFrame(trades, columns=["exit_dt", "r", "side"])

a, b = bdaily("USTEC.a"), bdaily("US500.a")
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
for fb in [False, True]:
    t = spread_trades(a, b, 20, 2.5, 3.5, 40, 2.0, fb)
    dr = t[(t.exit_dt >= D0) & (t.exit_dt < D1)]["r"]
    lab = "FIXED-beta (real fixed lots)" if fb else "drifting-beta (research/EA-parity)"
    print(f"{lab:38s} n={len(t):3d} win={float((t.r>0).mean()*100):4.1f}% "
          f"full={t.r.sum():+7.1f}R drought={dr.sum():+6.1f}R "
          f"L/S={t[t.side==1].r.sum():+6.1f}/{t[t.side==-1].r.sum():+6.1f}")
