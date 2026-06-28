"""
liquidity_ceiling.py — derive the compounding ceiling FROM THE BROKER, not a guess.
Uses IC Markets' real per-symbol vol_max (max lots/order) + tick value + tick size
(extracted from MT5, saved in reports/broker_specs/ic_markets_au_demo_specs.csv) to
cap EACH trade's position at the broker's hard limit:

    loss_per_lot   = (stop_dist / tick_size) * tick_value      # $ lost per lot at the stop
    max_risk_$     = vol_max * loss_per_lot                     # broker hard cap per order
    risk_$(trade)  = min(equity*risk%/100 , max_risk_$)         # capped sizing
    pnl            = risk_$ * r_net

This is the broker's HARD ceiling (vol_max per order). The real LIQUIDITY/slippage
ceiling is softer and lower — vol_max is set high so it rarely binds for retail.
"""
import sys, pathlib
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.strategy.module_meta import MODULE_RISK_PCT

START, RISK_X = 12_000.0, 0.5

# ── load broker specs ────────────────────────────────────────────────────────
spec = pd.read_csv(ROOT / "reports/broker_specs/ic_markets_au_demo_specs.csv", skiprows=1)
spec = spec[spec["vol_min"] != "NOT_AVAILABLE"].copy()
for c in ["vol_max", "tick_value", "tick_size"]:
    spec[c] = pd.to_numeric(spec[c], errors="coerce")
S = {r["symbol"]: r for _, r in spec.iterrows()}


def lookup(sym):
    for key in (sym, sym.replace(".a", ""), sym.replace(".a", "") + ".a", sym + ".a"):
        if key in S:
            return S[key]
    return None


# ── load trades, compute per-trade broker-hard risk-$ cap ────────────────────
t = pd.read_csv(ROOT / "portfolio_trades.csv")
t["entry_dt"] = pd.to_datetime(t["entry_dt"]); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
t["risk_pct"] = t["module"].map(MODULE_RISK_PCT).fillna(1.0) * RISK_X

maxrisk = np.full(len(t), np.inf)
miss = set()
for i, row in t.iterrows():
    sp = lookup(row["symbol"])
    if sp is None or not np.isfinite(row["stop_dist"]) or sp["tick_size"] <= 0:
        miss.add(row["symbol"]); continue
    loss_per_lot = (row["stop_dist"] / sp["tick_size"]) * sp["tick_value"]
    maxrisk[i] = sp["vol_max"] * loss_per_lot
t["max_risk_usd"] = maxrisk
if miss:
    print("  (no spec / stop for:", miss, "-> uncapped)")


# ── event-loop equity with the per-trade broker cap ──────────────────────────
def sim(capped: bool):
    ev = []
    for i, r in t.reset_index(drop=True).iterrows():
        ev.append((r["entry_dt"], 0, "E", i)); ev.append((r["exit_dt"], 1, "X", i))
    ev.sort(key=lambda x: (x[0], x[1]))
    eq = START; ent = {}; curve = []; first_bind = None
    rec = t.reset_index(drop=True)
    for dt, _, k, i in ev:
        if k == "E":
            ent[i] = eq
        else:
            e0 = ent.pop(i, eq); row = rec.loc[i]
            desired = e0 * row["risk_pct"] / 100.0
            risk_usd = min(desired, row["max_risk_usd"]) if capped else desired
            if capped and risk_usd < desired - 1e-9 and first_bind is None:
                first_bind = (dt, e0)
            eq += risk_usd * (row["r_net"] if pd.notna(row["r_net"]) else 0.0)
            curve.append(eq)
    c = np.array(curve); peak = np.maximum.accumulate(np.concatenate([[START], c]))
    dd = ((c - peak[1:]) / peak[1:] * 100).min()
    return eq, dd, first_bind


fe_u, dd_u, _ = sim(False)
fe_c, dd_c, fb = sim(True)
print("=" * 80)
print(f"BROKER-HARD COMPOUNDING CEILING — IC vol_max, ${START:,.0f} @ {RISK_X}x risk")
print("=" * 80)
print(f"  uncapped (fantasy)      : ${fe_u:,.0f}   maxDD {dd_u:.1f}%")
print(f"  capped at IC vol_max    : ${fe_c:,.0f}   maxDD {dd_c:.1f}%")
if fb:
    print(f"  broker cap first bites  : {pd.to_datetime(fb[0]).date()} at ~${fb[1]:,.0f} equity")
print("-" * 80)
print("  Per-symbol broker hard cap (risk-$ per order at a TYPICAL stop):")
print(f"    {'symbol':10}{'vol_max':>9}{'median stop':>13}{'$/lot':>10}{'max risk $/trade':>18}")
for sym in t["symbol"].unique():
    sub = t[t["symbol"] == sym]; sp = lookup(sym)
    if sp is None:
        continue
    ms = sub["stop_dist"].median(); lpl = (ms / sp["tick_size"]) * sp["tick_value"]
    print(f"    {sym:10}{sp['vol_max']:>9.0f}{ms:>13.2f}{lpl:>10.0f}{sp['vol_max']*lpl:>18,.0f}")
print("=" * 80)
print("  NOTE: this is the broker's HARD per-order max. Real liquidity/slippage")
print("  bites earlier — treat this as the ceiling's UPPER bound, not the target.")
