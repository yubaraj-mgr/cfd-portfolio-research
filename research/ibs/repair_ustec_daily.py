"""USTEC DAILY REPAIR (2026-07-04) — fix the two data defects the IBS adversarial
panel found in research/dukascopy/data/USTEC.a_Daily.csv:
  1. 77-calendar-day hole 2023-08-25..2023-11-10 (54 business days) — fabricated a
     79-day "3-day" IBS trade inside the test block.
  2. Partly synthetic 2011-2013 bars (up to 33% zero-range).

Repair: fill the hole from the MEX-era second-broker cache
data/mt5_broker/USTEC.a_Daily.csv (continuous 2018-2026, 24h-session CFD bars =
IBS-consistent; the live BB terminal was tried first but its server refuses to
serve 2019/2022-24 NAS100 history). Level ratio verified on overlap days and the
patch is seam-scaled. TRUNCATE to 2013-06-01+ (ATR warmup before the 2014 clean
window per research/data_quality/DEEP_DATA_MANIFEST.md).

Writes USTEC.a_Daily_repaired.csv NEXT TO the original — the original is untouched.
Run: PYTHONUTF8=1 python research/ibs/repair_ustec_daily.py
"""
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
SRC = ROOT / "research" / "dukascopy" / "data" / "USTEC.a_Daily.csv"
PATCH_SRC = ROOT / "data" / "mt5_broker" / "USTEC.a_Daily.csv"
DST = ROOT / "research" / "dukascopy" / "data" / "USTEC.a_Daily_repaired.csv"

duk = pd.read_csv(SRC)
duk.columns = [c.strip("<>").upper() for c in duk.columns]
duk["dt"] = pd.to_datetime(duk["DATE"], format="%Y.%m.%d")

bb = pd.read_csv(PATCH_SRC, sep=None, engine="python")
bb.columns = [c.strip("<>").lower() for c in bb.columns]
if "date" in bb.columns:
    bb["dt"] = pd.to_datetime(bb["date"].astype(str).str.replace(".", "-", regex=False))
else:
    bb["dt"] = pd.to_datetime(bb["time"].astype(str).str[:10])
bb = bb.rename(columns={"tickvol": "tick_volume"})
if "tick_volume" not in bb.columns:
    bb["tick_volume"] = 0
print(f"patch source (MEX cache) D1: {len(bb)} bars, {bb.dt.min().date()}..{bb.dt.max().date()}")

# level check on overlap days
mrg = duk.merge(bb, on="dt", suffixes=("_dk", "_bb"))
mrg = mrg[mrg["dt"] >= "2022-01-01"]
ratio = mrg["CLOSE"] / mrg["close"]
print(f"overlap {len(mrg)} days: close ratio median {ratio.median():.5f} "
      f"(p5 {ratio.quantile(.05):.5f} / p95 {ratio.quantile(.95):.5f})")

# seam scale: ratio in the 20 days on each side of the hole
hole_lo, hole_hi = pd.Timestamp("2023-08-25"), pd.Timestamp("2023-11-10")
seam = mrg[((mrg.dt >= hole_lo - pd.Timedelta(days=35)) & (mrg.dt < hole_lo)) |
           ((mrg.dt > hole_hi) & (mrg.dt <= hole_hi + pd.Timedelta(days=35)))]
scale = float((seam["CLOSE"] / seam["close"]).median())
print(f"seam scale ({len(seam)} days around the hole): {scale:.5f}")

have = set(duk["dt"])
patch = bb[(bb["dt"] >= hole_lo) & (bb["dt"] <= hole_hi) & (~bb["dt"].isin(have))].copy()
if not len(patch):
    raise SystemExit("no patch bars found - BB history does not cover the hole")
rows = pd.DataFrame({
    "DATE": patch["dt"].dt.strftime("%Y.%m.%d"), "TIME": "00:00:00",
    "OPEN": (patch["open"] * scale).round(2), "HIGH": (patch["high"] * scale).round(2),
    "LOW": (patch["low"] * scale).round(2), "CLOSE": (patch["close"] * scale).round(2),
    "TICKVOL": patch["tick_volume"], "SPREAD": 0, "dt": patch["dt"],
})
print(f"patch: {len(rows)} bars {rows.dt.min().date()}..{rows.dt.max().date()} (scaled x{scale:.5f})")

out = pd.concat([duk, rows], ignore_index=True).sort_values("dt")
out = out[out["dt"] >= "2013-06-01"]          # drop synthetic 2011-13 (keep ATR warmup)
gaps = out["dt"].diff().dt.days.max()
print(f"repaired: {len(out)} rows {out.dt.min().date()}..{out.dt.max().date()}, "
      f"max day-gap now {gaps:.0f} calendar days")
out.drop(columns="dt").to_csv(DST, index=False)
print(f"wrote {DST.name} (original untouched)")
