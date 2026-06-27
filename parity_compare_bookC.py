"""Compare MT5 tester trade counts + win rates to Python for the Book-C changes."""
import pandas as pd
from pathlib import Path

CSV = Path(r"C:\Users\yubar\AppData\Local\Temp\claude"
           r"\C--Users-yubar-Documents-Codex-2026-06-20-files-mentioned-by-the-user-new"
           r"\b5deec8a-cf6a-4829-90dd-2e8cd65a1eff\scratchpad\parity_tester_costs.csv")

MAGIC = {26230301: "XAUUSD_InsideBreakout", 26230302: "XAUUSD_EMA20_Reclaim",
         26230101: "USTEC_D1EMA50_Reclaim", 26230102: "USTEC_NR7_Short"}
# Python source-of-truth (portfolio_backtest_full.py, Book C): (trades, win_rate%)
PY = {"XAUUSD_InsideBreakout": (484, 28.7), "XAUUSD_EMA20_Reclaim": (3952, 16.7),
      "USTEC_D1EMA50_Reclaim": (2248, 19.0), "USTEC_NR7_Short": (959, 17.8)}

d = pd.read_csv(CSV, sep="\t")
d.columns = [c.strip() for c in d.columns]
for c in ["entry", "magic", "position_id", "profit", "commission", "fee", "swap"]:
    d[c] = pd.to_numeric(d[c], errors="coerce")
d["net"] = d[["profit", "commission", "fee", "swap"]].fillna(0).sum(axis=1)

ins = d[d["entry"] == 0]
cnt = ins.groupby("magic").size()

# win% per module: net per (ea_name, position_id) -> map to magic via the IN deal
key = ["ea_name", "position_id"]
posnet = d.groupby(key)["net"].sum().reset_index()
posnet["win"] = posnet["net"] > 0
inmap = ins[key + ["magic"]].drop_duplicates(key)
posnet = posnet.merge(inmap, on=key, how="left")
wr = posnet.groupby("magic")["win"].mean() * 100

print("=" * 92)
print("  BOOK C — MT5 EA  vs  PYTHON  parity (headless tester, open-prices, 2018-2026)")
print("=" * 92)
print(f"{'Module':<26}{'MT5 N':>8}{'PY N':>8}{'Δcount':>9}{'Δ%':>8}   {'MT5 WR%':>8}{'PY WR%':>8}{'Δwr':>7}")
print("-" * 92)
for mg, mod in MAGIC.items():
    mt5_n = int(cnt.get(mg, 0)); mt5_wr = float(wr.get(mg, 0))
    py_n, py_wr = PY[mod]
    dc = mt5_n - py_n; dpct = dc / py_n * 100
    print(f"{mod:<26}{mt5_n:>8}{py_n:>8}{dc:>+9}{dpct:>+7.1f}%   {mt5_wr:>8.1f}{py_wr:>8.1f}{mt5_wr-py_wr:>+7.1f}")
print("-" * 92)
print("Δcount within a few % and Δwr within ~1pt = faithful translation (entry-fill/EMA-seed diffs expected).")
