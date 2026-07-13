# -*- coding: utf-8 -*-
"""PRE-REGISTERED cheap gate for the FX-value thread (deep-research candidate #1).

Data: AQR 'Value and Momentum Everywhere: Factors, Monthly' (VALLS_VME_FX = currency
value rank factor, gross hypothetical, monthly, 1979/80-2026-03), downloaded 2026-07-12
from aqr.com direct media URL with user approval. Book = frozen mini-v5 deep reference
(research/stop_audit/ref_mini_v5_deep_trades.csv, risk-weighted monthly R).

KILL LINES (registered BEFORE any number below was computed):
  GATE A (drought payer): FX VAL cumulative return over 2013-01..2017-12 must be > 0.
  GATE B (complement):    corr(FX VAL monthly, book monthly weighted R) must be < 0
                          over the full common sample.
  BOTH pass -> proceed to a pre-registered G10-only sim (next study, own prereg).
  EITHER fails -> FX-value thread CLOSED for this book; receipt here; no sim, no
  re-litigation (the standalone modern record is already net-negative per Fan 2025 —
  the ONLY case was the drought-complement story, and these two numbers ARE that story).

INFO (reported, not gated): per-year VAL table, post-2011 and 2018-26 stats, drought-
window corr, conditional corr in the book's worst-decile months, VAL vs our own carry
sleeve overlap caveat.

Run: PYTHONUTF8=1 python research/fx_value/aqr_gate.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")

# ---- AQR FX value factor ----
raw = pd.read_excel(ROOT / "research/fx_value/data/VME_Factors_Monthly.xlsx",
                    sheet_name="VME Factors", header=21)
raw = raw.rename(columns={"DATE": "date"})
raw["date"] = pd.to_datetime(raw["date"])
val = raw.set_index("date")["VALLS_VME_FX"].astype(float).dropna()
mom = raw.set_index("date")["MOMLS_VME_FX"].astype(float).dropna()
print(f"AQR FX VAL: {val.index.min():%Y-%m} .. {val.index.max():%Y-%m}  n={len(val)}")

# ---- book monthly weighted R (frozen mini-v5 deep reference) ----
ref = pd.read_csv(ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv",
                  parse_dates=["entry_dt", "exit_dt"])
book = (ref.r_net * ref.risk_pct).groupby(ref.exit_dt.dt.to_period("M")).sum()
book.index = book.index.to_timestamp("M")
valm = val.copy()
valm.index = valm.index.to_period("M").to_timestamp("M")
momm = mom.copy()
momm.index = momm.index.to_period("M").to_timestamp("M")
common = book.index.intersection(valm.index)
b, v = book.reindex(common), valm.reindex(common)
print(f"common sample vs book: {common.min():%Y-%m} .. {common.max():%Y-%m}  n={len(common)}")

# ---- GATE A: drought window ----
dr = valm[(valm.index >= "2013-01-01") & (valm.index <= "2017-12-31")]
dr_cum = float((1 + dr).prod() - 1)
gate_a = dr_cum > 0
print("=" * 78)
print(f"GATE A drought 2013-17: cumulative {dr_cum * 100:+.2f}%  "
      f"(sum {dr.sum() * 100:+.2f}%, n={len(dr)})  -> {'PASS' if gate_a else 'FAIL'}")
yr = valm.groupby(valm.index.year).apply(lambda x: (1 + x).prod() - 1)
print("per-year VAL %: " + "  ".join(f"{y}:{r * 100:+.1f}" for y, r in yr.items() if y >= 2010))

# ---- GATE B: correlation vs OUR book ----
corr_full = float(np.corrcoef(b.values, v.values)[0, 1])
gate_b = corr_full < 0
print(f"GATE B corr(VAL, book) full common sample: {corr_full:+.3f}  "
      f"-> {'PASS' if gate_b else 'FAIL'}")

# ---- INFO ----
mask_dr = (common >= "2013-01-01") & (common <= "2017-12-31")
if mask_dr.sum() > 12:
    print(f"INFO corr in drought window: {np.corrcoef(b[mask_dr], v[mask_dr])[0, 1]:+.3f}  (n={mask_dr.sum()})")
worst = b <= b.quantile(0.10)
print(f"INFO corr in book's worst-decile months: "
      f"{np.corrcoef(b[worst], v[worst])[0, 1]:+.3f}  | VAL avg in those months: "
      f"{v[worst].mean() * 100:+.2f}%/mo (n={worst.sum()})")
for tag, a0, a1 in (("full 1980-2026", None, None), ("post-2011", "2012-01-01", None),
                    ("2018-2026", "2018-01-01", None)):
    s = valm if a0 is None else valm[valm.index >= a0]
    sr = s.mean() / s.std() * np.sqrt(12)
    print(f"INFO VAL {tag}: ann.ret {s.mean() * 12 * 100:+.2f}%  Sharpe {sr:+.2f}  (gross)")
print(f"INFO corr(VAL, AQR FX MOM) full: "
      f"{np.corrcoef(valm.reindex(momm.index).dropna(), momm.reindex(valm.index).dropna())[0, 1]:+.3f} "
      f"(the published-style number, for reference)")

print("=" * 78)
if gate_a and gate_b:
    print("VERDICT: BOTH GATES PASS -> pre-register the G10-only sim (next study).")
else:
    print("VERDICT: GATE FAIL -> FX-value thread CLOSED for this book (receipt above; "
          "standalone modern record already net-negative per Fan 2025).")
