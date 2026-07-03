"""Incumbents review 2026-07-03 (round 2): the 3 flags from the mini v5/v6 build.

1. WTI_Donchian55_Short — deep-negative under baseline-9 costs (0.12 spread pin).
   Fair check: re-book at the MEASURED 2018-26 median spread 0.056 (generous case,
   applied to ALL history) vs the 0.12 forward-pin. If it fails at 0.056 too, the
   cut is clean.
2. USTEC_D1EMA50_Reclaim  — deep -12.7R, drought -211R (grandfathered tailwind).
3. USDCHF_MR_StretchFade_Short — deep PF 0.9, -19.9R (the "didn't travel" module).
   For 2+3: leave-out on the AS-TRADED live book (CUT_MODULES excluded — the
   -31.4%-vs-baseline trap documented in the incumbents-cut memory), root + deep.

WARNING: module-level code — importing this file re-runs the review.
"""
import copy
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT, CUT_MODULES

D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")


# ── 1. WTI at pinned vs measured spread ────────────────────────────────────────
def wti_stats(label, trades, spread):
    pbf.SPREAD_PRICE["WTI"] = spread
    d = pd.DataFrame(pbf.apply_costs(copy.deepcopy(trades)))
    d = d[pd.notna(d["r_net"])].copy()
    for c in ("entry_dt", "exit_dt"):
        d[c] = pd.to_datetime(d[c])
    r = d["r_net"]
    wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
    m = (d.exit_dt >= D0) & (d.exit_dt < D1)
    yr = d.groupby(d["exit_dt"].dt.year)["r_net"].sum()
    print(f"  {label} spread={spread}: N={len(d):5,}  win={float((r>0).mean()*100):4.1f}%  "
          f"PF={wins/losses:.2f}  sumR={r.sum():+8.1f}  drought={r[m].sum():+7.1f}R  "
          f"redyrs={int((yr<0).sum())}/{len(yr)}  worstyr={yr.min():+.1f}  bestyr={yr.max():+.1f}",
          flush=True)


PIN = 0.12       # baseline-9 forward-pin (June-2026 live)
MEASURED = 0.056  # BlackBull 2018-26 median (generous applied to all history)

print("=" * 110, flush=True)
print("1) WTI_Donchian55_Short spread sensitivity", flush=True)
saved_dirs = (pbf.CANDLE_2018, pbf.SHORT_HUNT, pbf.BTC_DIR)
pbf.BTC_DIR = ROOT / "research" / "diversifier" / "crude_data"
wti_root = pbf.build_wti_trades()
pbf.CANDLE_2018 = ROOT / "research" / "dukascopy" / "data"
pbf.SHORT_HUNT = ROOT / "research" / "diversifier" / "commodity_deep_data"
wti_deep = pbf.build_wti_trades()
pbf.CANDLE_2018, pbf.SHORT_HUNT, pbf.BTC_DIR = saved_dirs
for sp in (PIN, MEASURED):
    wti_stats("ROOT 2018-26", wti_root, sp)
    wti_stats("DEEP 2011-26", wti_deep, sp)
pbf.SPREAD_PRICE["WTI"] = PIN  # restore


# ── 2/3. Leave-outs on the AS-TRADED book ──────────────────────────────────────
def book_stats(label, d):
    d = d.copy().sort_values("exit_dt").reset_index(drop=True)
    r = d["r_net"]
    wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
    wr = d["r_net"] * d["risk_pct"]
    eq = pbf.portfolio_equity(d, 12000.0, 1.0)
    ev = eq["equity"].values
    peak = np.maximum.accumulate(ev)
    ddpct = float(((ev - peak) / peak).min() * 100)
    m = (d.exit_dt >= D0) & (d.exit_dt < D1)
    print(f"  {label}: N={len(d):6,}  PF={wins/losses:.2f}  sumR={r.sum():+9.1f}  "
          f"DD={ddpct:6.1f}%  minEq=${ev.min():>9,.0f}  "
          f"drought={r[m].sum():+8.1f}R/{wr[m].sum():+7.1f}wR", flush=True)


FLAGS = ["USTEC_D1EMA50_Reclaim", "USDCHF_MR_StretchFade_Short"]
for tag, path in [("ROOT 2018-2026", ROOT / "portfolio_trades.csv"),
                  ("DEEP 2000-2026", ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv")]:
    d = pd.read_csv(path)
    d["risk_pct"] = d["module"].map(MODULE_RISK_PCT)
    d = d[pd.notna(d["risk_pct"]) & (d["risk_pct"] > 0) & ~d.module.isin(CUT_MODULES)]
    for c in ("entry_dt", "exit_dt"):
        d[c] = pd.to_datetime(d[c])
    print("=" * 110, flush=True)
    print(f"2/3) Leave-outs, AS-TRADED book, {tag} ($12K)", flush=True)
    book_stats("as-traded (base)         ", d)
    for f in FLAGS:
        book_stats(f"minus {f:24s}", d[d.module != f])
    book_stats("minus BOTH               ", d[~d.module.isin(FLAGS)])
    for f in FLAGS:
        x = d[d.module == f]
        r = x["r_net"]
        m = (x.exit_dt >= D0) & (x.exit_dt < D1)
        yr = x.groupby(x["exit_dt"].dt.year)["r_net"].sum()
        print(f"    {f}: N={len(x):5,}  sumR={r.sum():+8.1f}  "
              f"drought={r[m].sum():+7.1f}R  redyrs={int((yr<0).sum())}/{len(yr)}", flush=True)
