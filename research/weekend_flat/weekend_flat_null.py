"""WEEKEND-FLAT RULE — screen-level NULL (2026-07-04).

User idea: exit all positions Friday close, re-enter Monday open ("why hold the
weekend gap risk?"). Tested by decomposition on the deep (2000-2026) ledger for
the two v5 gold modules (the long-hold weekend carriers):

  r_net_flat = r_net - (weekend gaps captured) + (swap units saved) - (re-entry spread)

Three facts decide it:
1. HOLDING WEEKENDS IS PAID, NOT CHARGED: gold's weekend drift is positive
   (mean +0.05%/weekend, sum +497pts over 1,154 weekends). The gold longs
   captured +38.1R (InsideBreakout) / +125.0R (EMA20) of NET weekend-gap R
   over 26 years. Flattening deletes that income along with the risk.
2. THE SWAP "SAVING" DEPENDS ON THE BROKER'S TRIPLE-ROLLOVER DAY. Standard
   T+2 convention charges the weekend financing as 3x on WEDNESDAY (while you
   still hold), so flat-weekend skips only Friday's single unit:
     Wednesday-3x: rule = -35.6R (IB) / -118.2R (EMA20) at normal spreads. DEAD.
     Friday-3x:    rule = +33.7R / +89.3R at normal 0.19 spread, but
                   -1.8R / -17.8R at realistic ~2x Monday-open spreads. ~ZERO.
   Best case is ~4% of module P&L; realistic case is negative.
3. THE RULE CANNOT TOUCH THE REAL TAIL: the worst gap event in 26 years
   (US500_ORB Brexit, -23.4R gross, -23.5% equity) was a Thursday->Friday
   OVERNIGHT hold, not a weekend. Worst actual weekend damage: -10.3% book
   day (whole 26yr); gold weekend gaps max out at -2.76% price (Nov 2010).

VERDICT: NULL. Do not add a weekend-flat rule. Same family as
exit-rules-rejected (exit meddling deletes paid risk). REOPEN ONLY IF both:
(a) BlackBull MT5 spec shows swap_rollover3days = Friday for XAUUSD, AND
(b) measured Monday-open gold spread is near the 0.19 session median.
Even then expected gain is ~+30-90R deep (~4%) minus live-engine complexity.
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
FRAC = 1.572e-04  # gold long nightly swap fraction (pbf.SWAP_FRAC_NIGHT)

h = pbf.load_h1("XAUUSD.a")[["dt", "open", "close"]].sort_values("dt").reset_index(drop=True)
gap_h = (h["dt"].shift(-1) - h["dt"]).dt.total_seconds() / 3600
we = gap_h >= 40  # weekend boundary
fri = h.loc[we, "dt"].values
mon = h["dt"].shift(-1).loc[we].values
gpx = (h["open"].shift(-1) - h["close"]).loc[we].values
pct = gpx / h.loc[we, "close"].values * 100
print(f"gold weekend gaps: n={we.sum()}, mean {np.nanmean(pct):+.4f}%, "
      f"worst down {np.nanmin(pct):.2f}%, worst up {np.nanmax(pct):+.2f}%")

d = pd.read_csv(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv")
d["entry_dt"] = pd.to_datetime(d["entry_dt"])
d["exit_dt"] = pd.to_datetime(d["exit_dt"])

for mod in ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim"]:
    g = d[d.module == mod]
    rows = []
    for _, t in g.iterrows():
        m = (fri >= np.datetime64(t.entry_dt)) & (mon <= np.datetime64(t.exit_dt))
        nw = int(m.sum())
        if nw == 0:
            continue
        rows.append({
            "nw": nw,
            "gap_r": float(gpx[m].sum()) / t.stop_dist,
            "night_r": FRAC * t.entry_px / t.stop_dist,
            "stop": t.stop_dist,
        })
    x = pd.DataFrame(rows)
    gaps = x.gap_r.sum()
    save_wed3x = (x.nw * 1 * x.night_r).sum()  # Wed-3x broker: skip Friday unit only
    save_fri3x = (x.nw * 3 * x.night_r).sum()  # Fri-3x broker: skip 3 units
    sp_norm = (x.nw * 0.19 / x.stop).sum()
    sp_wide = (x.nw * 0.40 / x.stop).sum()     # Monday-open ~2x spread
    print(f"\n{mod}: {len(x)} weekend-spanning trades, {x.nw.sum()} weekends, "
          f"gaps captured {gaps:+.1f}R")
    print(f"  flat-weekend net (positive = rule helps):")
    print(f"    Wed-3x normal spread: {save_wed3x - sp_norm - gaps:+.1f}R")
    print(f"    Wed-3x Monday spread: {save_wed3x - sp_wide - gaps:+.1f}R")
    print(f"    Fri-3x normal spread: {save_fri3x - sp_norm - gaps:+.1f}R")
    print(f"    Fri-3x Monday spread: {save_fri3x - sp_wide - gaps:+.1f}R")
