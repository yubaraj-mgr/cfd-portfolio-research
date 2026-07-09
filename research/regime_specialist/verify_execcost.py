# -*- coding: utf-8 -*-
"""ADVERSARIAL VERIFY (LENS = execution cost) of the USDCHF Donchian-55 breakdown SHORT.
Rebuild EXACTLY as bear_scan.py (donch55_short, USDCHF.a, rr=3.0), then re-book honest
costs at 1x/2x/3x the modeled USDCHF spread. Spread is scaled via SPREAD_PRICE (this
scales BOTH the round-turn spread cost AND the short-SL trigger-at-ask surcharge, both
spread-driven; swap is interest, NOT spread, so it is held fixed). Shorts on this desk
keep dying on real spread. REFUTE if 2x cost drops PF < 1.05 or flips net sumR negative."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT)); import portfolio_backtest_full as pbf
DEEP = ROOT / "research/dukascopy/data"; pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = DEEP

SYM = "USDCHF.a"; CLEAN = 2004; RR = 3.0
BASE_SPREAD = pbf.SPREAD_PRICE[SYM]

h = pbf.prep_h1(SYM).reset_index(drop=True)
yr = pd.to_datetime(h["dt"]).dt.year.values
cl = h["close"].values; lo = h["low"].values
donlo55 = pd.Series(lo).rolling(55).min().shift(1).values
sig = np.nan_to_num((cl < donlo55) & (yr >= CLEAN), nan=0).astype(bool)
print(f"signals fired: {sig.sum()}   modeled USDCHF spread: {BASE_SPREAD}  (= {BASE_SPREAD/0.0001:.2f} pips)")

# sim is gross (no spread inside); all cost is in apply_costs -> run sim ONCE, re-cost 3x.
raw = pbf.sim(h, pd.Series(sig, index=h.index), -1,
              lambda r: max(1.25 * float(r["atr14"]), 1e-6), RR, 24, SYM, "bear",
              allow_overlap=False)

def book(mult):
    pbf.SPREAD_PRICE[SYM] = BASE_SPREAD * mult
    tr = pbf.apply_costs([dict(t) for t in raw])   # fresh copies; apply_costs mutates
    df = pd.DataFrame([t for t in tr if pd.notna(t.get("r_net"))])
    df["yr"] = pd.to_datetime(df["exit_dt"]).dt.year
    r = df.r_net
    seg = lambda a, b: df[(df.yr >= a) & (df.yr <= b)].r_net.sum()
    pf = (r[r > 0].sum() / -r[r <= 0].sum()) if -r[r <= 0].sum() > 0 else np.inf
    return dict(mult=mult, n=len(df), sumR=r.sum(), pf=pf,
                cost_r=df.cost_r.mean(), cost_r_med=df.cost_r.median(),
                stop_med=df.stop_dist.median(),
                tr=seg(0, 2022), te=seg(2023, 2024), fw=seg(2025, 2100))

rows = [book(m) for m in (1.0, 2.0, 3.0)]
pbf.SPREAD_PRICE[SYM] = BASE_SPREAD  # restore

print(f"\n{'mult':>5}{'n':>6}{'sumR':>9}{'PF':>7}{'cost_r':>9}{'cost_med':>10}{'stop_med':>10}{'train':>8}{'test':>7}{'fwd':>7}")
for x in rows:
    print(f"{x['mult']:>5.0f}{x['n']:>6}{x['sumR']:>+9.1f}{x['pf']:>7.3f}{x['cost_r']:>+9.4f}"
          f"{x['cost_r_med']:>+10.4f}{x['stop_med']:>10.5f}{x['tr']:>+8.1f}{x['te']:>+7.1f}{x['fw']:>+7.1f}")

x1, x2, x3 = rows
print("\n--- VERDICT (execution-cost lens) ---")
print(f"claim: sumR ~+190, PF ~1.13, train +114 / test +33 / fwd +44")
print(f"1x  : sumR {x1['sumR']:+.1f}  PF {x1['pf']:.3f}")
print(f"2x  : sumR {x2['sumR']:+.1f}  PF {x2['pf']:.3f}  <- REFUTE if PF<1.05 or sumR<0")
print(f"3x  : sumR {x3['sumR']:+.1f}  PF {x3['pf']:.3f}")
refute = (x2['pf'] < 1.05) or (x2['sumR'] < 0)
print(f"REFUTED = {refute}")
