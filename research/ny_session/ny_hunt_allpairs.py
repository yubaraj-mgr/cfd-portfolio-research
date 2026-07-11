# -*- coding: utf-8 -*-
"""NY-session hunt EXTENDED to every pair that HAS intraday (M15) data: USTEC, XAUUSD,
USDJPY, EURUSD (US500 already done in ny_hunt.py). Same non-ORB LONG families in the NY
window, source-of-truth pbf.sim + pbf.apply_costs, 3-block holdout (train<=2022 / test
2023-24 / fwd>=2025), and a REDUNDANCY gate vs the days the BOOK ALREADY TRADES that pair
(ref_mini_v5_deep_trades.csv) — the gold-M15 trap: 'more R' on days we already trade = no
new alpha.

NOT runnable (no M15 data) -> a 'NY session strategy' collapses to an H1 hour-filter =
settled null [[monthly-bias-null]]: AUDJPY, GBPJPY, USDCHF, BTCUSD.
Prior on file: gold M15 already rejected [[gold-lower-timeframe-rejected]]; instrument
breadth null [[breadth-hunt-null]]."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT)); import portfolio_backtest_full as pbf

# per-asset NY window (server time) + VWAP anchor hour: indices/gold = US cash session,
# FX = London-NY overlap + NY morning (the real FX prime window)
CFG = {
    "USTEC.a":  (17, 21, 16),
    "XAUUSD.a": (17, 21, 16),
    "USDJPY.a": (14, 20, 13),
    "EURUSD.a": (14, 20, 13),
}

# book's existing trade-days per symbol (redundancy control)
ref = pd.read_csv(ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv", parse_dates=["entry_dt"])
book_days = {s: set(g.entry_dt.dt.date) for s, g in ref.groupby("symbol")}


def yr_blocks(t):
    t = t.copy(); t["y"] = pd.to_datetime(t["exit_dt"]).dt.year
    return (t[t.y <= 2022].r_net, t[(t.y >= 2023) & (t.y <= 2024)].r_net, t[t.y >= 2025].r_net)


def scan(sym):
    ws, we, va = CFG[sym]
    h = pbf.load_m15(sym).reset_index(drop=True)
    h["atr14"] = pbf._atr(h, 14)
    c, hi, lo = h["close"], h["high"], h["low"]
    h["ema20"] = c.ewm(span=20, adjust=False).mean()
    h["ema50"] = c.ewm(span=50, adjust=False).mean()
    h["tod"] = h["dt"].dt.hour * 60 + h["dt"].dt.minute
    h["date_"] = h["dt"].dt.date
    in_win = (h["tod"] >= ws * 60) & (h["tod"] < we * 60)
    sess = h["tod"] >= va * 60
    vol = h["tickvol"].where(sess, 0.0); tp = (hi + lo + c) / 3.0; pv = tp * vol
    h["vwap"] = pv.groupby(h["date_"]).cumsum() / vol.groupby(h["date_"]).cumsum().replace(0, np.nan)
    dhi = h.groupby("date_")["high"].max()
    h["pdh"] = h["date_"].map(dhi.shift(1))
    up = h["ema20"] > h["ema50"]; mom8 = c - c.shift(8)
    FAM = {
        "vwap_reclaim":   in_win & h["vwap"].notna() & (c > h["vwap"]) & (c.shift(1) <= h["vwap"].shift(1)),
        "ema20_pullback": in_win & up & (lo <= h["ema20"]) & (c > h["ema20"]),
        "sess_momentum":  in_win & up & (c > h["ema20"]) & (mom8 > 0),
        "pdh_break":      in_win & h["pdh"].notna() & (c > h["pdh"]) & (c.shift(1) <= h["pdh"].shift(1)),
    }
    bdays = book_days.get(sym, set())
    out = []
    for name, sigser in FAM.items():
        sig = sigser.fillna(False).values
        if sig.sum() < 30:
            continue
        for rr in (3.0, 5.0):
            tr = pbf.sim(h, pd.Series(sig), +1, lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                         rr, 20, sym, name, one_per_day=True, allow_overlap=False)
            t = pd.DataFrame(pbf.apply_costs(tr)); t = t[pd.notna(t.r_net)]
            if len(t) < 45:
                continue
            r = t.r_net; a, b, f = yr_blocks(t)
            days = set(pd.to_datetime(t.entry_dt).dt.date)
            ovlp = 100 * len(days & bdays) / max(len(days), 1)
            surv = (len(a) >= 30 and len(b) >= 15 and len(f) >= 8 and a.mean() > 0
                    and b.sum() > -5 and b.mean() > -0.02 and f.sum() > -5 and f.mean() > -0.02)
            out.append(dict(sym=sym, fam=name, rr=rr, n=len(t), win=100*(r > 0).mean(),
                            avgR=r.mean(), pf=(r[r > 0].sum() / -r[r <= 0].sum()) if -r[r <= 0].sum() > 0 else np.inf,
                            trAv=a.mean(), te=b.sum(), fw=f.sum(), bookovlp=ovlp, surv=surv))
    return out


allrows = []
for sym in CFG:
    print(f"scanning {sym} ...", flush=True)
    allrows += scan(sym)
R = pd.DataFrame(allrows)
print("\n=== NY-session non-ORB LONG families, M15 pairs (honest cost, 3-block, redundancy vs book) ===")
print(f"{'sym':9}{'family':15}{'rr':>4}{'n':>6}{'win':>5}{'avgR':>7}{'PF':>6}{'trAv':>7}{'te':>7}{'fw':>7}{'bookOvlp':>9}{'SURV':>6}")
for _, x in R.sort_values(["sym", "avgR"], ascending=[True, False]).iterrows():
    print(f"{x.sym:9}{x.fam:15}{x.rr:>4.0f}{int(x.n):>6}{x.win:>5.0f}{x.avgR:>+7.2f}{x.pf:>6.2f}"
          f"{x.trAv:>+7.2f}{x.te:>+7.1f}{x.fw:>+7.1f}{x.bookovlp:>8.0f}%{'YES' if x.surv else '-':>6}")
surv = R[R.surv]
print(f"\nsurvivors (train avgR>0, no material test/fwd loss, n ok): {len(surv)} of {len(R)}")
if len(surv):
    print(surv[["sym", "fam", "rr", "n", "avgR", "pf", "trAv", "te", "fw", "bookovlp"]].to_string(index=False))
    print("  -> a real find needs: survives AND bookOvlp low (fires on NEW days) AND not a momentum costume")
else:
    print("  -> NONE. No NY-session non-ORB long edge on any M15 pair. Sweep NULL.")
