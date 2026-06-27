"""
Final MT5 (forced-inputs) vs Python comparison, aligned per module by MAGIC.
Counts = IN deals per magic. Win% = sign of net money per (ea, position_id).
position_id resets each tester run, so we always key positions by (ea_name, position_id).
"""
import pandas as pd
from pathlib import Path

LIVE = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\Common\Files\strategy_trade_deal_costs_v2.csv")
GBP  = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\mt5_deal_log_gbpjpy_forced.csv")
PYBASE = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\python_baseline_per_module.csv")

MAGIC_TO_PY = {
 26230401: "EURUSD_FailedNR7_Short",
 # USTEC dropped from live 2026-06-27 (thin edge: PF 1.13, ~37% DD). Excluded from comparison.
 # 26230101: "USTEC_EMA20_Reclaim", 26230102: "USTEC_NR7_Short",
 26230201: "US500_PDL_Sweep", 26230202: "US500_NR7_Short",
 26230301: "XAUUSD_InsideBreakout", 26230302: "XAUUSD_EMA20_Reclaim",
 26062401: "AUDJPY_Long", 26062402: "AUDJPY_Short",
 26062201: "USDJPY_Long", 26062202: "USDJPY_Short",
 26062029: "BTC_EMA50_Long", 26062030: "BTC_Momentum_Long",
 26062031: "BTC_PDL_Sweep_Long", 26062032: "BTC_D1Bear_Short",
 26062033: "BTC_H4PDH2_Short(no-py)",
 26062501: "GBPJPY_Long",
}

frames = []
for p in [LIVE, GBP]:
    if p.exists():
        x = pd.read_csv(p, sep="\t")
        x.columns = [c.strip() for c in x.columns]
        x["__src"] = p.name
        frames.append(x)
d = pd.concat(frames, ignore_index=True)
for c in ["entry", "magic", "position_id", "profit", "commission", "swap", "fee"]:
    d[c] = pd.to_numeric(d[c], errors="coerce")
d["net"] = d[["profit", "commission", "swap", "fee"]].fillna(0).sum(axis=1)

# counts = IN deals per magic
ins = d[d["entry"] == 0]
cnt = ins.groupby("magic").size().rename("mt5_trades")

# win% via (src, ea, position_id) -> magic
key = ["__src", "ea_name", "position_id"]
posnet = d.groupby(key)["net"].sum().reset_index()
posnet["win"] = posnet["net"] > 0
inmap = ins[key + ["magic"]].drop_duplicates(key)
posnet = posnet.merge(inmap, on=key, how="left")
wr = posnet.groupby("magic")["win"].mean().rename("mt5_win")

m = pd.concat([cnt, wr], axis=1).reset_index()
m["module"] = m["magic"].map(MAGIC_TO_PY)
m["mt5_win"] = (m["mt5_win"] * 100).round(1)

py = pd.read_csv(PYBASE).rename(columns={"py_win_rate_pct": "py_win"})
out = m.merge(py[["module", "py_trades", "py_win"]], on="module", how="left")
out["cnt_delta%"] = ((out["mt5_trades"] - out["py_trades"]) / out["py_trades"] * 100).round(1)
out["win_delta"] = (out["mt5_win"] - out["py_win"]).round(1)
out = out.sort_values("module")

cols = ["module", "mt5_trades", "py_trades", "cnt_delta%", "mt5_win", "py_win", "win_delta"]
print(out[cols].to_string(index=False))
print()
matched = out[out["py_trades"].notna()]
print(f"Modules compared: {len(matched)}")
print(f"Median |count Δ%| : {matched['cnt_delta%'].abs().median():.1f}%")
print(f"Median |win Δ|    : {matched['win_delta'].abs().median():.1f} pts")
