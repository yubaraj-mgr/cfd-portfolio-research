"""Volatility-structure family test (VOL-A short-vol carry, VOL-B long-vol insurance).
Honest engine: research/dukascopy/drought_hunt_helpers.fast_sim (entry-bar exits, gap fills
at the OPEN beyond stops). Data: yfinance ^VIX spot daily 1990-2026 (web-validated flag),
SPX daily for realized vol. Costs per CAGE: real BB spread 0.17 idx pts RT (median H1 pull),
stress 1x/2x/3x; swap/roll: shorts credited ZERO, longs charged BB's measured roll-swap
0.0556 idx pts/night x 7/5 (Wed 3x). ASCII-only prints."""
import pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research" / "dukascopy"))
from drought_hunt_helpers import fast_sim

HERE = ROOT / "research" / "drought_hunt2"
SPREAD_1X = 0.17          # idx pts round-turn (BB median H1 spread 17 pts * 0.01)
LONG_ROLL_NIGHT = 0.0556 * 7 / 5   # idx pts per trading day held, Wed-3x averaged

# ---------- data ----------
vix = pd.read_csv(HERE / "vix_spot_daily.csv", parse_dates=["dt"])
vix = vix[["dt", "open", "high", "low", "close"]].dropna().sort_values("dt").reset_index(drop=True)
pc = vix["close"].shift(1)
vix["tr"] = pd.concat([(vix.high - vix.low).abs(), (vix.high - pc).abs(), (vix.low - pc).abs()], axis=1).max(axis=1)
vix["atr14"] = vix["tr"].rolling(14, min_periods=14).mean()
vix["sma10"] = vix["close"].rolling(10).mean()
vix["sma50"] = vix["close"].rolling(50).mean()

spx = pd.read_csv(HERE / "spx_spot_daily.csv", parse_dates=["dt"])[["dt", "close"]].rename(columns={"close": "spx"})
spx["ret"] = np.log(spx["spx"] / spx["spx"].shift(1))
spx["rv20"] = spx["ret"].rolling(20).std() * np.sqrt(252) * 100
vix = vix.merge(spx[["dt", "rv20"]], on="dt", how="left")
vix["rv20"] = vix["rv20"].ffill()
vix["vrp"] = vix["close"] - vix["rv20"]

o, h, l, c = vix["open"].values, vix["high"].values, vix["low"].values, vix["close"].values
atr, dts = vix["atr14"].values, vix["dt"].values
cl = vix["close"]

FILTERS = {
    "F1_belowSMA10": (cl < vix["sma10"]),
    "F2_belowSMA50": (cl < vix["sma50"]),
    "F3_VRPrich":    (vix["vrp"] > 4.0),
    "F4_spikefade":  (cl > 1.25 * vix["sma10"]),
}
LONG_FILTERS = {
    "L1_aboveSMA10": (cl > vix["sma10"]),
    "L2_aboveSMA50": (cl > vix["sma50"]),
}

def cost_trades(trades, side, spread_mult=1.0, roll_always=True):
    """Apply pessimistic costs. Returns DataFrame with r_net."""
    if not trades:
        return pd.DataFrame()
    df = pd.DataFrame(trades)
    df["spread_r"] = SPREAD_1X * spread_mult / df["stop_dist"]
    nights = df["hold_h"].clip(lower=0)          # daily bars held ~= nights
    if side == -1:
        df["swap_r"] = 0.0                        # shorts: credit ZERO (pre-registered)
    else:
        entry_vix = df["entry_px"]
        chg = LONG_ROLL_NIGHT * nights / df["stop_dist"]
        if not roll_always:                       # charge only when entered in calm (proxy contango)
            chg = np.where(entry_vix < 25.0, chg, 0.0)
        df["swap_r"] = chg
    df["r_net"] = df["r"] - df["spread_r"] - df["swap_r"]
    df["entry_dt"] = pd.to_datetime(df["entry_dt"])
    df["exit_dt"] = pd.to_datetime(df["exit_dt"])
    return df

def window_sum(df, a, b):
    m = (df["entry_dt"] >= a) & (df["entry_dt"] <= b)
    return df.loc[m, "r_net"].sum(), int(m.sum())

def report(df, name):
    if df.empty:
        print(f"{name}: NO TRADES"); return None
    full = df["r_net"].sum(); n = len(df); wr = (df["r_net"] > 0).mean()
    dr, dn = window_sum(df, "2013-01-01", "2017-12-31")
    ch, chn = window_sum(df, "2011-01-01", "2012-12-31")
    mo, mon = window_sum(df, "2018-01-01", "2026-12-31")
    b1, _ = window_sum(df, "1990-01-01", "2002-12-31")
    b2, _ = window_sum(df, "2003-01-01", "2014-12-31")
    b3, _ = window_sum(df, "2015-01-01", "2026-12-31")
    worst = df.nsmallest(3, "r_net")[["entry_dt", "exit_dt", "r_net", "reason"]]
    print(f"{name}: n={n} wr={wr:.2f} fullR={full:+.1f} | drought13-17={dr:+.1f}({dn}) "
          f"chop11-12={ch:+.1f}({chn}) modern18-26={mo:+.1f}({mon}) | blocks={b1:+.1f}/{b2:+.1f}/{b3:+.1f}")
    for _, r in worst.iterrows():
        print(f"    worst: {str(r['entry_dt'])[:10]} -> {str(r['exit_dt'])[:10]} r_net={r['r_net']:+.2f} {r['reason']}")
    return dict(name=name, n=n, wr=wr, full=full, drought=dr, chop=ch, modern=mo, b1=b1, b2=b2, b3=b3)

print("=" * 100)
print("VOL-A: SHORT-VIX carry configs (gap-fill honest, spread 1x, zero roll credit)")
print("=" * 100)
rows = []
for fname, fmask in FILTERS.items():
    sig = fmask.fillna(False).values
    for k in (2.0, 3.0):
        for tr_ in (2.0, 4.0):
            trades = fast_sim(o, h, l, c, atr, sig, dts, -1, k, tr_, 15, "VIX", f"A_{fname}_k{k}_t{tr_}")
            df = cost_trades(trades, -1, 1.0)
            r = report(df, f"A_{fname}_k{k}_t{tr_}")
            if r: rows.append((r, df))

print()
print("=" * 100)
print("VOL-B2: LONG-VIX momentum-gated configs (longs pay BB roll-swap every night held)")
print("=" * 100)
for fname, fmask in LONG_FILTERS.items():
    sig = fmask.fillna(False).values
    for k in (2.0, 3.0):
        for tr_ in (3.0, 6.0):
            trades = fast_sim(o, h, l, c, atr, sig, dts, +1, k, tr_, 15, "VIX", f"B2_{fname}_k{k}_t{tr_}")
            df = cost_trades(trades, +1, 1.0, roll_always=True)
            r = report(df, f"B2_{fname}_k{k}_t{tr_}")
            if r: rows.append((r, df))

print()
print("=" * 100)
print("VOL-B1: always-on 1-lot long VIX (buy-hold insurance), net of roll-swap")
print("=" * 100)
d = vix.dropna(subset=["close"]).copy()
d["pnl"] = d["close"].diff()                      # $ per lot per day (tick value $1/pt)
d["pnl_net"] = d["pnl"] - LONG_ROLL_NIGHT         # charge roll every trading day (max pessimism)
d["yr"] = d["dt"].dt.year
ann = d.groupby("yr")["pnl_net"].sum()
print("annual $ per 1 lot (VIX pts), net of roll:")
for y, v in ann.items():
    print(f"  {y}: {v:+.1f}")
dr_bleed = ann.loc[2013:2017].sum()
print(f"2013-2017 total bleed: {dr_bleed:+.1f} pts/lot; mean VIX then ~{d[(d.yr>=2013)&(d.yr<=2017)]['close'].mean():.1f}")
feb18 = d[(d["dt"] >= "2018-01-25") & (d["dt"] <= "2018-02-09")]["pnl_net"].sum()
mar20 = d[(d["dt"] >= "2020-02-20") & (d["dt"] <= "2020-03-20")]["pnl_net"].sum()
aug24 = d[(d["dt"] >= "2024-07-25") & (d["dt"] <= "2024-08-06")]["pnl_net"].sum()
print(f"crash payoffs pts/lot: Feb-2018 {feb18:+.1f}  Mar-2020 {mar20:+.1f}  Aug-2024 {aug24:+.1f}")
print(f"roll charge/yr ~ {LONG_ROLL_NIGHT*252:.1f} pts/lot at BB's current swap")
