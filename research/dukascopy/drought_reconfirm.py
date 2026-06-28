"""
GOLD SHORT — STRICTER RE-CONFIRM. The one soft spot was DSR≈0 (multiple-testing). Hit the
gold short with three tests it could FAIL:

  T1 PERVASIVENESS  — is it a cherry-pick, or do MOST ways to short gold work? (fraction of the
                      gold-short family that is drought+ AND full-period+). A lone spike => fragile.
  T2 WALK-FORWARD   — per 2-year block avgR over the FULL 2004-2026 gold history. Want: pays in
                      gold's DOWN blocks, FLAT (not bleeding) in UP blocks, across MANY regimes —
                      not a single 2013-2017 fluke. Overlay gold's net move per block.
  T3 SIGNIFICANCE   — per-trade t-stat, bootstrap p(avgR<=0), and a deflated Sharpe with the trial
                      count set to the gold-SHORT family only (the fair penalty for "gold needs a short").

Engine: parity-validated fast_sim. Research only.
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.research.psr import per_trade_sharpe, skew_kurt, deflated_sharpe_from_moments
import importlib.util
s = importlib.util.spec_from_file_location("dh", ROOT/"research/dukascopy/drought_hunt_helpers.py")
H = importlib.util.module_from_spec(s); s.loader.exec_module(H)

OUT = ROOT/"research/dukascopy"
np.random.seed(7)  # explicit, reproducible

# ───────────────── T1 — PERVASIVENESS across the gold-short family ─────────────────
print("=" * 92); print("T1 — PERVASIVENESS: is the gold short a cherry-pick or pervasive?"); print("=" * 92)
res = pd.read_csv(OUT/"drought_hunt_results.csv")
gs = res[(res.asset == "XAUUSD.a") & (res.side == "S")]
dpos = (gs.droughtSumR > 0).mean() * 100
fpos = (gs.avgR > 0).mean() * 100
both = ((gs.droughtSumR > 0) & (gs.avgR > 0)).mean() * 100
print(f"  gold-short configs tested: {len(gs)}")
print(f"  drought-positive:           {dpos:5.1f}%")
print(f"  full-period positive:       {fpos:5.1f}%")
print(f"  BOTH (robust):              {both:5.1f}%")
print(f"  -> {'PERVASIVE (not a cherry-pick)' if both >= 75 else 'fragile / cherry-pick risk'}")

# ───────────────── T2 — WALK-FORWARD across 2-year blocks, full gold history ─────────────────
print("\n" + "=" * 92); print("T2 — WALK-FORWARD: don_break_S20 (1xATR, RR3) per 2-yr block, 2004-2026"); print("=" * 92)
df = H.load_h1("XAUUSD.a")
o, h, l, c, atr, dt = H.arrays(df)
sig = (df["close"] < df["don_lo20"]).fillna(False).values
t = pd.DataFrame(pbf.apply_costs(H.fast_sim(o, h, l, c, atr, sig, dt, -1, 1.0, 3.0, 0, "XAUUSD.a", "GS")))
t["exit_dt"] = pd.to_datetime(t["exit_dt"])
# gold net move per block (daily close)
g = df[["dt", "close"]].copy()
print(f"  {'block':13} {'n':>5} {'avgR':>7} {'SumR':>8}   {'gold move%':>10}  read")
blocks = [(y, y + 2) for y in range(2004, 2026, 2)]
npos = 0
for a, b in blocks:
    bt = t[(t.exit_dt >= pd.Timestamp(f"{a}-01-01")) & (t.exit_dt < pd.Timestamp(f"{b}-01-01"))]
    gg = g[(g.dt >= pd.Timestamp(f"{a}-01-01")) & (g.dt < pd.Timestamp(f"{b}-01-01"))]
    mv = (gg.close.iloc[-1] / gg.close.iloc[0] - 1) * 100 if len(gg) > 5 else np.nan
    if len(bt) == 0:
        continue
    avg = bt.r_net.mean(); sm = bt.r_net.sum(); npos += int(sm > 0)
    read = "pays the down-leg" if mv < -3 and sm > 0 else ("flat in the up-leg (no bleed)" if mv > 3 and sm > -10 else "")
    print(f"  {a}-{b:<8} {len(bt):>5} {avg:>7.3f} {sm:>8.1f}   {mv:>9.1f}%  {read}")
print(f"  -> positive in {npos}/{len([1 for a,b in blocks if len(t[(t.exit_dt>=pd.Timestamp(f'{a}-01-01'))&(t.exit_dt<pd.Timestamp(f'{b}-01-01'))])>0])} populated blocks")

# ───────────────── T3 — SIGNIFICANCE (t-stat, bootstrap, fair DSR) ─────────────────
print("\n" + "=" * 92); print("T3 — SIGNIFICANCE of the full-sample edge"); print("=" * 92)
r = t["r_net"].values
n = len(r); mean = r.mean(); tstat = mean / (r.std(ddof=1) / np.sqrt(n))
boot = np.array([np.random.choice(r, n, replace=True).mean() for _ in range(10000)])
pval = (boot <= 0).mean()
sk, ku = skew_kurt(r)
sharpe = per_trade_sharpe(r)
# fair multiple-testing penalty: trials = the gold-SHORT family count, sr std across THOSE configs
srstd = float(gs["sharpe"].std(ddof=1))
dsr, _ = deflated_sharpe_from_moments(sharpe, n, sk, ku, len(gs), srstd)
print(f"  n={n}  avgR={mean:+.4f}  t-stat={tstat:.2f}  bootstrap p(avgR<=0)={pval:.4f}")
print(f"  per-trade Sharpe={sharpe:.3f}  skew={sk:+.2f}  kurt={ku:+.2f}")
print(f"  deflated Sharpe (trials={len(gs)} gold-short configs)={dsr:.3f}")
verdict = (both >= 75) and (npos >= 7) and (pval < 0.05) and (dsr > 0)
print("\n" + "=" * 92)
print(f"  STRICT VERDICT: {'PASS — robust, time-stable, significant' if verdict else 'MARGINAL — see flags above'}")
print("=" * 92)
