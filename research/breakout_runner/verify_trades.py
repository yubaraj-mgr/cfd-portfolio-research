#!/usr/bin/env python
"""Hand-check harness: independently recomputes chosen trades from the RAW csvs
(straight pandas loops, no engine.py simulation code) and prints every spec item
so a human can eyeball it against SPEC.md and the engine's trades csv.

Usage: python verify_trades.py XAUUSD "2019-01-29 09:00" "2020-08-28 14:00" ...
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DUKA = ROOT / "research" / "dukascopy" / "data"


def read_csv(p):
    df = pd.read_csv(p)
    df["dt"] = pd.to_datetime(df["DATE"] + " " + df["TIME"], format="%Y.%m.%d %H:%M:%S")
    return df.rename(columns={"OPEN": "o", "HIGH": "h", "LOW": "l", "CLOSE": "c"})[
        ["dt", "o", "h", "l", "c"]].sort_values("dt").reset_index(drop=True)


def atr_sma(df, n=14):
    pc = df["c"].shift(1)
    tr = pd.concat([df.h - df.l, (df.h - pc).abs(), (df.l - pc).abs()], axis=1).max(axis=1)
    return tr, tr.rolling(n).mean()


def adx(df, n=14):
    up, dn = df.h.diff(), -df.l.diff()
    pdm = ((up > dn) & (up > 0)) * up
    mdm = ((dn > up) & (dn > 0)) * dn
    tr, _ = atr_sma(df, n)
    rma = lambda s: s.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    a = rma(tr)
    pdi, mdi = 100 * rma(pdm) / a, 100 * rma(mdm) / a
    return rma(100 * (pdi - mdi).abs() / (pdi + mdi))


def failed_breakouts(df, i, lookback=48, rlen=20):
    """count failed up/down breakouts CONFIRMED in candles [i-47..i]"""
    n_up = n_dn = 0
    for j in range(max(rlen + 1, i - lookback - 3), i + 1):
        rh = df.h.iloc[j - rlen:j].max()
        rl = df.l.iloc[j - rlen:j].min()
        conf = None
        if df.c.iloc[j] > rh or df.c.iloc[j] < rl:
            for k in range(j + 1, min(j + 4, len(df))):
                if rl < df.c.iloc[k] < rh:
                    conf = k
                    break
        if conf is not None and i - lookback + 1 <= conf <= i:
            if df.c.iloc[j] > rh:
                n_up += 1
            else:
                n_dn += 1
    return n_up, n_dn


def verify(sym_file, d1_file, sig_dt):
    h1 = read_csv(DUKA / sym_file)
    d1 = read_csv(DUKA / d1_file)
    i = h1.index[h1.dt == pd.Timestamp(sig_dt)][0]
    tc = h1.dt.iloc[i] + pd.Timedelta(hours=1)
    print("=" * 78)
    print(f"SIGNAL candle open {h1.dt.iloc[i]}  close {tc}  "
          f"OHLC {h1.o.iloc[i]} {h1.h.iloc[i]} {h1.l.iloc[i]} {h1.c.iloc[i]}")

    # ---- sec 7 range (20 candles BEFORE signal candle)
    rh = h1.h.iloc[i - 20:i].max(); rl = h1.l.iloc[i - 20:i].min()
    rs = rh - rl; mid = (rh + rl) / 2
    print(f"[7] range_high {rh:.3f} range_low {rl:.3f} size {rs:.3f} mid {mid:.3f}")

    tr, a14 = atr_sma(h1)
    atr_i, atr_1, atr_3 = a14.iloc[i], a14.iloc[i - 1], a14.iloc[i - 3]
    a14s50 = a14.rolling(50).mean().iloc[i - 1]
    adx_h1 = adx(h1).iloc[i]

    # ---- D1 (most recent completed: close_time = open + 1d <= tc)
    d1u = d1[d1.dt + pd.Timedelta(days=1) <= tc]
    e200 = d1.c.ewm(span=200, adjust=False, min_periods=200).mean()
    di = d1u.index[-1]
    print(f"[D1] using bar {d1.dt.iloc[di].date()}  close {d1.c.iloc[di]}  "
          f"ema200 {e200.iloc[di]:.3f}  ema200[-20] {e200.iloc[di - 20]:.3f}")

    # ---- H4 resample anchored 00:00 (usable: open + 4h <= tc)
    h4 = h1.set_index("dt").resample("4h").agg(
        {"o": "first", "h": "max", "l": "min", "c": "last"}).dropna().reset_index()
    h4u = h4[h4.dt + pd.Timedelta(hours=4) <= tc]
    hi = h4u.index[-1]
    e50 = h4.c.ewm(span=50, adjust=False, min_periods=50).mean()
    _, h4atr = atr_sma(h4)
    h4adx = adx(h4)
    print(f"[H4] using bar {h4.dt.iloc[hi]}  close {h4.c.iloc[hi]}  "
          f"ema50 {e50.iloc[hi]:.3f}  ema50[-10] {e50.iloc[hi - 10]:.3f}  "
          f"atr14 {h4atr.iloc[hi]:.3f}  adx {h4adx.iloc[hi]:.2f}")

    side = 1 if h1.c.iloc[i] > rh else (-1 if h1.c.iloc[i] < rl else 0)
    c1 = h1.c.iloc[i - 1]

    # ---- sec 8/9 trend
    b = [d1.c.iloc[di] > e200.iloc[di], e200.iloc[di] > e200.iloc[di - 20],
         h4.c.iloc[hi] > e50.iloc[hi], e50.iloc[hi] > e50.iloc[hi - 10], c1 > mid]
    s = [d1.c.iloc[di] < e200.iloc[di], e200.iloc[di] < e200.iloc[di - 20],
         h4.c.iloc[hi] < e50.iloc[hi], e50.iloc[hi] < e50.iloc[hi - 10], c1 < mid]
    print(f"[8]  bull items {[int(x) for x in b]} = {sum(b)}")
    print(f"[9]  bear items {[int(x) for x in s]} = {sum(s)}")

    # ---- sec 10 chop
    nup, ndn = failed_breakouts(h1, i)
    wr = []
    for k in range(i - 9, i + 1):
        o_, h_, l_, c_ = h1.o.iloc[k], h1.h.iloc[k], h1.l.iloc[k], h1.c.iloc[k]
        if h_ > l_:
            wr.append(((h_ - max(o_, c_)) + (min(o_, c_) - l_)) / (h_ - l_))
    ch = [adx_h1 < 20, h4adx.iloc[hi] < 20,
          abs(e50.iloc[hi] - e50.iloc[hi - 10]) < 0.5 * h4atr.iloc[hi],
          (nup + ndn) >= 2, np.mean(wr) > 0.55]
    print(f"[10] chop items {[int(x) for x in ch]} = {sum(ch)}   "
          f"(adxH1 {adx_h1:.2f}, fails up/dn {nup}/{ndn}, wick10 {np.mean(wr):.3f})")

    # ---- sec 11 compression (values BEFORE breakout candle)
    sma20 = h1.c.rolling(20).mean(); sd20 = h1.c.rolling(20).std(ddof=0)
    bbw = 4 * sd20 / sma20
    q25 = bbw.rolling(100).quantile(0.25)
    r10 = (h1.h - h1.l).rolling(10).mean(); r50 = (h1.h - h1.l).rolling(50).mean()
    co = [atr_1 < a14s50, rs < 3.0 * atr_1, bbw.iloc[i - 1] <= q25.iloc[i - 1],
          r10.iloc[i - 1] < r50.iloc[i - 1],
          (c1 >= rl + 0.65 * rs) if side > 0 else (c1 <= rl + 0.35 * rs)]
    print(f"[11] comp items {[int(x) for x in co]} = {sum(co)}   "
          f"(atr[i-1] {atr_1:.3f} vs sma50 {a14s50:.3f}; bbw {bbw.iloc[i-1]:.5f} "
          f"q25 {q25.iloc[i-1]:.5f})")

    # ---- sec 12 expansion (breakout candle, ATR at signal close)
    o_, h_, l_, c_ = h1.o.iloc[i], h1.h.iloc[i], h1.l.iloc[i], h1.c.iloc[i]
    hl = h_ - l_
    if side > 0:
        ex = [c_ > rh, c_ >= rh + 0.2 * atr_i, tr.iloc[i] >= atr_i,
              (c_ - l_) >= 0.75 * hl, atr_i > atr_3]
    else:
        ex = [c_ < rl, c_ <= rl - 0.2 * atr_i, tr.iloc[i] >= atr_i,
              (h_ - c_) >= 0.75 * hl, atr_i > atr_3]
    print(f"[12] exp items {[int(x) for x in ex]} = {sum(ex)}   "
          f"(TR {tr.iloc[i]:.3f}, atr[i] {atr_i:.3f}, atr[i-3] {atr_3:.3f})")

    # ---- sec 13 fakeout
    if side > 0:
        fk = [(h_ - max(o_, c_)) > 0.4 * atr_i, (c_ - l_) < 0.5 * hl,
              sum(b) < sum(s), tr.iloc[i] > 2.5 * atr_i, nup >= 2]
    else:
        fk = [(min(o_, c_) - l_) > 0.4 * atr_i, (h_ - c_) < 0.5 * hl,
              sum(s) < sum(b), tr.iloc[i] > 2.5 * atr_i, ndn >= 2]
    print(f"[13] fake items {[int(x) for x in fk]} = {sum(fk)}")

    trend = sum(b) if side > 0 else sum(s)
    buf = (c_ - rh) if side > 0 else (rl - c_)
    entry_ok = (trend >= 3 and sum(co) >= 3 and sum(ex) >= 3 and sum(ch) <= 2
                and sum(fk) <= 2 and buf >= 0.2 * atr_i and side != 0)
    print(f"[14/15] side {'LONG' if side > 0 else 'SHORT'}  buffer {buf:.3f} vs "
          f"0.2xATR {0.2 * atr_i:.3f}  -> ENTRY {'VALID' if entry_ok else 'REJECT'}")
    print(f"    net regime = {trend}+{sum(co)}+{sum(ex)}-{sum(ch)}-{sum(fk)} = "
          f"{trend + sum(co) + sum(ex) - sum(ch) - sum(fk)}")
    if not entry_ok:
        return

    # ---- management walk (sec 16, 18, 20, 21, 22) -- prints the path
    e = h1.o.iloc[i + 1]; sdist = 1.8 * atr_i; stop = e - side * sdist
    print(f"[16/18] entry next open {h1.dt.iloc[i+1]} @ {e}  stop {stop:.4f} "
          f"(1.8 x {atr_i:.4f} = {sdist:.4f})")
    be = False; part = False; part_px = None; part_dt = None
    t1r = False; best = -np.inf; pend_ts = False
    bound = rh if side > 0 else rl
    for j in range(i + 1, len(h1)):
        o2, h2, l2, c2 = h1.o.iloc[j], h1.h.iloc[j], h1.l.iloc[j], h1.c.iloc[j]
        adv = l2 if side > 0 else h2
        fav = h2 if side > 0 else l2
        evs = []
        if pend_ts:
            print(f"  bar {h1.dt.iloc[j]} EXIT time_stop at open {o2}  "
                  f"r_leg {(o2 - e) * side / sdist:+.3f}")
            break
        if j > i + 1 and (o2 - stop) * side <= 0:
            print(f"  bar {h1.dt.iloc[j]} EXIT gap-through-stop at open {o2}")
            break
        if not part and (o2 - (e + side * 3 * sdist)) * side >= 0:
            part, part_px, part_dt = True, o2, h1.dt.iloc[j]
            be = True; t1r = True; stop = e if (e - stop) * side > 0 else stop
            evs.append(f"gap PARTIAL at open {o2}")
        if not be and (o2 - (e + side * 1.5 * sdist)) * side >= 0:
            be = t1r = True
            stop = e if (e - stop) * side > 0 else stop
            evs.append("gap BE-arm at open")
        if (adv - stop) * side <= 0:
            r_leg = (stop - e) * side / sdist
            rg = 0.5 * (part_px - e) * side / sdist + 0.5 * r_leg if part else r_leg
            print(f"  bar {h1.dt.iloc[j]} STOP hit at {stop:.4f}  "
                  f"(partial={part})  r_gross {rg:+.3f}")
            break
        if not part and (fav - (e + side * 3 * sdist)) * side >= 0:
            part, part_px, part_dt = True, e + side * 3 * sdist, h1.dt.iloc[j]
            be = t1r = True
            stop = e if (e - stop) * side > 0 else stop
            evs.append(f"PARTIAL 50% at +3R = {part_px:.4f}")
        elif not be and (fav - (e + side * 1.5 * sdist)) * side >= 0:
            be = t1r = True
            stop = e if (e - stop) * side > 0 else stop
            evs.append("BE armed (+1.5R touched); stop -> entry (next bar)")
        if (fav - (e + side * sdist)) * side >= 0:
            t1r = True
        if not be and (c2 - bound) * side < 0:
            print(f"  bar {h1.dt.iloc[j]} {' / '.join(evs)} EXIT fakeout_exit at close "
                  f"{c2}  r {(c2 - e) * side / sdist:+.3f}")
            break
        if side * c2 > best:
            best = side * c2
        if part:
            a_now = a14.iloc[j]
            cand = best * side - side * 2.5 * a_now
            if (cand - stop) * side > 0:
                stop = cand
                evs.append(f"trail -> {stop:.4f} (bestclose {best * side:.3f} "
                           f"- 2.5x{a_now:.3f})")
        if (j - (i + 1) + 1) >= 8 and not t1r:
            pend_ts = True
            evs.append("time-stop armed (8 bars, +1R never touched)")
        if evs:
            print(f"  bar {h1.dt.iloc[j]} o{o2} h{h2} l{l2} c{c2}: {'; '.join(evs)}")


if __name__ == "__main__":
    sym = sys.argv[1]
    files = {"XAUUSD": ("XAUUSD.a_H1.csv", "XAUUSD.a_Daily.csv")}
    for dt_ in sys.argv[2:]:
        verify(*files[sym], dt_)
