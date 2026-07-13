# -*- coding: utf-8 -*-
"""10-YEAR FORWARD MONTE CARLO on the CURRENT live book, exactly as sized (RISK_SCALE=1.0,
the frozen mini-v5 per-module risk_pct). Question: run THIS book unchanged for 10 years —
P(profit) / P(roughly flat) / P(collapse)?

Method (honest):
- Build the daily EQUITY-fractional return series from the frozen deep reference at the
  current sizing: daily_frac = sum over that day's exits of (r_net * risk_pct) / 100.
  (risk_pct is % of equity per trade, so r_net R * risk_pct% / 100 = equity fraction.)
- BLOCK bootstrap (NOT iid): resample contiguous calendar blocks so drought/loss CLUSTERING
  is preserved — iid shuffling destroys the very clustering that creates the drawdowns and
  would give a falsely rosy collapse number. Report two block sizes (1mo, 6mo) as a
  sensitivity; 6mo better captures multi-year drought persistence.
- Compound each synthetic ~10yr path (2520 trading days), track final equity + max drawdown
  + whether it ever hit the ruin floor.
- Classify: COLLAPSE = ever <= 20% of start (-80%, functionally dead / sizing breaks at the
  ~$11K floor anyway). Among survivors: PROFIT >1.2x, FLAT 0.8-1.2x, DOWN-ALIVE 0.2-0.8x.

CAVEAT stated in the output: this reshuffles the KNOWN 26-yr distribution. A genuine
black-swan bigger than anything in 26 years (a 2015-CHF-scale gap through stops at 82.5x
peak exposure, no confirmed negative-balance protection) is EXTRA, unmodeled tail on top.

Run: PYTHONUTF8=1 python research/mc_forecast/ten_year_mc.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
from src.strategy.module_meta import MODULE_META, CUT_MODULES  # noqa: E402

LIVE = [m for m in MODULE_META if m not in CUT_MODULES]
N_PATHS = 20000
DAYS_10Y = 2520          # ~252 trading days x 10
RUIN_FLOOR = 0.20        # <= 20% of start = collapse (sizing breaks at the ~$11K min-cap)
SEED = 12345

ref = pd.read_csv(ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv", parse_dates=["entry_dt", "exit_dt"])
ref = ref[ref.module.isin(LIVE)].copy()

# daily equity-fractional return (current sizing)
daily = (ref.r_net * ref.risk_pct / 100.0).groupby(ref.exit_dt.dt.normalize()).sum()
# reindex to a continuous trading-day calendar (business days), fill flat days with 0
cal = pd.bdate_range(daily.index.min(), daily.index.max())
daily = daily.reindex(cal, fill_value=0.0)
r = daily.values
n = len(r)
print(f"daily series: {n} business days {daily.index.min().date()}..{daily.index.max().date()}")
print(f"live modules: {len(LIVE)}  trades: {len(ref)}")
print(f"actual single-path compounded 10yr-equiv: full-history total mult = "
      f"{np.prod(1 + r):.1f}x over {n / 252:.1f}yr  (worst 1-day {r.min() * 100:+.1f}%, "
      f"best {r.max() * 100:+.1f}%)")

# ---- actual worst historical rolling 10yr window (anchor: "next decade = our worst decade") ----
eq_hist = np.cumprod(1 + r)
if n > DAYS_10Y:
    best_end = worst_end = None
    worst_mult, best_mult = np.inf, -np.inf
    for s in range(0, n - DAYS_10Y, 21):
        m = np.prod(1 + r[s:s + DAYS_10Y])
        if m < worst_mult:
            worst_mult, worst_end = m, s
        if m > best_mult:
            best_mult, best_end = m, s
    # maxDD within the worst window
    w = r[worst_end:worst_end + DAYS_10Y]
    eqw = np.cumprod(1 + w)
    ddw = (eqw / np.maximum.accumulate(eqw) - 1).min()
    print(f"WORST actual 10yr window: {worst_mult:.2f}x  (maxDD {ddw * 100:+.1f}%)  "
          f"start~{daily.index[worst_end].date()}")
    print(f"BEST  actual 10yr window: {best_mult:.1f}x")


def block_bootstrap(block):
    rng = np.random.default_rng(SEED)
    n_blocks = int(np.ceil(DAYS_10Y / block))
    max_start = n - block
    finals = np.empty(N_PATHS)
    maxdds = np.empty(N_PATHS)
    ruined = np.zeros(N_PATHS, bool)
    for p in range(N_PATHS):
        starts = rng.integers(0, max_start + 1, size=n_blocks)
        path = np.concatenate([r[s:s + block] for s in starts])[:DAYS_10Y]
        eq = np.cumprod(1 + path)
        finals[p] = eq[-1]
        peak = np.maximum.accumulate(eq)
        maxdds[p] = (eq / peak - 1).min()
        ruined[p] = eq.min() <= RUIN_FLOOR
    return finals, maxdds, ruined


print("\n" + "=" * 92)
print(f"10-YEAR MONTE CARLO — CURRENT BOOK @ RISK_SCALE=1.0 ({N_PATHS} paths each)")
print("=" * 92)
for block, label in ((21, "1-month blocks"), (126, "6-month blocks (drought-persistent)")):
    finals, maxdds, ruined = block_bootstrap(block)
    collapse = ruined.mean()
    alive = ~ruined
    # classification on final equity (collapsed paths are their own bucket)
    profit = ((finals > 1.2) & alive).mean()
    flat = ((finals >= 0.8) & (finals <= 1.2) & alive).mean()
    down_alive = ((finals < 0.8) & (finals > RUIN_FLOOR) & alive).mean()
    print(f"\n[{label}]")
    print(f"  COLLAPSE (ever <= -80%)      : {collapse * 100:5.1f}%")
    print(f"  PROFIT   (final > 1.2x)      : {profit * 100:5.1f}%")
    print(f"  ~FLAT    (0.8x - 1.2x)       : {flat * 100:5.1f}%")
    print(f"  DOWN but alive (0.2x - 0.8x) : {down_alive * 100:5.1f}%")
    print(f"  final equity multiple: p5 {np.percentile(finals, 5):.2f}x  "
          f"median {np.percentile(finals, 50):.1f}x  p95 {np.percentile(finals, 95):.0f}x")
    print(f"  max drawdown along path: median {np.median(maxdds) * 100:+.0f}%  "
          f"p95-worst {np.percentile(maxdds, 5) * 100:+.0f}%")

print("\n" + "=" * 92)
print("CAVEAT: reshuffles the KNOWN 26yr distribution. A novel black-swan gap through stops")
print("at 82.5x peak exposure (2015-CHF scale), with negative-balance protection UNCONFIRMED,")
print("is EXTRA unmodeled left-tail on top of the collapse % above.")
