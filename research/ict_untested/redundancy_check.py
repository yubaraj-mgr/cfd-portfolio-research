"""Redundancy check for the 2 isolated ICT grid survivors (GBPJPY_fvg_L_k1.0_rr5,
USDCHF_ob_L_k1.0_rr7): monthly deep r_net corr vs (a) the deep book, (b) the mini's
GBPJPY structure longs (choch k8 rr5 rebuilt). Self-contained — does NOT import
ict_hunt (module-level hunt would re-run)."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"

EXPIRY = 48


def build_zone_signal(h, family, direction, k):
    op, hi, lo, cl = h["open"].values, h["high"].values, h["low"].values, h["close"].values
    atr = h["atr14"].values
    n = len(h)
    sig = np.zeros(n, bool)
    stopd = np.full(n, np.nan)
    zones = []
    for j in range(2, n):
        a = atr[j - 1]
        alive = []
        for z in zones:
            if j - z["born"] > EXPIRY:
                continue
            if direction == 1:
                invalid = cl[j] < z["bottom"]
                touch = lo[j] <= z["top"] and cl[j] > z["bottom"]
            else:
                invalid = cl[j] > z["top"]
                touch = hi[j] >= z["bottom"] and cl[j] < z["top"]
            if invalid:
                continue
            if touch and not sig[j]:
                d = (cl[j] - z["bottom"]) if direction == 1 else (z["top"] - cl[j])
                d = max(d, atr[j])
                if np.isfinite(d) and d > 0:
                    sig[j] = True
                    stopd[j] = d
                continue
            alive.append(z)
        zones = alive
        if not np.isfinite(a) or a <= 0:
            continue
        if family == "fvg":
            body = cl[j - 1] - op[j - 1]
            if direction == 1 and body >= k * a and lo[j] > hi[j - 2]:
                zones.append({"top": lo[j], "bottom": hi[j - 2], "born": j})
        else:
            body = cl[j] - op[j]
            if direction == 1 and cl[j - 1] < op[j - 1] and body >= k * a and cl[j] > hi[j - 1]:
                zones.append({"top": hi[j - 1], "bottom": lo[j - 1], "born": j})
    return sig, stopd


def ict_trades(sym, family, k, rr):
    h = pbf.prep_h1(sym).reset_index(drop=True)
    sig, stopd = build_zone_signal(h, family, 1, k)
    hh = h.copy()
    hh["zstop_"] = stopd
    t = pbf.apply_costs(pbf.sim(hh, pd.Series(sig, index=hh.index), 1,
                                lambda r: float(r["zstop_"]), rr, 0, sym, "cand",
                                allow_overlap=False))
    d = pd.DataFrame(t)
    d["exit_dt"] = pd.to_datetime(d["exit_dt"])
    d["entry_dt"] = pd.to_datetime(d["entry_dt"])
    return d[pd.notna(d["r_net"])]


def choch_trades(sym, kk=8, rr=5.0):
    h = pbf.prep_h1(sym).reset_index(drop=True)
    hi_, lo_, cl = h["high"].values, h["low"].values, h["close"].values
    n = len(h)
    is_ph = np.zeros(n, bool)
    is_pl = np.zeros(n, bool)
    for i in range(kk, n - kk):
        w_hi = hi_[i - kk:i + kk + 1]
        w_lo = lo_[i - kk:i + kk + 1]
        if hi_[i] == w_hi.max() and (w_hi == hi_[i]).sum() == 1:
            is_ph[i] = True
        if lo_[i] == w_lo.min() and (w_lo == lo_[i]).sum() == 1:
            is_pl[i] = True
    last_sh = np.full(n, np.nan)
    last_sl = np.full(n, np.nan)
    state = np.full(n, np.nan)
    sh, sl = [], []
    for j in range(n):
        i = j - kk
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
    sig = pd.Series((state == 0) & cross_up, index=hh.index).fillna(False)

    def stop_fn(r):
        d = float(r["close"]) - float(r["sl_"])
        return max(d, float(r["atr14"])) if not np.isnan(d) else np.nan

    t = pbf.apply_costs(pbf.sim(hh, sig, 1, stop_fn, rr, 0, sym, "choch",
                                allow_overlap=False))
    d = pd.DataFrame(t)
    d["exit_dt"] = pd.to_datetime(d["exit_dt"])
    d["entry_dt"] = pd.to_datetime(d["entry_dt"])
    return d[pd.notna(d["r_net"])]


def monthly(d):
    return d.groupby(d["exit_dt"].dt.to_period("M"))["r_net"].sum()


def overlap(a, b):
    da = set(a["entry_dt"].dt.date)
    db = set(b["entry_dt"].dt.date)
    return len(da & db) / max(1, min(len(da), len(db)))


book = pd.read_csv(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv")
book["exit_dt"] = pd.to_datetime(book["exit_dt"])
book["entry_dt"] = pd.to_datetime(book["entry_dt"])
mb = monthly(book)

print("candidate                       vs_book_corr  vs_book_overlap  vs_gbpjpy_choch_corr  vs_choch_overlap", flush=True)
gb_choch = choch_trades("GBPJPY.a")
for sym, fam, k, rr, name in [("GBPJPY.a", "fvg", 1.0, 5.0, "GBPJPY_fvg_L_k1.0_rr5"),
                              ("USDCHF.a", "ob", 1.0, 7.0, "USDCHF_ob_L_k1.0_rr7")]:
    c = ict_trades(sym, fam, k, rr)
    mc = monthly(c)
    ix = mc.index.intersection(mb.index)
    corr_book = float(np.corrcoef(mc.reindex(ix).fillna(0), mb.reindex(ix).fillna(0))[0, 1])
    ov_book = overlap(c, book[book.symbol == sym])
    ixg = mc.index.intersection(monthly(gb_choch).index)
    corr_g = float(np.corrcoef(mc.reindex(ixg).fillna(0),
                               monthly(gb_choch).reindex(ixg).fillna(0))[0, 1])
    ov_g = overlap(c, gb_choch)
    print(f"{name:30s}  {corr_book:+.2f}          {ov_book:.2f}             {corr_g:+.2f}                  {ov_g:.2f}", flush=True)
