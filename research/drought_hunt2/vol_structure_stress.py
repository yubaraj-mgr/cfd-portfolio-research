"""Stress battery for the one positive cell (F4 spike-fade short) + XIV-credit sensitivity.
ASCII-only prints."""
import pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research" / "dukascopy"))
from drought_hunt_helpers import fast_sim

HERE = ROOT / "research" / "drought_hunt2"
SPREAD_1X = 0.17
ROLL_NIGHT = 0.0556 * 7 / 5     # pts per trading day (Wed 3x avg)
SHORT_CREDIT = 0.0514 * 7 / 5   # BB's CURRENT short swap credit (sensitivity only)

vix = pd.read_csv(HERE / "vix_spot_daily.csv", parse_dates=["dt"])
vix = vix[["dt", "open", "high", "low", "close"]].dropna().sort_values("dt").reset_index(drop=True)
pc = vix["close"].shift(1)
vix["tr"] = pd.concat([(vix.high - vix.low).abs(), (vix.high - pc).abs(), (vix.low - pc).abs()], axis=1).max(axis=1)
vix["atr14"] = vix["tr"].rolling(14, min_periods=14).mean()
vix["sma10"] = vix["close"].rolling(10).mean()
vix["sma50"] = vix["close"].rolling(50).mean()
o, h, l, c = vix["open"].values, vix["high"].values, vix["low"].values, vix["close"].values
atr, dts = vix["atr14"].values, vix["dt"].values

def windows(df):
    def w(a, b):
        m = (df["entry_dt"] >= a) & (df["entry_dt"] <= b)
        return df.loc[m, "r_net"].sum(), int(m.sum())
    return dict(full=(df["r_net"].sum(), len(df)),
                drought=w("2013-01-01", "2017-12-31"), chop=w("2011-01-01", "2012-12-31"),
                modern=w("2018-01-01", "2026-12-31"),
                b1=w("1990-01-01", "2002-12-31"), b2=w("2003-01-01", "2014-12-31"),
                b3=w("2015-01-01", "2026-12-31"))

def costs(trades, spread_mult=1.0, prop_spread=False, backw_carry=True, short_credit=False):
    df = pd.DataFrame(trades)
    if df.empty: return df
    df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["exit_dt"] = pd.to_datetime(df["exit_dt"])
    sp = SPREAD_1X * spread_mult
    if prop_spread:  # spread scales with panic level (measured 0.17 at VIX ~16.5)
        df["spread_r"] = sp * (df["entry_px"] / 16.5).clip(lower=1.0) / df["stop_dist"]
    else:
        df["spread_r"] = sp / df["stop_dist"]
    nights = df["hold_h"].clip(lower=0)
    df["swap_r"] = 0.0
    if backw_carry:  # shorts entered in spike regime pay backwardation convergence
        df["swap_r"] += np.where(df["entry_px"] >= 25.0, ROLL_NIGHT * nights / df["stop_dist"], 0.0)
    if short_credit:  # XIV sensitivity: credit BB's CURRENT short swap on calm-regime shorts
        df["swap_r"] -= np.where(df["entry_px"] < 25.0, SHORT_CREDIT * nights / df["stop_dist"], 0.0)
    df["r_net"] = df["r"] - df["spread_r"] + 0.0 - df["swap_r"]
    return df

def line(tag, df):
    w = windows(df)
    print(f"{tag}: n={w['full'][1]} fullR={w['full'][0]:+.1f} | drought={w['drought'][0]:+.1f}({w['drought'][1]}) "
          f"chop={w['chop'][0]:+.1f} modern={w['modern'][0]:+.1f} | blocks {w['b1'][0]:+.1f}/{w['b2'][0]:+.1f}/{w['b3'][0]:+.1f}")

print("=" * 100)
print("F4 SPIKE-FADE SHORT stress battery (base config k=2, t=2, max_hold 15)")
print("=" * 100)
sig = (vix["close"] > 1.25 * vix["sma10"]).fillna(False).values
for k, t in [(2.0, 2.0), (3.0, 2.0)]:
    trades = fast_sim(o, h, l, c, atr, sig, dts, -1, k, t, 15, "VIX", "F4")
    print(f"--- k={k} target={t}")
    line("  1x flat spread + backw carry", costs(trades, 1.0))
    line("  2x flat spread + backw carry", costs(trades, 2.0))
    line("  3x flat spread + backw carry", costs(trades, 3.0))
    line("  1x PROPORTIONAL panic spread", costs(trades, 1.0, prop_spread=True))
    line("  2x PROPORTIONAL panic spread", costs(trades, 2.0, prop_spread=True))

# entry-timing robustness: enter at t+2 open (stale/artifact open print check)
sig2 = np.roll(sig, 1); sig2[0] = False
for k, t in [(2.0, 2.0), (3.0, 2.0)]:
    trades = fast_sim(o, h, l, c, atr, sig2, dts, -1, k, t, 15, "VIX", "F4d")
    line(f"  DELAYED entry t+2 open, k={k}, 1x+carry", costs(trades, 1.0))

# crash-window inspection + concentration, base config
trades = fast_sim(o, h, l, c, atr, sig, dts, -1, 2.0, 2.0, 15, "VIX", "F4")
df = costs(trades, 1.0)
print()
print("crash-window trades (base config, 1x + carry):")
for a, b, tag in [("2008-08-01", "2009-01-31", "GFC-2008"), ("2018-01-20", "2018-03-31", "Feb-2018"),
                  ("2020-02-01", "2020-05-31", "Mar-2020"), ("2024-07-20", "2024-09-30", "Aug-2024")]:
    m = df[(df["entry_dt"] >= a) & (df["entry_dt"] <= b)]
    s = m["r_net"].sum() if len(m) else 0.0
    print(f"  {tag}: n={len(m)} sumR={s:+.2f}")
    for _, r in m.iterrows():
        print(f"     {str(r['entry_dt'])[:10]} entry_px={r['entry_px']:.1f} -> {str(r['exit_dt'])[:10]} "
              f"exit_px={r['exit_px']:.1f} r_net={r['r_net']:+.2f} {r['reason']}")
print()
top = df.nlargest(5, "r_net")[["entry_dt", "entry_px", "r_net"]]
print("top-5 winners (concentration check):")
for _, r in top.iterrows():
    print(f"  {str(r['entry_dt'])[:10]} entry_px={r['entry_px']:.1f} r_net={r['r_net']:+.2f}")
print(f"top-5 share of full net: {top['r_net'].sum() / df['r_net'].sum() * 100:.0f}%")
yr = df.set_index("entry_dt")["r_net"].resample("YS").sum()
neg_years = (yr < 0).sum()
print(f"yearly R: mean {yr.mean():+.2f}, negative years {neg_years}/{len(yr)}, worst {yr.min():+.2f} ({yr.idxmin().year})")

# G7 correlation to the honest deep book (monthly R)
book = pd.read_csv(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv", parse_dates=["exit_dt"])
bm = book.set_index("exit_dt")["r_net"].resample("MS").sum()
fm = df.set_index("exit_dt")["r_net"].resample("MS").sum()
al = pd.concat([bm, fm], axis=1, keys=["book", "f4"]).fillna(0.0)
al = al[(al.index >= "2000-01-01")]
print(f"G7 corr monthly R vs deep book (2000+): {al['book'].corr(al['f4']):+.3f}")

print()
print("=" * 100)
print("XIV-credit SENSITIVITY: grind shorts WITH BB current short-swap credited (calm entries)")
print("=" * 100)
for fname, fmask in [("F1_belowSMA10", vix["close"] < vix["sma10"]),
                     ("F2_belowSMA50", vix["close"] < vix["sma50"])]:
    s_ = fmask.fillna(False).values
    trades = fast_sim(o, h, l, c, atr, s_, dts, -1, 3.0, 2.0, 15, "VIX", fname)
    line(f"  {fname} k3 t2 +CREDIT", costs(trades, 1.0, short_credit=True))
