"""Gate audit / self-consistency: run the book's OWN live modules through today's
gauntlet as if they were new candidates.

Data: honest deep ledger research/dukascopy/output/portfolio_trades.csv (26yr,
post honesty re-cost 2026-07-02: entry-bar exits, gap fills at open, scale-free swap).

Gates applied per module:
  GE  2x cost stress ......... r2x = r_gross - 2*cost_r ; pass if sum > 0
                               (pessimistic: doubles spread AND swap, the gate
                               formally doubles spread only)
  GF  3-block every-block .... canonical desk split train<=2022 / 2023-24 / fwd>=2025,
                               pass = sumR > 0 in ALL blocks (min n 30/15/8);
                               PLUS equal-thirds contiguous split of the module's own span
  GK  G2 drought ............. 2013-01..2017-12 sum r_net > 0 at 1x (and report 2x)
      G3 modern .............. 2018+ sum r_net >= 0
  GH  DSR-style thin sample .. PSR (desk's own src/research/psr.py), threshold 0.95

Base-rate study: per-calendar-year P&L per module -> how often does a KNOWN-good
module (positive lifetime sumR) lose a year / lose >=1 block across ALL possible
contiguous tri-splits of its year list.

Outputs (research/gate_audit/): self_consistency_modules.csv, self_consistency_blockbase.csv
ASCII-only prints.
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.research.psr import psr, per_trade_sharpe  # noqa: E402

LEDGER = ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv"
OUT = ROOT / "research" / "gate_audit"

df = pd.read_csv(LEDGER, parse_dates=["entry_dt", "exit_dt"])
df["year"] = df["entry_dt"].dt.year

# Decompose cost_r into trading (spread+commission) vs swap, using pbf's own model
# (the deep runner imports pbf.main() directly, so these constants ARE the ledger's).
import portfolio_backtest_full as pbf  # noqa: E402
df["trade_cost_r"] = [
    pbf.cost_in_r(s, sd) if sd > 0 else 0.0
    for s, sd in zip(df["symbol"], df["stop_dist"])
]
df["swap_r"] = df["cost_r"] - df["trade_cost_r"]

# FORMAL gate: 2x/3x the SPREAD (trading cost), swap unchanged
df["r_2x"] = df["r_gross"] - 2.0 * df["trade_cost_r"] - df["swap_r"]
df["r_3x"] = df["r_gross"] - 3.0 * df["trade_cost_r"] - df["swap_r"]
# HARSH variant: double everything incl. swap (what a lazy stress would do)
df["r_2x_all"] = df["r_gross"] - 2.0 * df["cost_r"]

D_START, D_END = "2013-01-01", "2017-12-31"

rows = []
year_rows = []
for mod, g in df.groupby("module"):
    g = g.sort_values("entry_dt")
    n = len(g)
    sum1, avg1 = g.r_net.sum(), g.r_net.mean()
    pf = g.r_net[g.r_net > 0].sum() / max(1e-9, -g.r_net[g.r_net <= 0].sum())
    sum2 = g.r_2x.sum()
    sum3 = g.r_3x.sum()
    sum2_all = g.r_2x_all.sum()

    # canonical desk blocks
    b1 = g[g.entry_dt <= "2022-12-31"]
    b2 = g[(g.entry_dt > "2022-12-31") & (g.entry_dt <= "2024-12-31")]
    b3 = g[g.entry_dt > "2024-12-31"]
    blocks = [(b1, 30), (b2, 15), (b3, 8)]
    blk_sums = [b.r_net.sum() for b, _ in blocks]
    blk_ns = [len(b) for b, _ in blocks]
    n_ok = all(len(b) >= m for b, m in blocks)
    every_block = all(s > 0 for s in blk_sums)

    # equal-thirds contiguous split of the module's own span (by time)
    t0, t1 = g.entry_dt.iloc[0], g.entry_dt.iloc[-1]
    cut1 = t0 + (t1 - t0) / 3
    cut2 = t0 + 2 * (t1 - t0) / 3
    e1 = g[g.entry_dt <= cut1].r_net.sum()
    e2 = g[(g.entry_dt > cut1) & (g.entry_dt <= cut2)].r_net.sum()
    e3 = g[g.entry_dt > cut2].r_net.sum()
    thirds_pass = (e1 > 0) and (e2 > 0) and (e3 > 0)

    # drought G2 / modern G3
    dr = g[(g.entry_dt >= D_START) & (g.entry_dt <= D_END)]
    g2_1x = dr.r_net.sum()
    g2_2x = dr.r_2x.sum()
    g2_n = len(dr)
    covers_drought = (t0 <= pd.Timestamp(D_START)) and (t1 >= pd.Timestamp(D_END))
    modern = g[g.entry_dt >= "2018-01-01"]
    g3_1x = modern.r_net.sum()

    # thin-sample PSR (desk unit: per-trade r_net)
    p = psr(g.r_net.values)
    sr = per_trade_sharpe(g.r_net.values)

    # yearly P&L for base-rate study
    ys = g.groupby("year").r_net.agg(["sum", "size"])
    for y, r in ys.iterrows():
        year_rows.append(dict(module=mod, year=y, sumR=r["sum"], n=r["size"]))

    rows.append(dict(
        module=mod, n=n, sumR=round(sum1, 1), avgR=round(avg1, 3), PF=round(pf, 2),
        span=f"{t0.date()}..{t1.date()}",
        sum_2x=round(sum2, 1), pass_2x=sum2 > 0,
        sum_3x=round(sum3, 1), pass_3x=sum3 > 0,
        sum_2x_all=round(sum2_all, 1), pass_2x_all=sum2_all > 0,
        blk_train=round(blk_sums[0], 1), blk_test=round(blk_sums[1], 1),
        blk_fwd=round(blk_sums[2], 1),
        blk_n=f"{blk_ns[0]}/{blk_ns[1]}/{blk_ns[2]}", blk_minn_ok=n_ok,
        pass_everyblock=every_block,
        thirds=f"{e1:.0f}/{e2:.0f}/{e3:.0f}", pass_thirds=thirds_pass,
        covers_drought=covers_drought,
        g2_n=g2_n, g2_1x=round(g2_1x, 1), g2_2x=round(g2_2x, 1),
        pass_g2=(g2_1x > 0) if covers_drought else None,
        g3_modern=round(g3_1x, 1), pass_g3=g3_1x >= 0,
        sharpe=round(sr, 4), PSR=round(p, 4), pass_psr95=p >= 0.95,
    ))

res = pd.DataFrame(rows).sort_values("sumR", ascending=False)
res.to_csv(OUT / "self_consistency_modules.csv", index=False)

yr = pd.DataFrame(year_rows)
yr.to_csv(OUT / "self_consistency_years.csv", index=False)

pd.set_option("display.width", 250)
print("== PER-MODULE GATE TABLE (honest deep ledger, 26yr) ==")
cols = ["module", "n", "sumR", "avgR", "PF", "sum_2x", "pass_2x", "sum_3x",
        "pass_3x", "sum_2x_all",
        "blk_train", "blk_test", "blk_fwd", "blk_n", "blk_minn_ok",
        "pass_everyblock", "pass_thirds",
        "g2_1x", "g2_2x", "pass_g2", "g3_modern", "pass_g3",
        "PSR", "pass_psr95"]
print(res[cols].to_string(index=False))

# ---- summary of gate failures among PROFITABLE live modules ----
good = res[res.sumR > 0]
print()
print(f"Profitable live modules (lifetime sumR>0): {len(good)}/{len(res)}")
for gate in ["pass_2x", "pass_everyblock", "pass_thirds", "pass_g3", "pass_psr95"]:
    fails = good[~good[gate].astype(bool)]["module"].tolist()
    print(f"  FAIL {gate}: {len(fails)}/{len(good)} -> {fails}")
# fair every-block comparison: only modules whose history covers all 3 canonical
# blocks with the desk's min-n (30/15/8)
full_cov = good[good.blk_minn_ok]
eb_fail = full_cov[~full_cov.pass_everyblock]["module"].tolist()
print(f"  FAIL every-block AMONG min-n-covered ({len(full_cov)} modules): "
      f"{len(eb_fail)} -> {eb_fail}")
dr_g = good[good.covers_drought]
fails_g2 = dr_g[dr_g.g2_1x <= 0]["module"].tolist()
print(f"  FAIL g2 drought>0 (of {len(dr_g)} covering 2013-17): {len(fails_g2)} -> {fails_g2}")
fails_g2_2x = dr_g[dr_g.g2_2x <= 0]["module"].tolist()
print(f"  FAIL g2 at 2x cost: {len(fails_g2_2x)} -> {fails_g2_2x}")

# ---- block-loss base rate ----
print()
print("== BLOCK-LOSS BASE RATE (known-good modules only) ==")
base_rows = []
for mod in good.module:
    ys = yr[yr.module == mod].sort_values("year")
    ys = ys[ys.n >= 5]  # ignore stub years with <5 trades
    ny = len(ys)
    neg_years = int((ys.sumR <= 0).sum())
    # all contiguous tri-splits with >=2 years per block
    splits = fail_splits = 0
    sums = ys.sumR.values
    for i in range(2, ny - 3):
        for j in range(i + 2, ny - 1):
            s1, s2, s3 = sums[:i].sum(), sums[i:j].sum(), sums[j:].sum()
            splits += 1
            if min(s1, s2, s3) <= 0:
                fail_splits += 1
    frac_split_fail = fail_splits / splits if splits else float("nan")
    base_rows.append(dict(module=mod, years=ny, neg_years=neg_years,
                          neg_year_rate=round(neg_years / ny, 3) if ny else None,
                          tri_splits=splits, splits_failing=fail_splits,
                          frac_splits_failing=round(frac_split_fail, 3)))
base = pd.DataFrame(base_rows)
base.to_csv(OUT / "self_consistency_blockbase.csv", index=False)
print(base.to_string(index=False))
tot_y = base.years.sum(); tot_neg = base.neg_years.sum()
print(f"\nPooled: {tot_neg}/{tot_y} module-years negative = {tot_neg/tot_y:.1%}")
ts = base.tri_splits.sum(); tf = base.splits_failing.sum()
print(f"Pooled tri-splits: {tf}/{ts} random contiguous 3-block splits have >=1 losing block = {tf/ts:.1%}")

strong = good[good.sumR > 50].module.tolist()
bs = base[base.module.isin(strong)]
ts2, tf2 = bs.tri_splits.sum(), bs.splits_failing.sum()
print(f"STRONG earners only (sumR>50R, n={len(bs)}): {tf2}/{ts2} = {tf2/ts2:.1%} of tri-splits fail; "
      f"neg-year rate {bs.neg_years.sum()}/{bs.years.sum()} = {bs.neg_years.sum()/bs.years.sum():.1%}")

# binomial expectation: if a module loses a year w.p. p, chance a random block loses...
print("\nDone.")
