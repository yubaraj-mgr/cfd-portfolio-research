# -*- coding: utf-8 -*-
"""1v1: LuxAlgo S/R-break gold long (rr7, vol on/off) vs the book's TWO live gold modules,
like-for-like: same deep gold H1 2004-2026, same engine (pbf.sim path), same honest costs.

Book side = the frozen mini-v5 deep reference trades (XAUUSD_EMA20_Reclaim,
XAUUSD_InsideBreakout — the exact trades the live book is validated on).
Candidate side = re-generated SRB trades (identical spec to sr_break_gold.py).

Metrics per series: n, trades/yr, win%, avgR, PF, sumR, maxDD (R-equity), and the
3 blocks (train<=2022 / test 23-24 / fwd>=2025) avgR + sum.
Run: PYTHONUTF8=1 python research/sr_break_gold/one_v_one.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402
from research.sr_break_gold.sr_break_gold import load, pivot_levels, STOP_MULT, MAX_HOLD, VOL_TH  # noqa: E402


def metrics(name, t):
    t = t.sort_values("exit_dt")
    r = t.r_net.values
    yrs = (pd.to_datetime(t.exit_dt).max() - pd.to_datetime(t.entry_dt).min()).days / 365.25
    eq = np.cumsum(r)
    dd = (eq - np.maximum.accumulate(eq)).min()
    y = pd.to_datetime(t.exit_dt).dt.year.values
    blocks = {}
    for tag, m in (("train", y <= 2022), ("test", (y >= 2023) & (y <= 2024)), ("fwd", y >= 2025)):
        rr = r[m]
        blocks[tag] = (rr.mean() if len(rr) else np.nan, rr.sum())
    pf = r[r > 0].sum() / max(-r[r <= 0].sum(), 1e-9)
    return dict(name=name, n=len(r), per_yr=len(r) / yrs, win=100 * (r > 0).mean(),
                avgR=r.mean(), pf=pf, sumR=r.sum(), maxDD_R=dd,
                tr_av=blocks["train"][0], te_av=blocks["test"][0], fw_av=blocks["fwd"][0],
                fw_sum=blocks["fwd"][1])


rows = []

# --- book side: frozen reference trades, gold only, 2004+ (candidate's data floor) ---
ref = pd.read_csv(ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv", parse_dates=["entry_dt", "exit_dt"])
for mod in ("XAUUSD_EMA20_Reclaim", "XAUUSD_InsideBreakout"):
    t = ref[(ref.module == mod) & (ref.entry_dt >= "2004-06-11")]
    rows.append(metrics(f"BOOK {mod}", t))

# --- candidate side: regenerate SRB longs rr7, vol on & off ---
df = load()
res, sup = pivot_levels(df)
c = df["close"].values
vol = df["tickvol"].astype(float)
osc = (100 * (vol.ewm(span=5, adjust=False).mean() - vol.ewm(span=10, adjust=False).mean())
       / vol.ewm(span=10, adjust=False).mean()).values
xup = np.r_[False, (c[1:] > res[1:]) & (c[:-1] <= res[:-1])] & np.isfinite(res)
slim = df[["dt", "open", "high", "low", "close", "atr14"]]
for volf, nm in ((True, "SRB L rr7 vol-ON"), (False, "SRB L rr7 vol-OFF")):
    sig = xup & (osc > VOL_TH) if volf else xup
    tr = pbf.sim(slim, pd.Series(sig), +1, lambda r: max(STOP_MULT * float(r["atr14"]), 1e-9),
                 7.0, MAX_HOLD, "XAUUSD.a", "SRB_L", one_per_day=False, allow_overlap=False)
    t = pd.DataFrame(pbf.apply_costs(tr))
    rows.append(metrics(f"CAND {nm}", t[pd.notna(t.r_net)]))

R = pd.DataFrame(rows)
print("=== 1v1 on identical deep gold data (2004-2026), identical engine & costs ===")
print(f"{'series':<28}{'n':>6}{'n/yr':>6}{'win%':>6}{'avgR':>7}{'PF':>6}{'sumR':>8}{'maxDD':>8}"
      f"{'trAv':>7}{'teAv':>7}{'fwAv':>7}{'fwSum':>8}")
for _, x in R.iterrows():
    print(f"{x['name']:<28}{x.n:>6}{x.per_yr:>6.0f}{x.win:>6.0f}{x.avgR:>+7.2f}{x.pf:>6.2f}"
          f"{x.sumR:>+8.0f}{x.maxDD_R:>+8.0f}{x.tr_av:>+7.2f}{x.te_av:>+7.2f}{x.fw_av:>+7.2f}{x.fw_sum:>+8.0f}")
