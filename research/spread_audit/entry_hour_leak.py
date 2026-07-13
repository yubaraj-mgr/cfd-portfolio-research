# -*- coding: utf-8 -*-
"""PART B of the spread/rollover audit: do our LIVE modules enter at expensive hours?

Cross the measured broker spread-by-hour (spread_by_hour.csv, PART A) against every
live-module trade's ACTUAL entry hour (research/stop_audit/ref_mini_v5_deep_trades.csv,
same server clock). Per live symbol: entry-hour histogram, % in the rollover-spike
window, and the decisive number -> TRADE-WEIGHTED measured spread vs the FLAT spread the
backtest assumes. ratio <= 1 => backtest is conservative, no live leak; ratio > 1 =>
live pays more than modeled (a real leak), sized as the % under-estimate.

Run: PYTHONUTF8=1 python research/spread_audit/entry_hour_leak.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
from src.strategy.module_meta import MODULE_META, CUT_MODULES  # noqa: E402

MODELED = {  # pbf SPREAD_PRICE (flat, per symbol) — what the backtest charges
    "BTCUSD.a": 12.05, "USDJPY.a": 0.012, "AUDJPY.a": 0.024, "GBPJPY.a": 0.020,
    "US500.a": 0.41, "USTEC.a": 0.97, "XAUUSD.a": 0.19, "EURUSD.a": 0.00010,
    "USDCHF.a": 0.00012, "WTI": 0.12,
}
LIVE = [m for m in MODULE_META if m not in CUT_MODULES]

sbh = pd.read_csv(ROOT / "research/spread_audit/spread_by_hour.csv")
# canon -> {hour: measured median spread}
curve = {c: g.set_index("hour")["med"].to_dict() for c, g in sbh.groupby("canon")}

ref = pd.read_csv(ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv",
                  parse_dates=["entry_dt", "exit_dt"])
ref = ref[ref.module.isin(LIVE)].copy()
ref["hour"] = ref.entry_dt.dt.hour
SPIKE = {22, 23, 0, 1}  # server rollover window (17:00 NY +/- ~2h)

print(f"live modules: {len(LIVE)}  |  live trades in ref: {len(ref)}")
print("=" * 92)
print(f"{'symbol':10} {'modeled':>8} {'trade-wt meas':>13} {'ratio':>6} {'%spike':>7} "
      f"{'n':>6}  peak entry hours")
sym_rows = []
for canon in sorted(ref.symbol.unique()):
    sub = ref[ref.symbol == canon]
    cv = curve.get(canon, {})
    if not cv:
        continue
    daymed = np.nanmedian(list(cv.values()))
    # per-trade measured spread at its entry hour (fallback to day median for gaps e.g. hr0)
    meas = sub.hour.map(lambda h: cv.get(h) if cv.get(h) == cv.get(h) else daymed)
    twt = float(meas.mean())
    modeled = MODELED.get(canon, np.nan)
    ratio = twt / modeled if modeled else np.nan
    pct_spike = 100.0 * sub.hour.isin(SPIKE).mean()
    top = sub.hour.value_counts().head(4)
    peaks = " ".join(f"{h}h:{n}" for h, n in top.items())
    flag = "  <-- LEAK" if ratio > 1.10 else ("  (conservative)" if ratio < 0.90 else "")
    print(f"{canon:10} {modeled:>8.5g} {twt:>13.5g} {ratio:>6.2f} {pct_spike:>6.1f}% "
          f"{len(sub):>6}  {peaks}{flag}")
    sym_rows.append(dict(symbol=canon, modeled=modeled, trade_wt_meas=twt, ratio=ratio,
                         pct_spike=pct_spike, n=len(sub)))

print("=" * 92)
res = pd.DataFrame(sym_rows)
leaks = res[res.ratio > 1.10]
if len(leaks):
    print("LEAK symbols (live pays > modeled at the hours we actually trade):")
    for _, r in leaks.iterrows():
        print(f"  {r.symbol}: modeled {r.modeled:.5g} vs trade-weighted {r.trade_wt_meas:.5g} "
              f"= {100 * (r.ratio - 1):+.0f}% under-modeled; {r.pct_spike:.0f}% of entries in spike window")
else:
    print("No symbol trade-weighted spread exceeds its modeled spread by >10% -> no material")
    print("rollover leak: our entries do NOT cluster in the expensive hours (or the model is")
    print("already conservative there).")
res.to_csv(ROOT / "research/spread_audit/entry_hour_leak.csv", index=False)
print("\nwrote entry_hour_leak.csv")
