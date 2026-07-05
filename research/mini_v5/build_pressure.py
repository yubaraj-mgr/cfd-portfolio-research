# -*- coding: utf-8 -*-
"""Assemble the DEEP MINI v5 book (TIER1 + k-pivot structure, 2000/2011-2026) and
render the PRESSURE dashboard via the reusable engine (tools/pressure_report.py).

This makes research/mini_v5/MINI_V5_PRESSURE.html reproducible from repo code (no
scratchpad). Run:
    PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python research/mini_v5/build_pressure.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT
from tools.pressure_report import build_report

# DEEP: point pbf at the Dukascopy deep data before building (matches mini_v5 run("DEEP"))
DEEP = ROOT / "research" / "dukascopy" / "data"
pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = DEEP

TIER1 = ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim", "USDJPY_Long", "US500_ORB_Long",
         "AUDJPY_Long", "EURUSD_MR_DipFade_Long"]
STRUCT = {
    "US500.a": [("US500_BOS_Long", 3, 2, 5.0), ("US500_CHOCH_Long", 3, 0, 5.0)],
    "GBPJPY.a": [("GBPJPY_CHOCH_Long", 8, 0, 5.0), ("GBPJPY_BOS_Long", 8, 2, 7.0)],
    "AUDJPY.a": [("AUDJPY_CHOCH_Long", 8, 0, 5.0)],
}
RISK_OVERRIDE = {"EURUSD_MR_DipFade_Long": 0.5}   # mini v5 weight (not the live 1.079)
NEW_RISK = 0.3                                     # structure modules
COLS = ["symbol", "module", "side", "entry_dt", "exit_dt", "entry_px", "stop_dist",
        "r_gross", "cost_r", "r_net", "reason", "hold_h", "risk_pct"]


def structure_trades(sym, specs):  # verbatim frozen mini_v5 k-pivot logic, keeps reason
    h = pbf.prep_h1(sym).reset_index(drop=True)
    hi_, lo_, cl = h["high"].values, h["low"].values, h["close"].values
    n = len(h); out = []
    for k in sorted({k for _, k, _, _ in specs}):
        is_ph = np.zeros(n, bool); is_pl = np.zeros(n, bool)
        for i in range(k, n - k):
            w_hi = hi_[i - k:i + k + 1]; w_lo = lo_[i - k:i + k + 1]
            if hi_[i] == w_hi.max() and (w_hi == hi_[i]).sum() == 1: is_ph[i] = True
            if lo_[i] == w_lo.min() and (w_lo == lo_[i]).sum() == 1: is_pl[i] = True
        last_sh = np.full(n, np.nan); last_sl = np.full(n, np.nan); state = np.full(n, np.nan)
        sh, sl = [], []
        for j in range(n):
            i = j - k
            if i >= 0:
                if is_ph[i]: sh.append(hi_[i])
                if is_pl[i]: sl.append(lo_[i])
            if sh: last_sh[j] = sh[-1]
            if sl: last_sl[j] = sl[-1]
            if len(sh) >= 2 and len(sl) >= 2:
                state[j] = int(sh[-1] > sh[-2]) + int(sl[-1] > sl[-2])
        hh = h.copy(); hh["sl_"] = last_sl
        above = cl > last_sh; cross_up = above & ~np.roll(above, 1)

        def stop_fn(r):
            dd = float(r["close"]) - float(r["sl_"])
            return max(dd, float(r["atr14"])) if not np.isnan(dd) else np.nan
        for name, kk, want, rr in specs:
            if kk != k: continue
            sig = pd.Series((state == want) & cross_up, index=hh.index).fillna(False)
            out.extend(pbf.apply_costs(pbf.sim(hh, sig, +1, stop_fn, rr, 0, sym, name,
                                               allow_overlap=False)))
    d = pd.DataFrame(out); return d[pd.notna(d["r_net"])]


def assemble():
    book = pd.read_csv(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv")
    book = book[book.module.isin(TIER1)].copy()
    book["risk_pct"] = book["module"].map({**MODULE_RISK_PCT, **RISK_OVERRIDE}).fillna(1.0)
    parts = [book[COLS]]
    for s, sp in STRUCT.items():
        st = structure_trades(s, sp).copy()
        st["risk_pct"] = NEW_RISK
        parts.append(st[COLS])
    return pd.concat(parts, ignore_index=True)


if __name__ == "__main__":
    d = assemble()
    out = ROOT / "research" / "mini_v5" / "MINI_V5_PRESSURE.html"
    build_report(d, out, subtitle="MINI v5 replay")
