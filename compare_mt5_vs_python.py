"""
Compare MT5 Strategy-Tester trades (from TradeCostLogger deal CSV) against the
Python portfolio backtest baseline (python_baseline_per_module.csv).

MT5 deal log: Common\\Files\\strategy_trade_deal_costs_v2.csv (TAB-delimited).
  - one row per DEAL. entry==0 = position OPEN (IN), entry==1 = CLOSE (OUT).
  - trade count  = number of IN deals.
  - win/loss     = sign of net money (profit+commission+swap+fee) summed per position_id.
Logic parity = trade COUNT and WIN% should land close to Python (both are
risk-independent — risk only scales lot size, not which trades fire).
"""
import pandas as pd
from pathlib import Path

DEAL = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\Common\Files\strategy_trade_deal_costs_v2.csv")
PYBASE = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\python_baseline_per_module.csv")

d = pd.read_csv(DEAL, sep="\t")
d.columns = [c.strip() for c in d.columns]
for c in ["entry", "type", "magic", "position_id"]:
    d[c] = pd.to_numeric(d[c], errors="coerce")
for c in ["profit", "commission", "swap", "fee"]:
    d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)

# ---- per-position rollup ----
ins = d[d["entry"] == 0].copy()                      # opening deals
rows = []
for pid, grp in d.groupby("position_id"):
    net = (grp["profit"] + grp["commission"] + grp["swap"] + grp["fee"]).sum()
    open_row = grp[grp["entry"] == 0]
    if open_row.empty:
        continue
    o = open_row.iloc[0]
    rows.append(dict(ea=o["ea_name"], comment=str(o["trade_comment"]).strip(),
                     magic=int(o["magic"]) if pd.notna(o["magic"]) else 0,
                     net=net, win=net > 0))
pos = pd.DataFrame(rows)

print("=" * 78)
print("MT5  —  PER-EA TOTALS")
print("=" * 78)
ea = pos.groupby("ea").agg(mt5_trades=("net", "size"), mt5_win=("win", "mean")).reset_index()
ea["mt5_win"] = (ea["mt5_win"] * 100).round(1)
print(ea.to_string(index=False))

print()
print("=" * 78)
print("MT5  —  PER-MODULE (by entry comment + magic)")
print("=" * 78)
mod = pos.groupby(["ea", "magic", "comment"]).agg(mt5_trades=("net", "size"),
                                                  mt5_win=("win", "mean")).reset_index()
mod["mt5_win"] = (mod["mt5_win"] * 100).round(1)
print(mod.to_string(index=False))

print()
print("=" * 78)
print("PYTHON BASELINE  —  per module")
print("=" * 78)
py = pd.read_csv(PYBASE)
print(py[["module", "py_trades", "py_win_rate_pct"]].to_string(index=False))

print()
print("MT5 total round-trip trades:", len(pos))
print("Python total trades        :", int(py["py_trades"].sum()))
