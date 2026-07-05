"""USTEC IBS RE-CUT ON REPAIRED DATA (2026-07-04).

The adversarial panel parked IBS_USTEC_Long as REAL-but-capital-gated, with one debt:
re-cut on repaired data (77-day 2023 hole -> one fabricated 79-day "3-day" trade;
synthetic 2011-13 bars). repair_ustec_daily.py fixed both. This script grades the
park on the clean series.

Engine: build_ibs_trades copied VERBATIM from ibs_stage2.py (same signal, next-open
entry, 3xATR14 disaster stop, gap-aware fills, IBS>0.8 / 3rd-close exits,
pbf.apply_costs). Window: entries >= 2014-01-01 (manifest clean window; 2013-H2 is
ATR warmup only).

PRE-REGISTERED LINES (park stands or falls, nothing else):
  R1. Random-entry bootstrap (identical engine, matched expected count, 1000 iters):
      actual avg r_net must sit >= 95th percentile — else the "alpha" was the dirt
      and the park converts to KILL (same line that killed US500 at 85-88th pct).
  R2. No material-loss holdout block (sum < -5R or avg < -0.02R in test 23-24 / fwd).
  Park economics restated either way (min-lot floor at $12K, unlock equity).

Run: PYTHONUTF8=1 python research/ibs/ustec_recut.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

SRC = ROOT / "research" / "dukascopy" / "data" / "USTEC.a_Daily_repaired.csv"
START = pd.Timestamp("2014-01-01")

df = pd.read_csv(SRC, sep=None, engine="python")
df.columns = [c.strip("<>").lower() for c in df.columns]
df["dt"] = pd.to_datetime(df["date"], format="%Y.%m.%d")
df = df.sort_values("dt").reset_index(drop=True)
rng = df["high"] - df["low"]
df["ibs"] = np.where(rng > 0, (df["close"] - df["low"]) / rng, 0.5)
tr = df["high"].combine(df["close"].shift(), max) - df["low"].combine(df["close"].shift(), min)
df["atr14"] = tr.rolling(14).mean()
n = len(df)


def build(signal_days):
    """signal_days: boolean array 'day i is a signal candidate' — verbatim ibs_stage2
    trade mechanics; only the signal source is pluggable (for the bootstrap)."""
    trades = []
    i = 14
    while i < n - 1:
        if signal_days[i] and not np.isnan(df["atr14"].iloc[i]) and df["dt"].iloc[i + 1] >= START:
            e_i = i + 1
            e_px = df["open"].iloc[e_i]
            stop = e_px - 3.0 * df["atr14"].iloc[i]
            stop_dist = e_px - stop
            x_i, x_px, reason = None, None, None
            for j in range(e_i, min(e_i + 4, n)):
                lo, op, cl = df["low"].iloc[j], df["open"].iloc[j], df["close"].iloc[j]
                if lo <= stop:
                    x_i, x_px, reason = j, min(op, stop), "SL"
                    break
                if j > e_i and df["ibs"].iloc[j] > 0.8:
                    x_i, x_px, reason = j, cl, "TP"
                    break
                if j == min(e_i + 3, n - 1):
                    x_i, x_px, reason = j, cl, "TIMEOUT"
                    break
            if x_i is None:
                x_i, x_px, reason = min(e_i + 3, n - 1), df["close"].iloc[min(e_i + 3, n - 1)], "TIMEOUT"
            trades.append({
                "symbol": "USTEC.a", "module": "IBS_USTEC_Long", "side": "long",
                "entry_dt": df["dt"].iloc[e_i], "exit_dt": df["dt"].iloc[x_i],
                "entry_px": float(e_px), "exit_px": float(x_px),
                "stop_dist": float(stop_dist),
                "r": (float(x_px) - float(e_px)) / float(stop_dist),
                "reason": reason,
            })
            i = x_i + 1
        else:
            i += 1
    t = pd.DataFrame(pbf.apply_costs(trades))
    return t[pd.notna(t["r_net"])]


# ---- actual
t = build((df["ibs"] < 0.2).values)
r = t["r_net"]
wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
print(f"ACTUAL (repaired, 2014+): n={len(t)}  sumR {r.sum():+.1f}  avgR {r.mean():+.3f}  "
      f"PF {wins/losses:.2f}  win {100*(r>0).mean():.1f}%")
t["year"] = t["exit_dt"].dt.year
for tag, m in [("train <=2022", t.year <= 2022), ("test 23-24", t.year.isin([2023, 2024])),
               ("fwd >=2025", t.year >= 2025)]:
    s = t[m]["r_net"]
    mat = "MATERIAL-LOSS" if (s.sum() < -5 or s.mean() < -0.02) else "ok"
    print(f"  {tag:<14} n={len(s):4d}  sumR {s.sum():+8.1f}  avgR {s.mean():+.3f}  [{mat}]")
yr = t.groupby("year")["r_net"].sum()
print("  yearly R: " + "  ".join(f"{y}:{v:+.0f}" for y, v in yr.items()))
hole = t[(t.entry_dt >= "2023-08-01") & (t.entry_dt <= "2023-11-30")]
print(f"  trades in the former hole window: {len(hole)}  sumR {hole['r_net'].sum():+.1f}  "
      f"(dirty file fabricated one 79-day trade here)")

# ---- R1: random-entry bootstrap, identical engine, matched expected count
eligible = (~df["atr14"].isna()).values & (np.arange(n) >= 14) & (np.arange(n) < n - 1)
n_sig = int((df["ibs"] < 0.2).values[eligible].sum())
p_sig = n_sig / eligible.sum()
rng_ = np.random.default_rng(20260704)
sums, avgs = [], []
for _ in range(1000):
    rand_days = eligible & (rng_.random(n) < p_sig)
    tb = build(rand_days)
    sums.append(tb["r_net"].sum())
    avgs.append(tb["r_net"].mean())
avgs, sums = np.array(avgs), np.array(sums)
pct = 100 * (avgs < r.mean()).mean()
z = (r.mean() - avgs.mean()) / avgs.std()
print(f"\nR1 bootstrap (1000 iters, identical engine): random avgR {avgs.mean():+.3f} "
      f"(sd {avgs.std():.3f}) | actual {r.mean():+.3f} -> pct {pct:.1f}  z={z:+.2f}")
print(f"   random sumR mean {sums.mean():+.1f} vs actual {r.sum():+.1f}")
print(f"   R1 (>=95th pct): {'PASS - alpha survives clean data' if pct >= 95 else 'FAIL - KILL the park'}")

# ---- park economics restated (min-lot floor at $12K / 0.30%)
recent = t[t.exit_dt >= "2024-01-01"]
med_stop = recent["stop_dist"].median()
lot = (12000 * 0.003) / med_stop            # $1/pt per lot
unlock = 0.1 * med_stop / 0.003
print(f"\npark economics: median stop (2024+) {med_stop:.0f}pts -> ideal lot {lot:.3f} vs "
      f"min 0.1 -> unlock equity ~${unlock:,.0f} at 0.30% risk")
