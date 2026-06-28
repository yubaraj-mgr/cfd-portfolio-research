"""
DROUGHT AUTOPSY — before we de-risk, ask: could an ADDED strategy/asset have made
money in the 2013-2017 momentum drought instead?

Three questions, all from data we already have (Dukascopy 2000-2026):
  Q1  WHERE did the book bleed?         -> per-module & per-asset P&L in the drought
  Q2  did ANYTHING we run already pay?  -> positive modules/assets in the window
  Q3  what was each asset DOING?        -> drought-window net move, vol, trend-vs-chop
                                          (tells us what KIND of edge could fill the hole)
Research only. No live change. This decides whether an added diversifier is even
plausible, or whether the drought was genuinely edge-free for our assets.
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA = ROOT/"research"/"dukascopy"/"data"
OUT  = ROOT/"research"/"dukascopy"/"output"

D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")   # the drought window

# ── load book trades, slice the drought ─────────────────────────────────────
tr = pd.read_csv(OUT/"portfolio_trades.csv")
tr["exit_dt"] = pd.to_datetime(tr["exit_dt"])
dr = tr[(tr.exit_dt >= D0) & (tr.exit_dt < D1)].copy()
print(f"Drought window {D0.date()}..{D1.date()}: {len(dr):,} trades, total SumR {dr.r_net.sum():+.1f}")

def pf(r):
    g, b = r[r > 0].sum(), abs(r[r < 0].sum())
    return g / b if b else float("inf")

# ── Q1/Q2: per-MODULE drought P&L ───────────────────────────────────────────
print("\n" + "="*70); print("Q1/Q2 — PER-MODULE P&L IN THE DROUGHT (sorted worst->best)"); print("="*70)
g = dr.groupby("module")["r_net"].agg(["count", "sum", "mean"]).sort_values("sum")
for m, row in g.iterrows():
    flag = "  <- POSITIVE" if row["sum"] > 0 else ""
    print(f"  {m:30} N={int(row['count']):4d}  SumR={row['sum']:+7.1f}  avg={row['mean']:+.3f}{flag}")
pos = g[g["sum"] > 0]
print(f"\n  modules POSITIVE in the drought: {len(pos)}/{len(g)}  (SumR {pos['sum'].sum():+.1f})")

# ── per-ASSET drought P&L ───────────────────────────────────────────────────
print("\n" + "="*70); print("PER-ASSET P&L IN THE DROUGHT"); print("="*70)
ga = dr.groupby("symbol")["r_net"].agg(["count", "sum"]).sort_values("sum")
for s, row in ga.iterrows():
    print(f"  {s:12} N={int(row['count']):4d}  SumR={row['sum']:+7.1f}")

# ── per-YEAR within the drought (was it uniform or clustered?) ──────────────
print("\n" + "="*70); print("PER-YEAR within the drought"); print("="*70)
dr["y"] = dr.exit_dt.dt.year
for y, gy in dr.groupby("y"):
    print(f"  {y}: N={len(gy):4d}  SumR={gy.r_net.sum():+7.1f}  PF={pf(gy.r_net):.2f}")

# ── Q3: what was each ASSET actually DOING in the drought? ───────────────────
# net move (trend), realized vol, and efficiency ratio (|net change| / sum|daily change|):
#   ER -> 1 = clean trend (trend-following pays);  ER -> 0 = chop/range (mean-reversion pays)
print("\n" + "="*70); print("Q3 — ASSET REGIME IN THE DROUGHT (what KIND of edge fits)"); print("="*70)
print(f"  {'asset':12} {'net move%':>10} {'ann.vol%':>9} {'effic.ratio':>12}  regime")
syms = ["EURUSD.a","USDJPY.a","GBPJPY.a","AUDJPY.a","USDCHF.a","XAUUSD.a","US500.a","USTEC.a"]
for s in syms:
    fp = DATA/f"{s}_Daily.csv"
    if not fp.exists():
        continue
    d = pd.read_csv(fp)
    d["dt"] = pd.to_datetime(d["DATE"] + " " + d["TIME"], format="%Y.%m.%d %H:%M:%S")
    d = d[(d.dt >= D0) & (d.dt < D1)].sort_values("dt")
    if len(d) < 50:
        continue
    c = d["CLOSE"].values
    net = (c[-1] / c[0] - 1) * 100
    rets = np.diff(c) / c[:-1]
    vol = rets.std() * np.sqrt(252) * 100
    er = abs(c[-1] - c[0]) / np.abs(np.diff(c)).sum()      # Kaufman efficiency ratio
    regime = "TREND (TF pays)" if er > 0.30 else ("chop/RANGE (MR pays)" if er < 0.12 else "mixed")
    print(f"  {s:12} {net:+9.1f}% {vol:8.1f}% {er:11.3f}  {regime}")
print("\n  ER<0.12 = whippy range (our trend modules starve, a mean-reversion sleeve would eat).")
print("  ER>0.30 = there WAS a trend we failed to capture (wrong side / dormant filter).")
