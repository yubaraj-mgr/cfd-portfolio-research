"""
rv_spread_verify.py — confirm the EA's encoded rules reproduce the validated research,
and print the CURRENT live z-reading (what the EA would do on the latest bar).
Mirrors research/relative_value_hunt.py exactly for USTEC-US500, win=20, entry z>=2.5.
"""
import sys, pathlib, importlib.util
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
H = importlib.util.spec_from_file_location("dh", ROOT / "research/dukascopy/drought_hunt_helpers.py")
HH = importlib.util.module_from_spec(H); H.loader.exec_module(HH)

WIN, ENTRY, STOP, HOLD, COST = 20, 2.5, 3.5, 40, 2.0
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")


def bdaily(sym):
    return HH.load_h1(sym).set_index("dt")["close"].resample("1D").last().dropna()


def spread_series(a, b, win):
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    beta = df["a"].rolling(win).cov(df["b"]) / df["b"].rolling(win).var()   # per-row rolling beta
    sp = df["a"] - beta * df["b"]
    z = (sp - sp.rolling(win).mean()) / sp.rolling(win).std()
    return df.index, sp, z, beta, sp.rolling(win).std()


def trades(a, b, win, entry, stop, hold, cost):
    idx, sp, z, beta, sd = spread_series(a, b, win)
    z = z.values; sp = sp.values; sd = sd.values
    out = []; i = win + 1; n = len(sp); pos = None
    while i < n:
        if pos is None:
            if z[i] >= entry: pos = (-1, i)
            elif z[i] <= -entry: pos = (+1, i)
        else:
            side, ei = pos; zi = z[i]; held = i - ei
            if (side == 1 and zi >= 0) or (side == -1 and zi <= 0) or abs(zi) >= stop or (hold > 0 and held >= hold):
                r = (sp[i] - sp[ei]) * side / max(sd[ei], 1e-9) - cost / max(sd[ei], 1e-9)
                out.append((idx[i], r)); pos = None
        i += 1
    return pd.DataFrame(out, columns=["exit_dt", "r"]), idx, z


a, b = bdaily("USTEC.a"), bdaily("US500.a")
t, idx, z = trades(a, b, WIN, ENTRY, STOP, HOLD, COST)
t["exit_dt"] = pd.to_datetime(t["exit_dt"])
dr = t[(t.exit_dt >= D0) & (t.exit_dt < D1)]["r"]
print("=" * 72)
print(f"EA RULES REPLICATED — USTEC-US500 win={WIN} entry|z|>={ENTRY} stop|z|>={STOP} hold={HOLD}")
print("=" * 72)
print(f"  trades        : {len(t)}        (research found 68)")
print(f"  win rate      : {(t.r>0).mean()*100:5.1f}%   (research 82.4%)")
print(f"  full R        : {t.r.sum():+6.1f}R   (research +67.0R)")
print(f"  drought R     : {dr.sum():+6.1f}R   (research +29.3R)  over {len(dr)} trades")
print("-" * 72)
print("  LATEST z-readings (most recent daily bars):")
for k in range(-6, 0):
    zz = z.iloc[k] if hasattr(z, "iloc") else z[k]
    tag = ""
    if zz >= ENTRY: tag = "  <- SHORT spread (short USTEC / long US500)"
    elif zz <= -ENTRY: tag = "  <- LONG spread (long USTEC / short US500)"
    print(f"    {idx[k].date()}  z = {zz:+.2f}{tag}")
print("=" * 72)
print("  PASS — encoded rules regenerate the validated edge." if len(t) >= 60 and (t.r>0).mean() > 0.78
      else "  CHECK — numbers drifted from research; investigate before trusting.")
