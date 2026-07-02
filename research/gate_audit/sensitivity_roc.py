# Gate sensitivity / ROC analysis (key: sensitivity-roc), 2026-07-03.
# For each gate: relax ONE notch on the saved grids, count marginal admits,
# and judge those marginal admits on the most-held-out data available.
# Research only. Reads grids; writes nothing outside stdout.
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
R = ROOT / "research"

pd.set_option("display.width", 200)


def sec(t):
    print("\n" + "=" * 100)
    print(t)
    print("=" * 100)


# ----------------------------------------------------------------------------------
# GATE 3 — 3-block forward holdout: every-block -> 2-of-3
# ----------------------------------------------------------------------------------
sec("GATE 3 (every-block -> 2-of-3) — squeeze / crude / MR grids (tr,te,fw block avgR)")


def holdout_notch(df, name, minn=None, dsrcol="dsr"):
    b = df[["tr", "te", "fw"]].copy()
    npos = (b > 0).sum(axis=1)
    nmin = minn if minn is not None else pd.Series(True, index=df.index)
    strict = (npos == 3) & nmin
    relaxed = (npos >= 2) & nmin
    marg = relaxed & ~strict
    m = df[marg]
    fail_fw = m[m.fw <= 0]
    fail_early = m[m.fw > 0]
    print(f"\n[{name}] configs={len(df)}  strict(all-3)={int(strict.sum())}  "
          f"2-of-3={int(relaxed.sum())}  MARGINAL admits={int(marg.sum())}")
    if len(m) == 0:
        return
    print(f"  marginal failing the FORWARD block (direct OOS loss): {len(fail_fw)}  "
          f"mean fw avgR={fail_fw.fw.mean():+.3f}" if len(fail_fw) else
          "  marginal failing the FORWARD block: 0")
    if len(fail_early):
        print(f"  marginal failing train/test but fw>0 (recency-shaped): {len(fail_early)}  "
              f"mean tr={fail_early.tr.mean():+.3f} te={fail_early.te.mean():+.3f} fw={fail_early.fw.mean():+.3f}")
    if dsrcol in df.columns:
        print(f"  of the marginal admits, DSR>=0.95: {int((m[dsrcol] >= 0.95).sum())}, "
              f"DSR>=0.50: {int((m[dsrcol] >= 0.50).sum())}, max DSR={m[dsrcol].max():.3f} "
              f"(would the DSR gate catch them anyway?)")


sq = pd.read_csv(R / "squeeze/squeeze_scan.csv")
holdout_notch(sq, "squeeze_scan (216, per-symbol)",
              minn=(sq.ntr >= 30) & (sq.nte >= 15) & (sq.nfw >= 8))
# what did squeeze STRICT passers look like? (they passed 3-block but died at DSR+portfolio)
sqs = sq[(sq[["tr", "te", "fw"]] > 0).all(axis=1) & (sq.ntr >= 30) & (sq.nte >= 15) & (sq.nfw >= 8)]
print(f"  NOTE squeeze strict 3-block passers themselves: {len(sqs)}; their DSR>=0.95: "
      f"{int((sqs.dsr >= 0.95).sum())}, max {sqs.dsr.max():.2f}; recency ratio fw/tr median "
      f"{(sqs.fw / sqs.tr).median():.2f} — the holdout passed them, DSR killed them.")

cd = pd.read_csv(R / "diversifier/crude_deep_scan.csv")
holdout_notch(cd, "crude_deep_scan (40, WTI/Brent separate)")
cs = pd.read_csv(R / "diversifier/crude_scan.csv")
holdout_notch(cs, "crude_scan (18, pooled)")
mr = pd.read_csv(R / "diversifier/mr_diversifier_scan.csv")
holdout_notch(mr, "mr_diversifier_scan (16)")

rv2 = pd.read_csv(R / "drought_hunt2/intl_index_rv_results.csv")
b = rv2[["b1", "b2", "b3"]]
npos = (b > 0).sum(axis=1)
strict = npos == 3
marg = (npos == 2) & ~strict
print(f"\n[intl_index_rv (54)] strict(all-3 blocks +)={int(strict.sum())}  2-of-3={int((npos>=2).sum())}  "
      f"marginal={int(marg.sum())}")
print("  CAVEAT: this family's booked P&L was later shown to be a fixed-lot/drifting-beta ACCOUNTING")
print("  artifact (killtests) — every admit here, strict or relaxed, is phantom. No holdout notch")
print("  can rescue or damn them; only the money-accounting/adversarial gate discriminated.")

crv = pd.read_csv(R / "drought_hunt2/commodity_rv_results.csv")
strict = crv.minblock > 0
print(f"\n[commodity_rv (18)] strict all-blocks-positive: {int(strict.sum())} "
      f"({', '.join(crv[strict].pair + ' e' + crv[strict].entry.astype(str))})")
print("  BRENT-WTI passed EVERY hunter gate incl. all-blocks (+68.1R booked) and was refuted by the")
print("  adversarial fixed-lot re-book: -24.5R. The strictest holdout notch still passed a false edge.")

# ----------------------------------------------------------------------------------
# GATE 2 — cost stress: survive-2x -> survive-1.5x -> survive-1x-only
# ----------------------------------------------------------------------------------
sec("GATE 2 (2x cost stress -> 1.5x -> 1x-only) — commodity_drought grid (256, drought hunt w/ cost ladder)")
cg = pd.read_csv(R / "diversifier/commodity_drought_results.csv")
cg["drought_15x"] = (cg.drought_net + cg.drought_2x) / 2.0  # cost linear in spread multiple
# NOTE: dsr column is stored rounded to 3dp; the as-run DSR>0 gate is a near-no-op (see GATE 5
# section) so we condition on the NON-DSR gates to isolate the cost-stress notch.
other = ((cg.drought_net > 0) & (cg.full_net > 0) & (cg["corr"].abs() < 0.30)
         & (cg.n >= 40) & (cg.droughtN >= 15))
s2x = other & (cg.drought_2x > 0)
s15 = other & (cg.drought_15x > 0)
s1x = other  # 1x-only: drop the stress gate entirely (drought_net>0 already in `other`)
print(f"pass @2x (current gate): {int(s2x.sum())}   @1.5x: {int(s15.sum())}   @1x-only: {int(s1x.sum())}")
for nm, mask in [("1.5x-notch marginal (pass1.5x, fail2x)", s15 & ~s2x),
                 ("1x-notch marginal (pass1x, fail1.5x)", s1x & ~s15)]:
    m = cg[mask]
    if len(m) == 0:
        print(f"  {nm}: 0")
        continue
    print(f"  {nm}: {len(m)} admits")
    print(f"    held-out post-2018 avgR: mean {m.postAvg.mean():+.3f}, positive {int((m.postAvg>0).sum())}/{len(m)}")
    print(f"    their drought @3x: mean {m.drought_3x.mean():+.1f}R, positive {int((m.drought_3x>0).sum())}/{len(m)}")
    print("    " + m[["asset", "family", "k", "rr", "drought_net", "drought_2x", "postAvg"]]
          .round(2).to_string(index=False).replace("\n", "\n    "))
# tight-stop (k1) vs wide-stop (k2) split the 2x gate found:
k1 = cg[(cg.k == 1.0) & (cg.drought_net > 0)]
print(f"\n  structure: of {len(k1)} k=1 (tight-stop) drought-positive configs, "
      f"{int((k1.drought_2x <= 0).sum())} die at 2x — the gate encodes the real spread/stop fragility "
      f"that killed the gold short at the real-spread tester.")

crv2 = pd.read_csv(R / "drought_hunt2/commodity_rv_results.csv")
mrv = pd.read_csv(R / "drought_hunt2/metals_rv_results.csv")
print(f"\n[hunt2 grids] metals_rv: positive @1x {int((mrv.full>0).sum())}/18 -> the cost-stress notch is "
      f"moot (nothing to admit).")
print(f"commodity_rv: full>0 @1x {int((crv2.full>0).sum())}, @2x {int((crv2.full2x>0).sum())}, "
      f"@3x {int((crv2.full3x>0).sum())} — marginal 1x-vs-2x admits: "
      f"{int(((crv2.full>0)&(crv2.full2x<=0)).sum())}")

# ----------------------------------------------------------------------------------
# GATE 5 — DSR threshold ladder
# ----------------------------------------------------------------------------------
sec("GATE 5 (DSR deflation) — pass counts by threshold, conditional on all OTHER gates passing")


def dsr_ladder(df, othermask, name, judge=None):
    row = {}
    for t in [0.95, 0.90, 0.75, 0.50, 0.0]:
        row[t] = int((othermask & (df.dsr > t)).sum())
    print(f"\n[{name}] other-gates passers={int(othermask.sum())}  "
          f"pass DSR>0.95:{row[0.95]}  >0.90:{row[0.90]}  >0.75:{row[0.75]}  >0.50:{row[0.50]}  >0:{row[0.0]}")
    if judge is not None:
        for lo, hi in [(0.50, 0.95), (0.0, 0.50)]:
            m = df[othermask & (df.dsr > lo) & (df.dsr <= hi)]
            if len(m):
                print(f"  marginal band DSR ({lo},{hi}]: {len(m)} admits; held-out [{judge}]: "
                      f"mean {m[judge].mean():+.3f}, positive {int((m[judge]>0).sum())}/{len(m)}")


dh = pd.read_csv(R / "dukascopy/drought_hunt_results.csv")
oth_dh = ((dh.droughtSumR > 0) & (dh.droughtAvgR > 0) & (dh.avgR > 0) & (dh.postAvgR > 0)
          & (dh.n >= 40) & (dh.droughtN >= 15) & (dh["corr"].abs() < 0.30))
dsr_ladder(dh, oth_dh, "drought_hunt1 448 (gate as run: DSR>0)")
print(f"  ROUNDING ARTIFACT + NO-OP CHECK: survivor column (as-run, unrounded dsr) = "
      f"{int(dh.survivor.sum())} vs other-gates-only = {int(oth_dh.sum())} -> the as-run DSR>0 gate "
      f"excluded ~{int(oth_dh.sum()) - int(dh.survivor.sum())} configs. DSR>0 was DECORATIVE in hunt1;")
print("  the CSV's dsr>0.000 (post-rounding) = 21 configs is the honest 'DSR materially above zero' count.")
oth_cg = ((cg.drought_net > 0) & (cg.full_net > 0) & (cg["corr"].abs() < 0.30)
          & (cg.n >= 40) & (cg.droughtN >= 15) & (cg.drought_2x > 0))
dsr_ladder(cg, oth_cg, "commodity_drought 256 (gate as run: DSR>0)", judge="postAvg")
print(f"  survivor column (as-run) = {int(cg.survivor.sum())} vs other-gates-only = {int(oth_cg.sum())} "
      f"-> DSR>0 as-run excluded {int(oth_cg.sum()) - int(cg.survivor.sum())} here too.")
nm = pd.read_csv(R / "nonmomentum_edge_results.csv")
oth_nm = (nm.drought > 0) & (nm.full > 0) & (nm["corr"].abs() < 0.30)
dsr_ladder(nm, oth_nm, "nonmomentum 420 (gate as run: DSR>0)")
rvg = pd.read_csv(R / "relative_value_results.csv")
oth_rv = (rvg.drought > 0) & (rvg.full > 0) & (rvg["corr"].abs() < 0.30) & (rvg.n >= 30)
dsr_ladder(rvg, oth_rv, "relative_value 34 (gate as run: DSR>0)")
oth_sq = (sq[["tr", "te", "fw"]] > 0).all(axis=1) & (sq.ntr >= 30) & (sq.nte >= 15) & (sq.nfw >= 8)
dsr_ladder(sq, oth_sq, "squeeze 216 (3-block passers)")
oth_cd = cd.surv == True  # noqa: E712
dsr_ladder(cd, oth_cd, "crude_deep 40 (3-block passers)")

print("\nDSR-as-practiced vs as-documented (acceptance ledger):")
print("  accepted BELOW the documented 0.95 bar: WTI short DSR=0.00 (insurance rationale),")
print("  Friday DSR=0.16 (now QUESTIONED on swap), RV USTEC-US500 DSR=0.42 and XAU-WTI DSR=0.57")
print("  (both later FALSE PASSES). A strictly enforced DSR>=0.95 would have blocked BOTH false")
print("  passes — and also WTI + Friday. Enforced DSR>=0.60 blocks both false passes and keeps WTI-by-")
print("  waiver only. The two real-money mistakes on the ledger both sat in the waived DSR band.")

# ----------------------------------------------------------------------------------
# GATE 8 — drought-hunt G2 (drought-positive -> drought-flat) and G3 (modern >0 -> modern-flat)
# ----------------------------------------------------------------------------------
sec("GATE 8 (G2 drought-positive -> flat; G3 modern-positive -> flat) — drought_hunt1 448 + commodity 256")

# G2 notch on hunt1: droughtSumR>0 -> droughtSumR>=-10 (flat-ish). No dsr conditioning (no-op as-run).
oth_noG2 = ((dh.avgR > 0) & (dh.postAvgR > 0) & (dh.n >= 40) & (dh.droughtN >= 15)
            & (dh["corr"].abs() < 0.30))
strictG2 = oth_noG2 & (dh.droughtSumR > 0) & (dh.droughtAvgR > 0)
flatG2 = oth_noG2 & (dh.droughtSumR >= -10)
mG2 = dh[flatG2 & ~strictG2]
print(f"\n[hunt1 G2 notch] strict={int(strictG2.sum())}  flat(-10R ok)={int(flatG2.sum())}  "
      f"marginal={len(mG2)}")
if len(mG2):
    print(f"  marginal admits' drought SumR mean {mG2.droughtSumR.mean():+.1f}R — by construction they add")
    print("  ~nothing to the drought (the hunt's entire objective); admitting them = scope creep, not edge.")

# G3 notch on hunt1: postAvgR>0 -> postAvgR>=-0.02 ; held-out judge = the post period itself
oth_noG3 = ((dh.droughtSumR > 0) & (dh.droughtAvgR > 0) & (dh.avgR > 0) & (dh.n >= 40)
            & (dh.droughtN >= 15) & (dh["corr"].abs() < 0.30))
strictG3 = oth_noG3 & (dh.postAvgR > 0)
flatG3 = oth_noG3 & (dh.postAvgR >= -0.02)
anyG3 = oth_noG3  # drop modern gate entirely
mG3 = dh[flatG3 & ~strictG3]
mG3b = dh[anyG3 & ~flatG3]
print(f"\n[hunt1 G3 notch] strict(post>0)={int(strictG3.sum())}  flat(post>=-0.02)={int(flatG3.sum())}  "
      f"drop-G3={int(anyG3.sum())}")
print(f"  flat-notch marginal: {len(mG3)}; modern-era P&L they bring: "
      f"{(mG3.postAvgR * mG3.postN).sum():+.1f}R over {int(mG3.postN.sum())} trades")
print(f"  drop-G3 marginal: {len(mG3b)}; modern-era P&L: {(mG3b.postAvgR * mG3b.postN).sum():+.1f}R "
      f"over {int(mG3b.postN.sum())} trades (mean avgR {mG3b.postAvgR.mean():+.3f})")
big = dh[(dh.droughtSumR > 100) & (dh.postAvgR <= 0)]
print(f"  the 'too tight?' direction: configs with BIG drought pay (>100R) killed by modern gate: "
      f"{len(big)}; their modern bleed {(big.postAvgR * big.postN).sum():+.1f}R "
      f"— G3 is what stops paying 2013-17 insurance premiums out of 2018-26 money.")

# same notch on commodity grid (drought_net -> flat)
oth_cg2 = ((cg.full_net > 0) & (cg["corr"].abs() < 0.30) & (cg.n >= 40) & (cg.droughtN >= 15)
           & (cg.drought_2x > 0))
print(f"\n[commodity G2 notch] strict={int((oth_cg2 & (cg.drought_net>0)).sum())}  "
      f"flat={int((oth_cg2 & (cg.drought_net>=-10)).sum())} (drought_2x>0 already implies drought_net>0; moot)")

# ----------------------------------------------------------------------------------
# Hunt1 stack self-test: the desk's own 'too loose' example, re-tightened
# ----------------------------------------------------------------------------------
sec("CONTROL — hunt1's 6-gate stack (the one self-flagged TOO LOOSE): what tightening does")
surv1 = dh[dh.survivor == True]  # noqa: E712
print(f"hunt1 survivors as run: {len(surv1)}/448 (32.6% base-rate pass = no discrimination)")
for t in [0.5, 0.9, 0.95]:
    print(f"  + DSR>={t}: {int((surv1.dsr >= t).sum())}")
print(f"  survivors' median dsr={surv1.dsr.median():.3f}, median droughtSumR={surv1.droughtSumR.median():+.1f}R")
print("  The ONE candidate advanced from this pool (gold short don_break_S20, dsr "
      f"{dh[(dh.asset.str.startswith('XAU')) & (dh.family=='don_break_S20') & (dh.k==1.0) & (dh.rr==3.0)].dsr.max():.2f}) "
      "was killed downstream by the REAL-SPREAD tester (PF 0.96). 145 others were never deployed.")

# ----------------------------------------------------------------------------------
# GATE 1 — cost model notch (breakout runner CM2 -> CM1), robustness grid shape
# ----------------------------------------------------------------------------------
sec("GATE 1 (cost model notch: judge at CM1 instead of CM2) — breakout_runner")
rg = pd.read_csv(R / "breakout_runner/out/robustness_grid.csv")
piv = rg.groupby("symbol")["total_r"].agg(["count", lambda s: (s > 0).sum(), "median"])
piv.columns = ["cells", "cells_pos", "median_R"]
print(piv.round(1).to_string())
book = rg.groupby(["param_block", "config"])["total_r"].sum()
print(f"\nbook-level cells positive (CM2): {int((book>0).sum())}/{len(book)}  "
      f"median {book.median():+.1f}R")
print("Cost ladder (portfolio, same trades): CM0 +267R | CM1 +97R PF1.06 | CM2 -131R PF0.92 | CM3 -469R.")
print("Notch to CM1 admits the breakout runner (+97R/3,870 trades = +0.025R/trade); the robustness grid")
print("says spike-not-plateau (USOIL negative in 15/15 cells, US500 14/15, book positive in "
      f"{int((book>0).sum())}/{len(book)} cells) -> a CM1 admit would deploy friction-level noise.")

print("\nDone. Judgements per gate go in sensitivity-roc_FINDINGS.md")
