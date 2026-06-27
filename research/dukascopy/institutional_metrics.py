"""Compute the full institutional metric set from the Dukascopy deep backtest output.
Reuses portfolio_report_auto + psr (today's tooling). Prints everything for the report."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_report_auto as A
from src.research.psr import psr

OUT = ROOT / "research" / "dukascopy" / "output"
tr = pd.read_csv(OUT / "portfolio_trades.csv")
eq = pd.read_csv(OUT / "portfolio_equity.csv")
tr["entry_dt"] = pd.to_datetime(tr["entry_dt"]); tr["exit_dt"] = pd.to_datetime(tr["exit_dt"])
tr["y"] = tr["exit_dt"].dt.year

h = A.headline_metrics(tr, eq)
q = A.equity_quality(tr)
dd = A.drawdown_stats(eq)
print("== HEADLINE ==")
for k, v in {**h, **q, **dd}.items():
    print(f"  {k}: {v}")

print("\n== PER-YEAR (SumR, N, win%, PF, year-end cum R) ==")
cum = 0.0
for y, g in tr.groupby("y"):
    r = g["r_net"]; gp = r[r > 0].sum(); gl = abs(r[r < 0].sum())
    pf = gp / gl if gl else float("inf"); cum += r.sum()
    print(f"  {y}: N={len(r):5d} win={ (r>0).mean()*100:4.1f}%  SumR={r.sum():7.1f}  "
          f"PF={pf:4.2f}  cumR={cum:8.1f}")

print("\n== PER-SYMBOL ==")
for s, g in tr.groupby("symbol"):
    r = g["r_net"]; gp = r[r > 0].sum(); gl = abs(r[r < 0].sum())
    print(f"  {s:10} N={len(r):6d} win={(r>0).mean()*100:4.1f}%  avgR={r.mean():+.3f}  "
          f"SumR={r.sum():8.1f}  PF={gp/gl if gl else 0:4.2f}  span={g['entry_dt'].dt.year.min()}-{g['exit_dt'].dt.year.max()}")

print("\n== PER-MODULE ATTRIBUTION (with R2 / Kratio) ==")
attr = A.module_attribution(tr)
print(attr.to_string(index=False))

print("\n== DROUGHT / DRAWDOWN (R-space, cumulative r_net by exit) ==")
ro = tr.sort_values("exit_dt")
cumr = ro["r_net"].cumsum().values
peak = np.maximum.accumulate(cumr); ddr = cumr - peak
imin = int(np.argmin(ddr))
ipk = int(np.argmax(cumr[:imin + 1])) if imin > 0 else 0
print(f"  Max R-drawdown: {ddr.min():.1f}R")
print(f"  peak at {ro['exit_dt'].iloc[ipk].date()} (cumR {cumr[ipk]:.0f}) -> trough "
      f"{ro['exit_dt'].iloc[imin].date()} (cumR {cumr[imin]:.0f})")

print("\n== REGIME SPLIT (SumR, PF) ==")
for label, mask in [("pre-2013 (<2013)", tr.y < 2013),
                    ("DROUGHT 2013-2017", (tr.y >= 2013) & (tr.y <= 2017)),
                    ("modern 2018+ (IC era)", tr.y >= 2018)]:
    g = tr[mask]; r = g["r_net"]; gp = r[r > 0].sum(); gl = abs(r[r < 0].sum())
    print(f"  {label:24}: N={len(r):6d}  SumR={r.sum():8.1f}  avgR={r.mean():+.3f}  "
          f"PF={gp/gl if gl else 0:4.2f}  PSR(vs0)={psr(r.values):.3f}")
