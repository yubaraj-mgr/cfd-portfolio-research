#!/usr/bin/env python
"""Refined event model: close-type exits stamped T booked before entries at T
(they happened on the bar ending at T); open-fill exits (time_stop, gap fill at
open = exit price == entry bar's open with stamp at a bar OPEN) booked after.
Detect open-fills as: exit_dt == dt_entry + bars_held hours (open stamp) vs
close exits == +1h. Engine stamps open-fills at bar open, close exits at +1h."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "research" / "breakout_runner" / "out"

df = pd.read_csv(OUT / "trades_PORTFOLIO_A_CM2_0.25pct.csv",
                 parse_dates=["dt_signal", "dt_entry", "dt_exit"])
df = df.sort_values("dt_exit").reset_index(drop=True)

# open-fill exits: exit_dt - dt_entry == bars_held hours exactly (stamped at the
# exit bar's OPEN); close exits are bars_held + 1 hours. (dt_entry is the entry
# bar's open for version A.)
hours = (df.dt_exit - df.dt_entry).dt.total_seconds() / 3600.0
is_openfill = hours == df.bars_held
print("open-fill exits:", int(is_openfill.sum()), " close exits:",
      int((~is_openfill).sum()))
print("open-fill reasons:", df.loc[is_openfill, "exit_reason"].value_counts().to_dict())

eq = 12000.0
events = []
for i, t in enumerate(df.itertuples()):
    prio_exit = 0 if not is_openfill.iloc[i] else 2   # close-exit 0, entry 1, open-fill 2
    events.append((t.dt_exit, prio_exit, "x", i))
    events.append((t.dt_entry, 1, "e", i))
events.sort(key=lambda z: (z[0], z[1]))
bad = []
for dt_, prio, kind, i in events:
    if kind == "x":
        eq += df.pnl_usd.iloc[i]
    else:
        if abs(eq - df.equity_at_entry.iloc[i]) > 1e-6:
            bad.append((str(dt_), df.symbol.iloc[i], round(eq, 4),
                        round(float(df.equity_at_entry.iloc[i]), 4)))
print(f"-> refined model: {len(bad)} equity_at_entry deviations")
for b in bad[:10]:
    print("   ", b)
