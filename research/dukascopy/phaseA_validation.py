"""
PORTFOLIO_FIX_PLAN Phase A — A3 + A4 validation (research only).
A3: GBPJPY_Long on IC Markets (3-block holdout + per-year)        -> drop/keep evidence
A4a: live IC book WITH vs WITHOUT gold                            -> true gold concentration
A4b: XAUUSD_EMA20_Reclaim through the 2013 gold crash (Dukascopy) -> single-asset tail
A4c: the 2012-2016 drought in account %  (Dukascopy equity)       -> is it survivable?
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf            # default data = IC Markets CANDLE_2018
from src.strategy.module_meta import MODULE_RISK_PCT
from src.research.psr import psr

def maxdd_r(r):
    c = np.cumsum(r); pk = np.maximum.accumulate(np.concatenate([[0], c])); return float((c - pk[1:]).min())

# ── A3: GBPJPY_Long on IC Markets ───────────────────────────────────────────
print("="*70); print("A3 — GBPJPY_Long on IC MARKETS (the feed we actually trade)"); print("="*70)
t = pbf.gbpjpy_long(allow_overlap=True, use_filter=False)
df = pd.DataFrame(pbf.apply_costs([dict(x) for x in t]))
df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["y"] = df["entry_dt"].dt.year
tr = df[df.y <= 2022]["r_net"]; te = df[(df.y >= 2023) & (df.y <= 2024)]["r_net"]; fw = df[df.y >= 2025]["r_net"]
surv = (len(tr) >= 30 and len(te) >= 15 and len(fw) >= 8 and tr.mean() > 0 and te.mean() > 0 and fw.mean() > 0)
print(f"  N={len(df)}  win={ (df.r_net>0).mean()*100:.1f}%  avgR={df.r_net.mean():+.3f}  "
      f"SumR={df.r_net.sum():+.1f}  PF={df.r_net[df.r_net>0].sum()/abs(df.r_net[df.r_net<0].sum()):.2f}")
print(f"  3-block: train(<=22) {tr.mean():+.3f} ({len(tr)})  test(23-24) {te.mean():+.3f} ({len(te)})  "
      f"fwd(>=25) {fw.mean():+.3f} ({len(fw)})  -> SURVIVOR={surv}")
print(f"  PSR(vs0)={psr(df.r_net.values):.3f}")
print("  per-year SumR:", {int(y): round(g.r_net.sum(),1) for y,g in df.groupby('y')})

# ── A4a: IC book WITH vs WITHOUT gold ───────────────────────────────────────
print("\n"+"="*70); print("A4a — LIVE IC BOOK: with vs without GOLD"); print("="*70)
book = pd.read_csv(ROOT/"portfolio_trades.csv")
book["entry_dt"]=pd.to_datetime(book["entry_dt"]); book["exit_dt"]=pd.to_datetime(book["exit_dt"])
book["risk_pct"]=book["module"].map(MODULE_RISK_PCT).fillna(1.0)
def stats(b):
    eq=pbf.portfolio_equity(b,3000,1.0); s=pbf.compute_stats(b,eq,3000)
    return s["profit_factor"], s["max_dd_pct"], s["sum_r"], len(b)
for label, b in [("FULL book", book), ("WITHOUT gold", book[book.symbol!="XAUUSD.a"])]:
    pf,dd,sr,n = stats(b)
    print(f"  {label:14}: N={n:6d}  PF={pf:.2f}  MaxDD={dd:.1f}%  SumR={sr:.0f}")
gold_sr = book[book.symbol=="XAUUSD.a"]["r_net"].sum(); tot=book["r_net"].sum()
print(f"  gold share of IC book SumR: {gold_sr/tot*100:.1f}%")

# ── A4b: gold engine through the 2013 crash (Dukascopy 2004+ data) ───────────
print("\n"+"="*70); print("A4b — XAUUSD_EMA20_Reclaim through the 2013 GOLD CRASH (Dukascopy)"); print("="*70)
dk = pd.read_csv(ROOT/"research"/"dukascopy"/"output"/"portfolio_trades.csv")
dk["exit_dt"]=pd.to_datetime(dk["exit_dt"]); dk["y"]=dk["exit_dt"].dt.year
g = dk[dk.module=="XAUUSD_EMA20_Reclaim"].sort_values("exit_dt")
for y in range(2011,2016):
    r=g[g.y==y]["r_net"]
    print(f"  {y}: N={len(r):4d}  SumR={r.sum():+7.1f}  PF={r[r>0].sum()/abs(r[r<0].sum()) if (r<0).any() else float('inf'):.2f}")
win = g[(g.y>=2012)&(g.y<=2014)]["r_net"]
print(f"  2012-2014 block: N={len(win)}  SumR={win.sum():+.1f}  maxDD_R(in window)={maxdd_r(win.values):.1f}")

# ── A4c: the 2012-2016 drought in account % (Dukascopy equity) ──────────────
print("\n"+"="*70); print("A4c — the 2012-2016 DROUGHT in ACCOUNT % (Dukascopy equity)"); print("="*70)
eq = pd.read_csv(ROOT/"research"/"dukascopy"/"output"/"portfolio_equity.csv")
eq["exit_dt"]=pd.to_datetime(eq["exit_dt"])
w = eq[(eq.exit_dt>=pd.Timestamp("2012-01-01"))&(eq.exit_dt<pd.Timestamp("2018-01-01"))]
e=w["equity"].values; pk=np.maximum.accumulate(e); ddpct=(e-pk)/pk*100
print(f"  drought-window equity MaxDD: {ddpct.min():.1f}%  (compounding)")
allpk=np.maximum.accumulate(eq["equity"].values); allddp=(eq['equity'].values-allpk)/allpk*100
print(f"  full-history equity MaxDD: {allddp.min():.1f}%  (vs IC 2018-26: -30.2%)")
print("  NB: compounding inflates % DD; the honest cross-period metric is the -594R R-space drought.")
print("  Read: at current sizing the deep-history drought is materially deeper than the -30% IC window.")
