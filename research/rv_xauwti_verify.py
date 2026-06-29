"""
rv_xauwti_verify.py — confirm the RV_Spread_XAUWTI_EA's encoded rules reproduce the validated
research, and print the CURRENT live z-reading (what the EA would do on the latest daily bar).
Mirrors research/relative_value_hunt.py exactly for XAU-WTI, win=20, entry z>=3.0 (the de-biased
market-on-close model). Gold = Dukascopy XAUUSD.a daily ; WTI = commodity_deep_data daily.
"""
import sys, pathlib, importlib.util
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
H = importlib.util.spec_from_file_location("dh", ROOT / "research/dukascopy/drought_hunt_helpers.py")
HH = importlib.util.module_from_spec(H); H.loader.exec_module(HH)
CMD = ROOT / "research/diversifier/commodity_deep_data"

WIN, ENTRY, STOP, HOLD, COST = 20, 3.0, 3.5, 40, 0.50      # matches the hunt's XAU-WTI config
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")


def bdaily(sym):
    return HH.load_h1(sym).set_index("dt")["close"].resample("1D").last().dropna()


def cdaily(name):
    df = pd.read_csv(CMD / f"{name}_Daily.csv"); df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], errors="coerce")
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df.dropna(subset=["dt", "close"]).set_index("dt")["close"].sort_index()


def spread_series(a, b, win):
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    beta = df["a"].rolling(win).cov(df["b"]) / df["b"].rolling(win).var()   # per-row rolling beta
    sp = df["a"] - beta * df["b"]
    z = (sp - sp.rolling(win).mean()) / sp.rolling(win).std()
    return df.index, sp, z, beta, sp.rolling(win).std()


def trades(a, b, win, entry, stop, hold, cost):
    idx, sp, z, beta, sd = spread_series(a, b, win)
    z = z.values; spv = sp.values; sdv = sd.values
    out = []; i = win + 1; n = len(spv); pos = None
    while i < n:
        if pos is None:
            if z[i] >= entry: pos = (-1, i)
            elif z[i] <= -entry: pos = (+1, i)
        else:
            side, ei = pos; zi = z[i]; held = i - ei
            if (side == 1 and zi >= 0) or (side == -1 and zi <= 0) or abs(zi) >= stop or (hold > 0 and held >= hold):
                r = (spv[i] - spv[ei]) * side / max(sdv[ei], 1e-9) - cost / max(sdv[ei], 1e-9)
                out.append((idx[i], r, side)); pos = None
        i += 1
    return pd.DataFrame(out, columns=["exit_dt", "r", "side"]), idx, z


a, b = bdaily("XAUUSD.a"), cdaily("WTI")
t, idx, z = trades(a, b, WIN, ENTRY, STOP, HOLD, COST)
t["exit_dt"] = pd.to_datetime(t["exit_dt"])
dr = t[(t.exit_dt >= D0) & (t.exit_dt < D1)]["r"]
L = t[t.side == 1]["r"]; S = t[t.side == -1]["r"]
print("=" * 74)
print(f"EA RULES REPLICATED — XAU-WTI win={WIN} entry|z|>={ENTRY} stop|z|>={STOP} hold={HOLD}")
print("=" * 74)
print(f"  trades        : {len(t)}        (research found 33)")
print(f"  win rate      : {(t.r>0).mean()*100:5.1f}%   (research 81.8%)")
print(f"  full R        : {t.r.sum():+6.1f}R   (research +35.5R)")
print(f"  drought R     : {dr.sum():+6.1f}R   (research +12.7R)  over {len(dr)} trades")
print(f"  long-side R   : {L.sum():+6.1f}R   short-side R: {S.sum():+6.1f}R   (both +ve = not a gold costume)")
print("-" * 74)
print("  LATEST z-readings (most recent daily bars):")
for k in range(-6, 0):
    zz = z[k]
    tag = ""
    if zz >= ENTRY: tag = "  <- SHORT spread (short GOLD / long WTI)"
    elif zz <= -ENTRY: tag = "  <- LONG spread (long GOLD / short WTI)"
    print(f"    {idx[k].date()}  z = {zz:+.2f}{tag}")
print("=" * 74)
ok = (len(t) == 33 and (t.r > 0).mean() > 0.78 and L.sum() > 0 and S.sum() > 0)
print("  PASS — encoded rules regenerate the validated edge (both legs +ve)." if ok
      else "  CHECK — numbers drifted from research; investigate before trusting.")
