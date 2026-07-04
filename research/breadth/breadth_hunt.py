"""
BREADTH HUNT (2026-07-04): does the book's trusted long-momentum edge TRAVEL to
9 unhunted instruments? (memory-checked basket - see fetch_breadth_data.py header)

Ports the 4 trusted signal families VERBATIM from portfolio_backtest_full.py plus
the mini-v5 structure-long configs, on the unchanged pbf.sim / pbf.apply_costs
engine. NO new signals invented; NO parameter tuning at this stage. Falsify-first:
the expected outcome is NULL for most symbols.

Cost pins are PROVISIONAL (Dukascopy bar-median spread x BB/Duk calibration ratio,
conservative swap estimates). PRE-REGISTERED: any survivor requires a measured
BlackBull spread + swap re-pin before deploy; 2x stress covers estimation error.
COPPER swap is a known likely-kill (BB -299.74/night, drought-edge-hunt2 #8).

Run: PYTHONUTF8=1 python research/breadth/breadth_hunt.py
Out: research/breadth/out/summary.csv + trades_<sym>_<module>.csv
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402

DATA = ROOT / "research" / "breadth" / "data"
OUT = ROOT / "research" / "breadth" / "out"
OUT.mkdir(exist_ok=True)

# engine repoint: breadth data dir feeds load_h1/load_d1 (same move as mini_v5.py)
pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = DATA

# ---- PROVISIONAL cost pins (see docstring; injected, never committed to pbf) ----
SPREAD_PIN = {
    "USDCAD.a": 0.00015,   # ~1.5 pip BB all-in estimate
    "NZDUSD.a": 0.00018,
    "EURJPY.a": 0.020,     # 2.0 JPY-pips (GBPJPY-class)
    "GBPUSD.a": 0.00012,
    "XAGUSD.a": 0.05,      # duk 0.03 x ~1.9 gold-class markup
    "BRENT.a":  0.15,      # WTI doctrine pin 0.12 x brent/wti raw ratio
    "WTI.a":    0.12,      # the measured BB pin (gate audit)
    "NATGAS.a": 0.009,     # 11bp raw x ~2.5
    "COPPER.a": 0.008,
}
SWAP_PIN = {  # (long, short) frac of price per night, negative = you pay
    "USDCAD.a": (-1.0e-05, -6.0e-05),
    "NZDUSD.a": (-5.0e-05, -5.0e-05),
    "EURJPY.a": (+1.0e-05, -8.0e-05),
    "GBPUSD.a": (-3.0e-05, -3.0e-05),
    "XAGUSD.a": (-1.8e-04, +5.0e-05),
    "BRENT.a":  (-3.581e-05, -7.073e-05),  # = WTI pin
    "WTI.a":    (-3.581e-05, -7.073e-05),
    "NATGAS.a": (-2.0e-04, -3.8e-04),      # NG short swap ~14%/yr (hunt-2 finding)
    "COPPER.a": (-5.0e-04, -5.0e-04),      # punitive placeholder; verify BB spec
}
pbf.SPREAD_PRICE.update(SPREAD_PIN)
pbf.SWAP_FRAC_NIGHT.update(SWAP_PIN)

SYMS = list(SPREAD_PIN)


def prep(sym):
    h = pbf.prep_h1(sym)
    d = pbf.prep_d1(sym)
    return pbf.merge_d1_to_h1(h, d)


# ---- the 4 trusted families, VERBATIM ports (source line refs in pbf) ----

def fam_inside_breakout(h, sym):  # XAUUSD_InsideBreakout, pbf:790
    bull = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    inside = h["d1_is_inside"].fillna(False).astype(bool)
    breakout = (h["high"] > h["hh12"]) & (h["close"] > h["hh12"])
    sig = bull & inside & breakout

    def stop_fn(r):
        return max(float(r["close"]) - float(r["ll12"]), float(r["atr14"]))
    return pbf.sim(h, sig, +1, stop_fn, 7.0, 0, sym, f"{sym[:-2]}_InsideBreakout",
                   allow_overlap=True)


def fam_ema20_reclaim(h, sym):  # XAUUSD_EMA20_Reclaim family base RR7, pbf:808
    bull = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    reclaim = (h["low"] <= h["ema20"]) & (h["close"] > h["ema20"]) & (h["close"] > h["open"])
    sig = bull & reclaim

    def stop_fn(r):
        return max(1.25 * float(r["atr14"]), 1e-6)
    return pbf.sim(h, sig, +1, stop_fn, 7.0, 0, sym, f"{sym[:-2]}_EMA20_Reclaim",
                   allow_overlap=True)


def fam_lowvol_breakout(h, sym):  # USDJPY_Long, pbf:603
    bull = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    low_vol = h["atr_rank200"] < 0.20
    breakout = (h["high"] > h["hh12"]) & (h["close"] > h["hh12"])
    sig = bull & low_vol & breakout

    def stop_fn(r):
        return max(float(r["close"]) - float(r["ll12"]), float(r["atr14"]))
    return pbf.sim(h, sig, +1, stop_fn, 7.0, 48, sym, f"{sym[:-2]}_LowVolBreakout",
                   allow_overlap=True)


def fam_ema50_reclaim_asia(h, sym):  # AUDJPY_Long, pbf:391 (session gate kept verbatim)
    bull = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    reclaim = (h["low"] <= h["ema50"]) & (h["close"] > h["ema50"]) & (h["close"] > h["open"])
    hour_ok = h["hour"].between(0, 7)
    sig = bull & reclaim & hour_ok
    return pbf.sim(h, sig, +1, lambda r: 1.25 * r["atr14"], 7.0, 48, sym,
                   f"{sym[:-2]}_EMA50Reclaim_Asia", allow_overlap=True)


def fam_structure(h, sym):  # mini_v5.py structure_trades, k-pivot state machine
    hi_, lo_, cl = h["high"].values, h["low"].values, h["close"].values
    n = len(h)
    out = []
    # the exact configs the mini deployed: (suffix, k, want_state, rr)
    specs = [("BOS_k3_rr5", 3, 2, 5.0), ("CHOCH_k3_rr5", 3, 0, 5.0),
             ("CHOCH_k8_rr5", 8, 0, 5.0), ("BOS_k8_rr7", 8, 2, 7.0)]
    for k in sorted({k for _, k, _, _ in specs}):
        is_ph = np.zeros(n, bool)
        is_pl = np.zeros(n, bool)
        for i in range(k, n - k):
            w_hi = hi_[i - k:i + k + 1]
            w_lo = lo_[i - k:i + k + 1]
            if hi_[i] == w_hi.max() and (w_hi == hi_[i]).sum() == 1:
                is_ph[i] = True
            if lo_[i] == w_lo.min() and (w_lo == lo_[i]).sum() == 1:
                is_pl[i] = True
        last_sh = np.full(n, np.nan)
        last_sl = np.full(n, np.nan)
        state = np.full(n, np.nan)
        sh, sl = [], []
        for j in range(n):
            i = j - k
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

        def stop_fn(r):
            d = float(r["close"]) - float(r["sl_"])
            return max(d, float(r["atr14"])) if not np.isnan(d) else np.nan

        for suffix, kk, want, rr in specs:
            if kk != k:
                continue
            sig = pd.Series((state == want) & cross_up, index=hh.index).fillna(False)
            out.extend(pbf.sim(hh, sig, +1, stop_fn, rr, 0, sym,
                               f"{sym[:-2]}_{suffix}", allow_overlap=False))
    return out


D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
HOLDOUT = pd.Timestamp("2021-01-01")  # last ~5.5yr = forward holdout block


def max_dd_r(r):
    c = np.cumsum(np.asarray(r, dtype=float))
    peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
    return float((c - peak[1:]).min()) if len(c) else 0.0


def summarize(sym, trades_raw):
    """Cost the raw sims at 1x and 2x, book stats per module config."""
    rows = []
    for mult in (1.0, 2.0):
        pbf.SPREAD_PRICE[sym] = SPREAD_PIN[sym] * mult
        costed = pbf.apply_costs([t.copy() for t in trades_raw])
        d = pd.DataFrame(costed)
        d = d[pd.notna(d["r_net"])]
        if d.empty:
            continue
        d["entry_dt"] = pd.to_datetime(d["entry_dt"])
        d["exit_dt"] = pd.to_datetime(d["exit_dt"])
        if mult == 1.0:
            full = d.copy()
        for mod, g in d.groupby("module"):
            g = g.sort_values("exit_dt")
            r = g["r_net"]
            wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
            dr = r[(g.exit_dt >= D0) & (g.exit_dt < D1)]
            ho = g[g.exit_dt >= HOLDOUT]["r_net"]
            yr = g.groupby(g["exit_dt"].dt.year)["r_net"].sum()
            rows.append(dict(
                symbol=sym, module=mod, mult=mult, n=len(g),
                win=round(float((r > 0).mean() * 100), 1),
                pf=round(float(wins / losses), 3) if losses > 0 else np.inf,
                sum_r=round(float(r.sum()), 1),
                avg_r=round(float(r.mean()), 4),
                maxdd_r=round(max_dd_r(r.values), 1),
                drought_r=round(float(dr.sum()), 1), drought_n=len(dr),
                holdout_r=round(float(ho.sum()), 1),
                holdout_avg=round(float(ho.mean()), 4) if len(ho) else np.nan,
                holdout_n=len(ho),
                yrs_red=int((yr < 0).sum()), yrs_total=len(yr),
                first=str(g.entry_dt.min().date()), last=str(g.exit_dt.max().date()),
            ))
    pbf.SPREAD_PRICE[sym] = SPREAD_PIN[sym]  # restore
    return rows, full


def main():
    all_rows = []
    for sym in SYMS:
        print(f"== {sym} ==", flush=True)
        h = prep(sym)
        raw = []
        for fam in (fam_inside_breakout, fam_ema20_reclaim, fam_lowvol_breakout,
                    fam_ema50_reclaim_asia, fam_structure):
            raw.extend(fam(h, sym))
        rows, full = summarize(sym, raw)
        all_rows.extend(rows)
        full.to_csv(OUT / f"trades_{sym.replace('.a','')}.csv", index=False)
        for r in [x for x in rows if x["mult"] == 1.0]:
            print(f"  {r['module']:28} N={r['n']:5} PF={r['pf']:5} sumR={r['sum_r']:+8.1f} "
                  f"drought={r['drought_r']:+7.1f} holdout={r['holdout_r']:+7.1f}", flush=True)
    s = pd.DataFrame(all_rows)
    s.to_csv(OUT / "summary.csv", index=False)
    print(f"\nsaved {OUT / 'summary.csv'} ({len(s)} config-rows)")


if __name__ == "__main__":
    main()
