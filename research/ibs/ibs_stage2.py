"""IBS INDEX MR — STAGE 2: engine-grade gauntlet (2026-07-04, edge-research protocol).

Stage-1 survivor (FINDINGS.md). This stage books the candidate the way the DESK books
modules — R-units, pbf.apply_costs money-accounting, holdout geometry, PSR/DSR, and the
portfolio overlay — so the numbers are comparable with the live book and the RV-class
accounting artifacts cannot hide.

TRADE EXPRESSION (desk convention for stopless calendar/MR candidates = the EQ_Friday
precedent: 3x daily-ATR14 disaster stop + pbf.apply_costs):
  signal: daily close with IBS < 0.2 (IBS = (C-L)/(H-L))
  entry:  NEXT day's OPEN (stage-1 showed next-open is stronger AND it is the executable
          variant for the live H1 loop)
  stop:   entry - 3 x ATR14(daily, at signal bar) — disaster stop, gap-aware fills
  exit:   first daily close with IBS > 0.8, or the 3rd close after entry (timeout),
          or the stop (low <= stop -> fill at min(open, stop); entry-day checked too)
  one position per symbol; long only; costs via pbf.apply_costs (measured spread,
  SWAP_FRAC_NIGHT per calendar night, gap fills).

PRE-REGISTERED STAGE-2 KILL LINES:
  S1. Holdout material loss (block sum < -5R or avg < -0.02R) in test 23-24 or fwd >=2025.
  S2. PSR < 0.90 on the pooled net-R series (single pre-registered spec), or
      DSR(n_trials=16, the hunt's candidate count) < 0.50.
  S3. Portfolio overlay at 0.30% risk must IMPROVE deep maxDD or drought R without
      cutting CAGR/DD ratio — a diversifier that worsens the book is a no.
  S4. Min-lot floor: median stop must be tradeable at 0.30% risk on $12K (US500/USTEC
      min 0.1 lot) — else PARK (capital).

Run: PYTHONUTF8=1 python research/ibs/ibs_stage2.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.research.psr import psr, deflated_sharpe
from src.strategy.module_meta import MODULE_RISK_PCT

DEEP = ROOT / "research" / "dukascopy" / "data"


def build_ibs_trades(sym_file, symbol, module):
    df = pd.read_csv(DEEP / sym_file, sep=None, engine="python")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"], format="%Y.%m.%d")
    df = df.sort_values("dt").reset_index(drop=True)
    rng = df["high"] - df["low"]
    df["ibs"] = np.where(rng > 0, (df["close"] - df["low"]) / rng, 0.5)
    tr = df["high"].combine(df["close"].shift(), max) - df["low"].combine(df["close"].shift(), min)
    df["atr14"] = tr.rolling(14).mean()

    n = len(df)
    trades = []
    i = 14
    while i < n - 1:
        if df["ibs"].iloc[i] < 0.2 and not np.isnan(df["atr14"].iloc[i]):
            e_i = i + 1
            e_px = df["open"].iloc[e_i]
            stop = e_px - 3.0 * df["atr14"].iloc[i]
            stop_dist = e_px - stop
            x_i, x_px, reason = None, None, None
            for j in range(e_i, min(e_i + 4, n)):
                lo, op, cl = df["low"].iloc[j], df["open"].iloc[j], df["close"].iloc[j]
                if lo <= stop:                       # disaster stop, gap-aware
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
                "symbol": symbol, "module": module, "side": "long",
                "entry_dt": df["dt"].iloc[e_i], "exit_dt": df["dt"].iloc[x_i],
                "entry_px": float(e_px), "exit_px": float(x_px),
                "stop_dist": float(stop_dist),
                "r": (float(x_px) - float(e_px)) / float(stop_dist),
                "reason": reason,
                "hold_h": int((x_i - e_i) * 24),
            })
            i = x_i + 1
        else:
            i += 1
    return pbf.apply_costs(trades)


def block_report(t, label):
    r = t["r_net"]
    wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
    print(f"\n{label}: n={len(t)}  PF={wins/losses:.2f}  sumR={r.sum():+.1f}  "
          f"avgR={r.mean():+.3f}  win={100*(r>0).mean():.1f}%  "
          f"medStop={t.stop_dist.median():.1f}pts")
    t = t.copy()
    t["year"] = t.exit_dt.dt.year
    for tag, m in [("train <=2022", t.year <= 2022), ("test 23-24", t.year.isin([2023, 2024])),
                   ("fwd >=2025", t.year >= 2025)]:
        s = t[m]["r_net"]
        if len(s):
            mat = "MATERIAL-LOSS" if (s.sum() < -5 or s.mean() < -0.02) else "ok"
            print(f"  {tag:<14} n={len(s):4d}  sumR {s.sum():+8.1f}  avgR {s.mean():+.3f}  [{mat}]")
    dr = t[(t.exit_dt >= "2013-01-01") & (t.exit_dt < "2018-01-01")]["r_net"]
    print(f"  drought 13-17: n={len(dr)}  sumR {dr.sum():+.1f}")
    yr = t.groupby("year")["r_net"].sum()
    print("  yearly R: " + "  ".join(f"{y}:{v:+.0f}" for y, v in yr.items()))
    return r


mods = [("US500.a_Daily.csv", "US500.a", "IBS_US500_Long"),
        ("USTEC.a_Daily.csv", "USTEC.a", "IBS_USTEC_Long")]
all_trades = []
for f, s, m in mods:
    t = pd.DataFrame(build_ibs_trades(f, s, m))
    t = t[pd.notna(t.r_net)]
    all_trades.append(t)
    block_report(t, m)

pool = pd.concat(all_trades).sort_values("exit_dt").reset_index(drop=True)
r = pool["r_net"]
print(f"\nPOOLED: n={len(pool)}  sumR {r.sum():+.1f}  avgR {r.mean():+.3f}")
p = psr(list(r))
d = deflated_sharpe(list(r), n_trials=16, trials_sr_std=0.05)
d = d[0] if isinstance(d, tuple) else d
print(f"PSR = {p:.3f}  (S2 line: >= 0.90)")
print(f"DSR(n_trials=16) = {d:.3f}  (S2 line: >= 0.50)")

# 2x SPREAD stress (swap stays 1x per gate calibration)
def stress2x(t, sym):
    spr = pbf.SPREAD_PRICE[sym]
    extra = spr / t["stop_dist"]
    return (t["r_net"] - extra)
s2 = pd.concat([stress2x(t, t.symbol.iloc[0]) for t in all_trades])
print(f"2x spread stress: pooled sumR {s2.sum():+.1f} (1x was {r.sum():+.1f})")

# S4 min-lot floor at $12K, 0.30% risk
for t in all_trades:
    sym = t.symbol.iloc[0]
    med_stop = t.stop_dist.median()
    lot = (12000 * 0.003) / (med_stop * 1.0)     # $1/pt per lot, both indices
    print(f"S4 floor {sym}: median stop {med_stop:.0f}pts -> ideal lot {lot:.2f} vs min 0.1 "
          f"-> {'OK' if lot >= 0.1 else 'BELOW MIN'}")

# S3 portfolio overlay on the deep v5 book at 0.30% risk
print("\nbuilding deep v5 book for overlay (structure rebuild, ~2min) ...", flush=True)
pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = DEEP
TIER1 = ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim", "USDJPY_Long",
         "US500_ORB_Long", "AUDJPY_Long", "EURUSD_MR_DipFade_Long"]
st = pd.DataFrame(pbf.apply_costs(pbf.build_structure_trades()))
st = st[pd.notna(st["r_net"])].copy()
st["risk_pct"] = 0.3
book = pd.read_csv(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv")
book = book[book.module.isin(TIER1)].copy()
book["risk_pct"] = book["module"].map({**MODULE_RISK_PCT, "EURUSD_MR_DipFade_Long": 0.5}).fillna(1.0)
COLS = ["symbol", "module", "entry_dt", "exit_dt", "r_net", "risk_pct"]
ibs_p = pool.copy()
ibs_p["risk_pct"] = 0.30
base = pd.concat([book[COLS[:5]].assign(risk_pct=book["risk_pct"]), st[COLS]], ignore_index=True)
for c in ("entry_dt", "exit_dt"):
    base[c] = pd.to_datetime(base[c])
with_ibs = pd.concat([base, ibs_p[COLS]], ignore_index=True).sort_values("exit_dt")

def pstats(d, tag):
    eq = pbf.portfolio_equity(d, 12000.0, 1.0)
    ev = eq["equity"].values
    peak = np.maximum.accumulate(ev)
    dd = float(((ev - peak) / peak).min() * 100)
    yrs = (d["exit_dt"].max() - d["entry_dt"].min()).days / 365.25
    cagr = (ev[-1] / 12000.0) ** (1 / yrs) - 1
    dr = d[(d.exit_dt >= "2013-01-01") & (d.exit_dt < "2018-01-01")]
    drw = (dr["r_net"] * dr["risk_pct"]).sum()
    # max underwater
    under, worst, peak_i = 0, 0, 0
    dts = eq["exit_dt"].values
    for k in range(len(ev)):
        if ev[k] >= ev[peak_i]:
            peak_i = k
        else:
            dur = (pd.Timestamp(dts[k]) - pd.Timestamp(dts[peak_i])).days / 365.25
            worst = max(worst, dur)
    print(f"  {tag:<12} maxDD {dd:+.1f}%  CAGR {cagr*100:.1f}%  drought {drw:+.1f}wR  "
          f"maxUW {worst:.2f}yr  final ${ev[-1]:,.0f}")
    return dd, cagr, drw, worst

print("S3 overlay (deep, $12K):")
b = pstats(base.sort_values("exit_dt"), "v5 alone")
w = pstats(with_ibs, "v5 + IBS 0.3%")
