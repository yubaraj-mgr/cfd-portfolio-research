"""Gate audit / cost-calibration part 2 (READ-ONLY):
1. Current broker swap specs for the FULL live universe -> implied nightly
   fraction-of-price -> ratio vs SWAP_FRAC_NIGHT model.
2. Nights held for the closed EURUSD position (swap +3.03) via its IN deal.
ASCII-only.
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

import MetaTrader5 as mt5
import pandas as pd

ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")

MODEL = {  # (long, short) frac of price per calendar night, signed
    "EURUSD": (-6.399e-05, +1.578e-05),
    "USDCHF": (+5.794e-05, -1.393e-04),
    "USDJPY": (+3.809e-05, -1.031e-04),
    "AUDJPY": (+4.805e-05, -1.191e-04),
    "GBPJPY": (+3.346e-05, -1.041e-04),
    "XAUUSD": (-1.572e-04, +6.074e-05),
    "US500":  (-8.243e-06, +1.574e-06),
    "NAS100": (-2.080e-04, +3.971e-05),
    "BTCUSD": (-2.515e-04, -1.078e-04),
    "WTI":    (-3.581e-05, -7.073e-05),
}

if not mt5.initialize():
    print("init failed", mt5.last_error()); sys.exit(1)

rows = []
for sym, (ml, ms) in MODEL.items():
    si = mt5.symbol_info(sym)
    if si is None:
        mt5.symbol_select(sym, True)
        si = mt5.symbol_info(sym)
    if si is None:
        rows.append({"symbol": sym, "note": "not found"}); continue
    tick = mt5.symbol_info_tick(sym)
    mid = 0.5 * (tick.bid + tick.ask) if tick and tick.bid > 0 else si.bid
    mode = si.swap_mode
    def frac(sw):
        if mode == 1:      # points
            return sw * si.point / mid if mid else float("nan")
        if mode in (5, 6):  # annual interest pct (current/open price), 360-day
            return sw / 100.0 / 360.0
        if mode == 4:      # deposit currency per lot per night
            return sw / (si.trade_contract_size * mid) if mid else float("nan")
        return float("nan")
    fl, fs = frac(si.swap_long), frac(si.swap_short)
    rows.append({
        "symbol": sym, "mode": mode, "swap_long_raw": si.swap_long,
        "swap_short_raw": si.swap_short, "mid": mid,
        "frac_long_now": fl, "frac_short_now": fs,
        "model_long": ml, "model_short": ms,
        "ratio_long": (fl / ml if ml else float("nan")),
        "ratio_short": (fs / ms if ms else float("nan")),
        "pct_yr_long_now": fl * 365 * 100 if fl == fl else None,
        "pct_yr_long_model": ml * 365 * 100,
    })
df = pd.DataFrame(rows)
pd.set_option("display.width", 260)
pd.set_option("display.float_format", lambda v: f"{v:.6g}")
print(df.to_string(index=False))
df.to_csv(ROOT / "research" / "gate_audit" / "swap_spec_vs_model.csv", index=False)

# EURUSD closed position: find its IN deal for nights held
deals = mt5.history_deals_get(position=161749890)
if deals:
    for d in deals:
        print("pos 161749890 deal:", datetime.fromtimestamp(d.time, tz=timezone.utc),
              "entry", d.entry, "type", d.type, "vol", d.volume, "price", d.price,
              "swap", d.swap, "profit", d.profit)
mt5.shutdown()
print("done (read-only)")
