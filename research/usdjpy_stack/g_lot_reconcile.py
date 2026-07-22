# -*- coding: utf-8 -*-
"""LIVE-vs-BACKTEST RISK RECONCILE for USDJPY_Long stacked legs.
The backtest risks a CONTINUOUS 0.68% of equity per leg. The live engine converts that to a broker
lot via lot_by_risk(): SKIP if ideal lot < vol_min, else round to NEAREST vol_step. Question: at the
current ~$12K equity, how much does REALISED stacked risk differ from the modelled 0.68% x N -- and
is the deep-stack leg the one that rounds/skips?  READ-ONLY (no MT5, no engine, no sim)."""
import pathlib
import pandas as pd
import numpy as np

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
import sys
sys.path.insert(0, str(ROOT))
from src.execution.sizing import lot_by_risk   # the ACTUAL live sizing code

# --- USDJPY broker spec (reports/broker_specs/ic_markets_au_demo_specs.csv; FX-major lots are
#     broker-universal -- BlackBull matches for majors). tick_value is PRICE-DEPENDENT for a
#     JPY-quoted pair, so compute it per-trade from entry_px: tick_value = tick_size*contract/price.
TICK_SIZE = 0.001
CONTRACT = 100_000
VOL_MIN, VOL_STEP, VOL_MAX = 0.01, 0.01, 200.0
RISK_PCT = 0.68            # MODULE_RISK_PCT["USDJPY_Long"]
EQUITY = 12_000.0          # current live account

df = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv",
                 parse_dates=["entry_dt", "exit_dt"])
d = df[df.module == "USDJPY_Long"].sort_values("entry_dt").reset_index(drop=True)
print(f"USDJPY_Long trades: {len(d)}   {d.entry_dt.min().date()}..{d.entry_dt.max().date()}   equity=${EQUITY:,.0f}")

# stack level at entry = # positions still open when this one enters (exit_i > entry_i)
ent = d.entry_dt.values
ext = d.exit_dt.values
level = np.ones(len(d), int)
for i in range(len(d)):
    level[i] = 1 + int(((ent[:i] <= ent[i]) & (ext[:i] > ent[i])).sum())
d["level"] = level

rows = []
skips = 0
for _, r in d.iterrows():
    px, sd = float(r.entry_px), float(r.stop_dist)
    tick_value = TICK_SIZE * CONTRACT / px          # USD value of one 0.001 tick, one lot, at this price
    intended = EQUITY * RISK_PCT / 100.0            # $ we INTEND to risk on the leg
    lot, why = lot_by_risk(EQUITY, RISK_PCT, sd, TICK_SIZE, tick_value, VOL_MIN, VOL_STEP, VOL_MAX)
    risk_per_lot = sd * tick_value / TICK_SIZE
    raw_lot = intended / risk_per_lot
    realised = lot * risk_per_lot                   # $ we ACTUALLY risk after round/skip
    if lot <= 0:
        skips += 1
    rows.append((r.level, sd, px, raw_lot, lot, intended, realised,
                 (realised - intended), (realised / intended - 1) * 100 if intended else 0))

R = pd.DataFrame(rows, columns=["level", "stop", "px", "raw_lot", "lot", "intended$", "realised$",
                                "err$", "err%"])

print("\n" + "=" * 92)
print("PER-LEG RISK ERROR (realised lot vs continuous intended), at $12K")
print("=" * 92)
print(f"SKIPPED legs (ideal lot < {VOL_MIN} min): {skips} of {len(R)}  = {skips/len(R)*100:.2f}%")
print(f"err% : mean {R['err%'].mean():+.2f}%   median {R['err%'].median():+.2f}%   "
      f"mean|err| {R['err%'].abs().mean():.2f}%   worst |err| {R['err%'].abs().max():.2f}%")
print(f"err$ : mean {R['err$'].mean():+.3f}   worst under -{-R['err$'].min():.2f}   "
      f"worst over +{R['err$'].max():.2f}   (intended ${R['intended$'].iloc[0]:.2f}/leg)")
print(f"raw_lot: min {R['raw_lot'].min():.4f}  median {R['raw_lot'].median():.3f}  "
      f"max {R['raw_lot'].max():.3f}   (skip needs raw_lot < {VOL_MIN})")

print("\n" + "=" * 92)
print("BY STACK LEVEL -- is the DEEP leg the one that rounds/skips?")
print("=" * 92)
print("%-6s %6s %9s %9s %9s %9s %8s %8s" % ("level", "n", "med_stop", "med_lot", "mean|err%|", "worst|err%|", "skips", "med_err%"))
for lv in range(1, 9):
    g = R[R.level == lv]
    if not len(g):
        continue
    sk = (g.lot <= 0).sum()
    print("%-6d %6d %9.3f %9.3f %9.2f %9.2f %8d %8.2f" % (
        lv, len(g), g.stop.median(), g.lot.median(), g["err%"].abs().mean(),
        g["err%"].abs().max(), sk, g["err%"].median()))
deep = R[R.level >= 4]
print("L>=4 : n=%d  med_stop=%.3f  med_lot=%.3f  mean|err%%|=%.2f  worst|err%%|=%.2f  skips=%d" % (
    len(deep), deep.stop.median(), deep.lot.median(), deep["err%"].abs().mean(),
    deep["err%"].abs().max(), (deep.lot <= 0).sum()))

print("\n" + "=" * 92)
print("AGGREGATE STACK ERROR -- when N legs are open at once, total realised vs total intended")
print("=" * 92)
# group into concurrent episodes and sum
epi_err = []
for i in range(len(d)):
    conc = R[(d.entry_dt.values <= ent[i]) & (d.exit_dt.values > ent[i])]  # rough; use max-depth moment
# simpler: for each trade, at its entry the open set = itself + earlier still-open; report the error of that set
concurrent_errs = []
for i in range(len(d)):
    openset = R[((ent <= ent[i]) & (ext > ent[i]))]
    ti, tr = openset["intended$"].sum(), openset["realised$"].sum()
    concurrent_errs.append((len(openset), (tr - ti) / ti * 100 if ti else 0))
CE = pd.DataFrame(concurrent_errs, columns=["depth", "stack_err%"])
for dep in [1, 2, 3, 4, 6]:
    g = CE[CE.depth >= dep]
    if len(g):
        print(f"  depth >= {dep}: n={len(g):4d}  mean stack risk error {g['stack_err%'].mean():+.2f}%  "
              f"worst {g['stack_err%'].abs().max():.2f}%")

print("\nCONCLUSION line printed by caller.")
