# -*- coding: utf-8 -*-
"""NY-SESSION hunt on US500 (M15, deep Dukascopy 2015-2026) — the ONE slice memory hasn't
settled: LONG families in the US-cash-open window (17:00-21:00 server) that are NOT the
opening-range breakout we already own (US500_ORB_Long). Everything runs through the
source-of-truth pbf.sim + pbf.apply_costs (US500 spread 0.41). Gauntlet: honest cost,
3-block holdout (train<=2022 / test 2023-24 / fwd>=2025), min sample, and — the decider —
a REDUNDANCY gate vs the live ORB's own trade-days (the gold-M15 trap: 'more R' that lands
on the same days ORB already trades = re-sampling, not new alpha).

Not re-run here (settled nulls, cited): gold lower-TF (gold-lower-timeframe-rejected),
hour/session filtering (monthly-bias-null), London breakout & ORB regime-gate."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT)); import portfolio_backtest_full as pbf

SYM = "US500.a"
h = pbf.load_m15(SYM).reset_index(drop=True)
h["atr14"] = pbf._atr(h, 14)
c, o, hi, lo = h["close"], h["open"], h["high"], h["low"]
h["ema20"] = c.ewm(span=20, adjust=False).mean()
h["ema50"] = c.ewm(span=50, adjust=False).mean()
h["tod"] = h["dt"].dt.hour * 60 + h["dt"].dt.minute
h["date_"] = h["dt"].dt.date
in_win = (h["tod"] >= 17 * 60) & (h["tod"] < 21 * 60)          # NY entry window (same as ORB entries)
us_open = h["tod"] >= 16 * 60                                   # US cash session (from 16:00 server)

# anchored session VWAP (from 16:00 each day)
tp = (hi + lo + c) / 3.0
vol = h["tickvol"].where(us_open, 0.0)
pv = tp * vol
h["vwap"] = pv.groupby(h["date_"]).cumsum() / vol.groupby(h["date_"]).cumsum().replace(0, np.nan)
g = h.groupby("date_")
# prior-day high (no lookahead: shift by day)
dhi = g["high"].max()
h["pdh"] = h["date_"].map(dhi.shift(1))
mom8 = c - c.shift(8)

up = h["ema20"] > h["ema50"]
FAM = {
  # session-VWAP reclaim: cross back above anchored VWAP inside the window
  "vwap_reclaim":  in_win & h["vwap"].notna() & (c > h["vwap"]) & (c.shift(1) <= h["vwap"].shift(1)),
  # pullback to EMA20 in an uptrend, close back above
  "ema20_pullback": in_win & up & (lo <= h["ema20"]) & (c > h["ema20"]),
  # pure session momentum continuation (trend up, above ema20, 8-bar momentum up)
  "sess_momentum": in_win & up & (c > h["ema20"]) & (mom8 > 0),
  # prior-DAY-high breakout inside the window (a DIFFERENT level than the opening range)
  "pdh_break":     in_win & h["pdh"].notna() & (c > h["pdh"]) & (c.shift(1) <= h["pdh"].shift(1)),
}

# ORB trade-days (the redundancy control) straight from the source-of-truth builder
orb = pd.DataFrame(pbf.apply_costs(pbf.build_orb_indices_trades((SYM,))))
orb_days = set(pd.to_datetime(orb["entry_dt"]).dt.date)
print(f"US500 M15: {len(h)} bars {h['dt'].iloc[0].date()}..{h['dt'].iloc[-1].date()}  |  ORB trade-days={len(orb_days)}")

def yr_blocks(t):
    t = t.copy(); t["y"] = pd.to_datetime(t["exit_dt"]).dt.year
    tr = t[t.y <= 2022].r_net; te = t[(t.y >= 2023) & (t.y <= 2024)].r_net; fw = t[t.y >= 2025].r_net
    return tr, te, fw

rows = []
for name, sigser in FAM.items():
    sig = sigser.fillna(False).values
    if sig.sum() < 30:
        continue
    for katr in (1.0, 1.25):
        for rr in (3.0, 5.0):
            trades = pbf.sim(h, pd.Series(sig), +1,
                             lambda r, k=katr: max(k * float(r["atr14"]), 1e-6),
                             rr, 20, SYM, name, one_per_day=True, allow_overlap=False)
            t = pd.DataFrame(pbf.apply_costs(trades))
            t = t[pd.notna(t.r_net)]
            if len(t) < 45:
                continue
            r = t.r_net
            tr, te, fw = yr_blocks(t)
            days = set(pd.to_datetime(t.entry_dt).dt.date)
            overlap = 100 * len(days & orb_days) / max(len(days), 1)
            survivor = (len(tr) >= 30 and len(te) >= 15 and len(fw) >= 8 and tr.mean() > 0
                        and te.sum() > -5 and te.mean() > -0.02 and fw.sum() > -5 and fw.mean() > -0.02)
            rows.append(dict(fam=name, katr=katr, rr=rr, n=len(t), win=100*(r>0).mean(),
                             avgR=r.mean(), sumR=r.sum(),
                             pf=(r[r>0].sum() / -r[r<=0].sum()) if -r[r<=0].sum() > 0 else np.inf,
                             tr=tr.sum(), te=te.sum(), fw=fw.sum(),
                             trAv=tr.mean(), ovlp=overlap, surv=survivor))

R = pd.DataFrame(rows).sort_values("avgR", ascending=False)
pd.set_option("display.width", 200, "display.max_columns", 30)
print("\n=== US500 NY-session non-ORB LONG families (honest cost, 3-block, redundancy vs ORB) ===")
print(f"{'family':15}{'katr':>5}{'rr':>4}{'n':>6}{'win':>5}{'avgR':>7}{'sumR':>8}{'PF':>6}"
      f"{'trAv':>7}{'te':>7}{'fw':>7}{'ORBovlp%':>9}{'SURV':>6}")
for _, x in R.iterrows():
    print(f"{x.fam:15}{x.katr:>5}{x.rr:>4.0f}{int(x.n):>6}{x.win:>5.0f}{x.avgR:>+7.2f}{x.sumR:>+8.1f}"
          f"{x.pf:>6.2f}{x.trAv:>+7.2f}{x.te:>+7.1f}{x.fw:>+7.1f}{x.ovlp:>8.0f}%{'YES' if x.surv else '-':>6}")
surv = R[R.surv]
print(f"\nsurvivors (train avgR>0, no material test/fwd loss, n ok): {len(surv)} of {len(R)}")
if len(surv):
    print("  -> redundancy check: any with ORBovlp% < ~60 is genuinely NEW days; >=60 = re-samples ORB")
    print(surv[["fam","katr","rr","n","avgR","pf","trAv","te","fw","ovlp"]].to_string(index=False))
else:
    print("  -> none. NY-session non-ORB long space on US500 = NULL (ORB already captures the window).")
