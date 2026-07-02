#!/usr/bin/env python
"""Confirm the 5 equity_at_entry deviations are the documented same-instant rule:
entries at a timestamp are sized/judged BEFORE that bar's exits are booked."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "research" / "breakout_runner" / "out"

df = pd.read_csv(OUT / "trades_PORTFOLIO_A_CM2_0.25pct.csv",
                 parse_dates=["dt_signal", "dt_entry", "dt_exit"])
df = df.sort_values("dt_exit").reset_index(drop=True)

for order_name, entry_first in (("exits-first", False), ("entries-first", True)):
    eq = 12000.0
    events = sorted(
        [(t.dt_exit, "x", i) for i, t in enumerate(df.itertuples())] +
        [(t.dt_entry, "e", i) for i, t in enumerate(df.itertuples())],
        key=lambda z: (z[0], (1 if z[1] == "x" else 0) if entry_first
                       else (0 if z[1] == "x" else 1)))
    bad = []
    for dt_, kind, i in events:
        if kind == "x":
            eq += df.pnl_usd.iloc[i]
        else:
            if abs(eq - df.equity_at_entry.iloc[i]) > 1e-6:
                bad.append((str(dt_), df.symbol.iloc[i],
                            round(eq, 4), round(df.equity_at_entry.iloc[i], 4)))
    print(f"-> {order_name}: {len(bad)} equity_at_entry deviations")
    for b in bad[:10]:
        print("   ", b)
