"""Data-quality re-validation (2026-07-05, follow-up to DEEP_DATA_MANIFEST.md):

US500_BOS_Long + US500_CHOCH_Long (LIVE mini v5 modules, 0.3% each) were deep-validated
on US500.a_H1 2011-09..2026 which contains 10-14% synthetic zero-range bars in 2011-2012
(manifest clean_from=2013). Re-run the deep leg restricted to the clean window and check
the deploy verdict still holds.

Verification only — the live strategy code is NOT touched. Signal logic is verbatim
research/mini_v5/mini_v5.py structure_trades (the frozen v5 deploy logic, parity-verified
617/617 vs live refs), driven through pbf.sim + pbf.apply_costs (source of truth).

Runs:
  FULL  = deep H1 as originally validated (2011-09..2026, dirty 2011-12 included)
  CLEAN = raw H1 filtered to dt >= 2013-01-01 BEFORE feature build, so no synthetic bar
          touches ATR14, pivots, or state (filter-after-features would leak dirty ATR).

Gates (edge-research skill, gate-calibration 2026-07-03): train <= 2022 avgR > 0
(n >= 30); test 2023-24 and forward >= 2025 fail only on MATERIAL loss
(block sum < -5R or avgR < -0.02R), min n 15 / 8. Blocks cut on entry_dt.

Run: PYTHONUTF8=1 python research/data_quality/us500_structure_clean_window.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

# default = deep data, exactly as research/mini_v5/mini_v5.py points the loaders.
# `root` argv = leave pbf on the broker root data (clean feed, 2018+) — used to check
# whether the deep 2025-26 forward bleed also shows on the binding root ledger.
ROOT_MODE = len(sys.argv) > 1 and sys.argv[1] == "root"
if not ROOT_MODE:
    pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"

SYM = "US500.a"
SPECS = [("US500_BOS_Long", 3, 2, 5.0), ("US500_CHOCH_Long", 3, 0, 5.0)]
CLEAN_FROM = pd.Timestamp("2013-01-01")   # manifest: SYNTH 2011(13.9%), 2012(10.7%)
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")   # drought window


def structure_trades(min_dt=None):
    """Verbatim mini_v5.structure_trades (k=3 US500 specs), with an optional raw-bar
    cutoff applied BEFORE add_h1_features so dirty bars touch nothing downstream."""
    raw = pbf.load_h1(SYM)
    if min_dt is not None:
        raw = raw[raw["dt"] >= min_dt].reset_index(drop=True)
    h = pbf.add_h1_features(raw).reset_index(drop=True)
    hi_, lo_, cl = h["high"].values, h["low"].values, h["close"].values
    n = len(h)
    out = []
    for k in sorted({k for _, k, _, _ in SPECS}):
        is_ph = np.zeros(n, bool)
        is_pl = np.zeros(n, bool)
        for i in range(k, n - k):
            w_hi = hi_[i - k:i + k + 1]
            w_lo = lo_[i - k:i + k + 1]
            if hi_[i] == w_hi.max() and (w_hi == hi_[i]).sum() == 1:
                is_ph[i] = True
            if lo_[i] == w_lo.min() and (w_lo == lo_[i]).sum() == 1:
                is_pl[i] = True
        last_sh = np.full(n, np.nan)
        last_sl = np.full(n, np.nan)
        state = np.full(n, np.nan)
        sh, sl = [], []
        for j in range(n):
            i = j - k
            if i >= 0:
                if is_ph[i]:
                    sh.append(hi_[i])
                if is_pl[i]:
                    sl.append(lo_[i])
            if sh:
                last_sh[j] = sh[-1]
            if sl:
                last_sl[j] = sl[-1]
            if len(sh) >= 2 and len(sl) >= 2:
                state[j] = int(sh[-1] > sh[-2]) + int(sl[-1] > sl[-2])
        hh = h.copy()
        hh["sl_"] = last_sl
        above = cl > last_sh
        cross_up = above & ~np.roll(above, 1)

        def stop_fn(r):
            d = float(r["close"]) - float(r["sl_"])
            return max(d, float(r["atr14"])) if not np.isnan(d) else np.nan

        for name, kk, want, rr in SPECS:
            if kk != k:
                continue
            sig = pd.Series((state == want) & cross_up, index=hh.index).fillna(False)
            out.extend(pbf.apply_costs(pbf.sim(hh, sig, +1, stop_fn, rr, 0, SYM, name,
                                               allow_overlap=False)))
    d = pd.DataFrame(out)
    d = d[pd.notna(d["r_net"])].copy()
    for c in ("entry_dt", "exit_dt"):
        d[c] = pd.to_datetime(d[c])
    return d.sort_values("entry_dt").reset_index(drop=True)


def block_gates(d):
    """3-block forward holdout with the calibrated material-loss rule."""
    tr = d[d.entry_dt < "2023-01-01"]["r_net"]
    te = d[(d.entry_dt >= "2023-01-01") & (d.entry_dt < "2025-01-01")]["r_net"]
    fw = d[d.entry_dt >= "2025-01-01"]["r_net"]

    def material(r):
        return (r.sum() < -5.0) or (len(r) > 0 and r.mean() < -0.02)

    ok_tr = (len(tr) >= 30) and (tr.mean() > 0)
    ok_te = not material(te)
    ok_fw = not material(fw)
    verdict = "SURVIVOR" if (ok_tr and ok_te and ok_fw) else "FAIL"
    small = []
    if len(te) < 15:
        small.append(f"test n={len(te)}<15")
    if len(fw) < 8:
        small.append(f"fwd n={len(fw)}<8")
    note = ("; SMALL-N: " + ", ".join(small)) if small else ""
    print(f"    train<=22: n={len(tr):3d} sum={tr.sum():+7.1f}R avg={tr.mean():+.3f} "
          f"{'PASS' if ok_tr else 'FAIL'}")
    print(f"    test23-24: n={len(te):3d} sum={te.sum():+7.1f}R avg={te.mean():+.3f} "
          f"{'PASS' if ok_te else 'MATERIAL LOSS'}")
    print(f"    fwd >=25 : n={len(fw):3d} sum={fw.sum():+7.1f}R avg={fw.mean():+.3f} "
          f"{'PASS' if ok_fw else 'MATERIAL LOSS'}")
    print(f"    verdict: {verdict}{note}")
    return verdict


def describe(tag, d):
    r = d["r_net"]
    wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
    dr = r[(d.exit_dt >= D0) & (d.exit_dt < D1)]
    print(f"  {tag}: N={len(d):3d} win={float((r > 0).mean() * 100):4.1f}% "
          f"PF={wins / losses:4.2f} sumR={r.sum():+7.1f} avgR={r.mean():+.3f} "
          f"drought13-17={dr.sum():+6.1f}R (n={len(dr)})")


if ROOT_MODE:
    print("=" * 100)
    print("US500 structure longs — ROOT broker data (clean feed): per-module + per-year")
    print("=" * 100)
    t = structure_trades(None)
    for mod in ("US500_BOS_Long", "US500_CHOCH_Long"):
        describe(mod, t[t.module == mod])
    yr = t.groupby([t.entry_dt.dt.year, "module"])["r_net"].sum().unstack().round(1)
    print(yr.to_string())
    sys.exit(0)

print("=" * 100)
print("US500 structure longs — FULL deep window (as validated) vs CLEAN window (>=2013)")
print("=" * 100)
full = structure_trades(None)
clean = structure_trades(CLEAN_FROM)

for mod in ("US500_BOS_Long", "US500_CHOCH_Long"):
    f = full[full.module == mod].reset_index(drop=True)
    c = clean[clean.module == mod].reset_index(drop=True)
    dirty = f[f.entry_dt < CLEAN_FROM]
    print(f"\n{mod}")
    describe("FULL 2011-26 ", f)
    print(f"    of which DIRTY-WINDOW entries (<2013): n={len(dirty)} "
          f"sumR={dirty['r_net'].sum():+.1f} (this R evaporates in the clean run)")
    describe("CLEAN 2013-26", c)
    print("  clean-window 3-block holdout:")
    block_gates(c)
    # warm-up convergence: after the state machine re-warms on clean bars, do the two
    # runs produce the same trades? compare entry timestamps from 2014 onward
    f14 = set(f[f.entry_dt >= "2014-01-01"].entry_dt)
    c14 = set(c[c.entry_dt >= "2014-01-01"].entry_dt)
    print(f"  convergence 2014+: full n={len(f14)} clean n={len(c14)} "
          f"common={len(f14 & c14)} only-full={len(f14 - c14)} only-clean={len(c14 - f14)}")

# per-year sums, clean run — where does the R actually live
print("\nper-year sumR (CLEAN run):")
yr = clean.groupby([clean.entry_dt.dt.year, "module"])["r_net"].sum().unstack().round(1)
print(yr.to_string())
