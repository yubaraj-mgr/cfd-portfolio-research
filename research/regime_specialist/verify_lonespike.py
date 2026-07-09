# -*- coding: utf-8 -*-
"""LENS = robustness & is-it-a-lone-spike. Rebuild USDCHF donch55-short EXACTLY and re-verify
the 3-block holdout, THEN run the SAME recipe on 6 other instruments. Refute if USDCHF fails its
own holdout OR if it is the ONLY net-positive-and-holdout-clean instrument (lone spike)."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT)); import portfolio_backtest_full as pbf
DEEP = ROOT/"research/dukascopy/data"; pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = DEEP

# sym -> clean-from year
PAIRS = {"USDCHF.a":2004, "EURUSD.a":2000, "GBPJPY.a":2000, "AUDJPY.a":2007,
         "USDJPY.a":2023, "US500.a":2015, "USTEC.a":2024}

def run(sym, cf):
    h = pbf.prep_h1(sym).reset_index(drop=True)
    yr = pd.to_datetime(h["dt"]).dt.year.values
    clean = yr >= cf
    cl = h["close"].values
    lo = h["low"].values
    donlo55 = pd.Series(lo).rolling(55).min().shift(1).values
    sig = np.nan_to_num((cl < donlo55) & clean, nan=0).astype(bool)
    if sig.sum() < 40:
        return None
    tr = pbf.apply_costs(pbf.sim(h, pd.Series(sig, index=h.index), -1,
                                 lambda r: max(1.25*float(r["atr14"]), 1e-6),
                                 3.0, 24, sym, "bear", allow_overlap=False))
    tr = [t for t in tr if pd.notna(t.get("r_net"))]
    if not tr:
        return None
    df = pd.DataFrame(tr)
    df["yr"] = pd.to_datetime(df["exit_dt"]).dt.year
    r = df.r_net
    seg = lambda a, b: df[(df.yr>=a)&(df.yr<=b)].r_net
    trb, teb, fwb = seg(0,2022), seg(2023,2024), seg(2025,2100)
    def blk(x):
        return dict(n=len(x), sum=float(x.sum()), avg=float(x.mean()) if len(x) else 0.0)
    return dict(sym=sym, n=len(df), sumR=float(r.sum()),
                pf=(r[r>0].sum()/-r[r<=0].sum()) if -r[r<=0].sum()>0 else np.inf,
                tr=blk(trb), te=blk(teb), fw=blk(fwb))

def holdout_clean(s):
    # train avgR > 0 AND no material loss in test/forward (block sum < -5R OR avgR < -0.02R)
    if s["tr"]["avg"] <= 0:
        return False, "train avgR<=0"
    for b in ("te", "fw"):
        blk = s[b]
        if blk["sum"] < -5 or (blk["n"] > 0 and blk["avg"] < -0.02):
            return False, f"{b} material loss"
    return True, "clean"

results = {}
for sym, cf in PAIRS.items():
    try:
        results[sym] = run(sym, cf)
    except Exception as e:
        print(f"{sym}: ERROR {e}")
        results[sym] = None

print("\n=== donch55-short, honest cost, 3-block (tr<=2022 / te 2023-24 / fw 2025+) ===")
print(f"{'sym':10}{'n':>6}{'sumR':>9}{'PF':>6}  {'tr(n/sum/avg)':>22}  {'te(n/sum/avg)':>22}  {'fw(n/sum/avg)':>22}  clean")
posclean = []
for sym in PAIRS:
    s = results.get(sym)
    if s is None:
        print(f"{sym:10}  (no trades / skipped)")
        continue
    ok, why = holdout_clean(s)
    netpos = s["sumR"] > 0
    flag = "PASS" if (ok and netpos) else why if not ok else "net<=0"
    if ok and netpos:
        posclean.append(sym)
    def fmt(b): return f"{b['n']}/{b['sum']:+.1f}/{b['avg']:+.3f}"
    print(f"{sym:10}{s['n']:>6}{s['sumR']:>+9.1f}{s['pf']:>6.2f}  {fmt(s['tr']):>22}  {fmt(s['te']):>22}  {fmt(s['fw']):>22}  {flag}")

print(f"\nNet-positive AND holdout-clean instruments: {posclean}")
u = results.get("USDCHF.a")
if u:
    ok, why = holdout_clean(u)
    print(f"USDCHF holdout: {'PASS' if ok else 'FAIL('+why+')'}  tr={u['tr']['sum']:+.1f} te={u['te']['sum']:+.1f} fw={u['fw']['sum']:+.1f}  total={u['sumR']:+.1f}")
    lone = posclean == ["USDCHF.a"]
    print(f"USDCHF is LONE spike among {len(PAIRS)} tries: {lone}")
