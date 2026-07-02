"""Gate audit / cost-calibration: measured spread medians from BlackBull CSVs
vs the modeled SPREAD_PRICE (pbf) and SPREAD_CM1/SNAPSHOT (breakout_runner).

SPREAD column is in POINTS; convert with per-symbol point size.
ASCII-only output.
"""
import pandas as pd
from pathlib import Path

ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
D = ROOT / "data" / "mt5_broker_blackbull"

# file, symbol-label, point size, modeled spread (price units) in pbf SPREAD_PRICE
FILES = [
    ("XAUUSD.a_M15_bb.csv", "XAUUSD M15", 0.01, 0.19),
    ("XAUUSD_H1.csv",       "XAUUSD H1",  0.01, 0.19),
    ("BTCUSD.a_M15_bb.csv", "BTCUSD M15", 0.01, 12.05),
    ("EURUSD.a_M15_bb.csv", "EURUSD M15", 0.00001, 0.00003),
    ("USDJPY.a_M15_bb.csv", "USDJPY M15", 0.001, 0.002),
    ("GBPJPY.a_M15_bb.csv", "GBPJPY M15", 0.001, 0.009),
    ("WTI_M15_bb.csv",      "WTI/USOIL M15", 0.001, None),   # per-bar in engine; fallback 0.050
    ("US500_H1_bb.csv",     "US500 H1",   0.01, 0.41),
    ("SPX500_H1_bb.csv",    "SPX500 H1",  0.01, 0.41),
    ("JPN225_H1_bb.csv",    "JPN225 H1",  1.0, None),
    ("GER40_H1_bb.csv",     "GER40 H1",   0.01, None),
    ("UK100_H1_bb.csv",     "UK100 H1",   0.01, None),
]

def load(fn):
    df = pd.read_csv(D / fn)
    df.columns = [c.lower() for c in df.columns]
    if "dt" in df.columns:
        df["dt"] = pd.to_datetime(df["dt"])
    else:
        df["dt"] = pd.to_datetime(df["date"].astype(str) + " " + df["time"].astype(str),
                                  format="%Y.%m.%d %H:%M:%S")
    return df

rows = []
for fn, label, point, model in FILES:
    p = D / fn
    if not p.exists():
        continue
    df = load(fn)
    sp = df["spread"].astype(float) * point
    nz = sp[sp > 0]
    recent = df[df["dt"] >= "2026-01-01"]
    sp_recent = recent["spread"].astype(float) * point
    sp_recent = sp_recent[sp_recent > 0]
    def q(s, x):
        return float(s.quantile(x)) if len(s) else float("nan")
    rows.append({
        "symbol": label, "file": fn, "n_bars": len(df),
        "from": str(df["dt"].min())[:10], "to": str(df["dt"].max())[:10],
        "pct_zero": round(100.0 * (sp <= 0).mean(), 1),
        "median": q(nz, 0.5), "p75": q(nz, 0.75), "p90": q(nz, 0.90), "p99": q(nz, 0.99),
        "median_2026": q(sp_recent, 0.5), "p90_2026": q(sp_recent, 0.90),
        "n_2026": len(sp_recent),
        "modeled": model,
        "ratio_model_vs_med": (round(model / q(nz, 0.5), 2) if (model and len(nz)) else None),
    })

out = pd.DataFrame(rows)
pd.set_option("display.width", 250)
pd.set_option("display.float_format", lambda v: f"{v:.5f}")
print(out.to_string(index=False))
out.to_csv(ROOT / "research" / "gate_audit" / "cost_spread_medians.csv", index=False)
print("saved -> research/gate_audit/cost_spread_medians.csv")
