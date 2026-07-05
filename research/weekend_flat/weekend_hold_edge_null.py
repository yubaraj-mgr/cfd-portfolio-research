"""STANDALONE WEEKEND-HOLD GOLD LONG ("buy Friday close, sell Monday open") — NULL (2026-07-04).

User idea, inverse of the weekend-flat rule (weekend_flat_null.py): if gold's weekend
gaps net-paid the held modules (+38R IB / +125R EMA20 over 26yr), trade the weekend
drift standalone. Screened over all ~1,150 weekends 2000-2026, deep Dukascopy H1:

  cost case                          ann.ret(1x)  Sharpe  drought13-17  2023-26
  fantasy  (0.19 spr, 1 night swap)     +0.87%     0.35      -3.2%       -7.6%
  model    (0.19 spr, 3 nights swap)    -0.78%    -0.30     -11.4%      -13.3%
  realistic(0.40 Mon spr, 1 night)      -0.11%    -0.03      -7.6%       -9.1%

Verdict: NULL, three ways.
1. SUB-SCALE: best-case +0.87%/yr unlevered; levering to relevance (20x+) makes one
   -2.8% weekend (observed) = -56% account.
2. COSTS = THE EDGE: mean weekend +0.05% vs spread+swap ~0.05%. The tip goes to the broker.
3. REGIME: negative in the 2013-17 drought AND in 2023-26 (win rate 24-35% recently) —
   the drift is fading exactly when gold is strongest. Fails the both-halves screen.

THE LESSON (why gaps paid the modules but not the standalone): CONDITIONING. The live
gold modules hold weekends only when a momentum entry already has them mid-trend;
trending gold drifts up over weekends, chopping gold doesn't. Unconditional weekend
holds collect the noise with the signal. The "weekend edge" IS the momentum edge the
book already owns — another momentum costume (portfolio-edge-concentration filter).
Related validated cousin: EQ_Friday_Long (equities Friday drift) — real but too small
to pay for a slot; cut at the 2026-07-04 mini flip. Do not re-test either.
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

DEEP = ROOT / "research" / "dukascopy" / "data"
pbf.CANDLE_2018 = DEEP
pbf.SHORT_HUNT = DEEP
pbf.BTC_DIR = DEEP

h = pbf.load_h1("XAUUSD.a")[["dt", "open", "close"]].sort_values("dt").reset_index(drop=True)
we = ((h["dt"].shift(-1) - h["dt"]).dt.total_seconds() / 3600) >= 40
w = pd.DataFrame({"dt": h.loc[we, "dt"].values,
                  "fri_close": h.loc[we, "close"].values,
                  "mon_open": h["open"].shift(-1).loc[we].values}).dropna()
w["gross_pct"] = (w.mon_open - w.fri_close) / w.fri_close * 100
SWAP = 1.572e-04 * 100  # gold long, %/night (pbf.SWAP_FRAC_NIGHT)

for label, spread, nights in [("fantasy   (0.19 spr, 1 night)", 0.19, 1),
                              ("model     (0.19 spr, 3 nights)", 0.19, 3),
                              ("realistic (0.40 spr, 1 night)", 0.40, 1)]:
    net = w.gross_pct - spread / w.fri_close * 100 - nights * SWAP
    eq = (1 + net / 100).cumprod()
    dd = float(((eq - np.maximum.accumulate(eq)) / np.maximum.accumulate(eq)).min() * 100)
    yrs = (w.dt.max() - w.dt.min()).days / 365.25
    ann = (eq.iloc[-1] ** (1 / yrs) - 1) * 100
    print(f"\n{label}: ann {ann:+.2f}%/yr | Sharpe {net.mean()/net.std()*np.sqrt(52):.2f} | "
          f"win {100*(net>0).mean():.1f}% | worst wknd {net.min():.2f}% | maxDD {dd:.1f}%")
    for era, a, b in [("2000-07", "2000", "2008"), ("2008-12", "2008", "2013"),
                      ("2013-17*", "2013", "2018"), ("2018-22", "2018", "2023"),
                      ("2023-26", "2023", "2027")]:
        m = (w.dt >= a) & (w.dt < b)
        print(f"  {era:>8}: n={m.sum():4d} sum {net[m].sum():+7.1f}% win {100*(net[m]>0).mean():.0f}%")
