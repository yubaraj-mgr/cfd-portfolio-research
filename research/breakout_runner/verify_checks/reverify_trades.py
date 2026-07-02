#!/usr/bin/env python
"""INDEPENDENT spec-legality re-derivation of 12 sampled Breakout Runner trades.

Auditor code -- written clean-room from SPEC.md (binding) + the documented
ambiguity resolutions in ASSUMPTIONS.md (house honesty overlay). Does NOT import
engine.py. For each sampled trade (from out/trades_{SYM}_A_CM2_0.25pct.csv):

  1. locate the signal candle in the RAW H1 csv; recompute ALL five score gates
     (trend >= 3, compression >= 3, expansion >= 3, chop <= 2, fakeout <= 2) plus
     the 0.2xATR breakout buffer, from scratch;
  2. check entry = OPEN of the next H1 candle (Version A) and the 1.8xATR stop
     from the SIGNAL-close ATR;
  3. re-simulate the exit path bar by bar with my own pessimistic step logic
     (gap fills at open, stop-first same-bar, no same-bar benefit for intra-bar
     triggers, emergency close-inside-range before +1.5R, trail at closes only,
     8-bar time stop) and compare exit reason/price/time/bars/partial/r_gross;
  4. re-derive sizing (nearest-step lot from equity_at_entry) and the CM2 net R
     (1.5x spread + commission + calendar-night swap) and the booked pnl;
  5. legality of the slot: no open trade at signal, 3-loser 20-bar pause honored.

Default verdict for any trade that cannot be reproduced = VIOLATION.
ASCII-only output (Windows cp1252 console).
"""
from __future__ import annotations

import sys
import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BR = ROOT / "research" / "breakout_runner"
OUT = BR / "out"
DUKA = ROOT / "research" / "dukascopy" / "data"
WTID = ROOT / "research" / "diversifier" / "commodity_deep_data"

DATA_SYMBOL = {
    "XAUUSD": "XAUUSD.a", "BTCUSD": "BTCUSD.a", "NAS100": "USTEC.a",
    "US500": "US500.a", "USOIL": "WTI", "USDJPY": "USDJPY.a",
    "GBPJPY": "GBPJPY.a", "EURUSD": "EURUSD.a",
}
# contract/cost constants -- from ASSUMPTIONS.md secs 8/9 (blackbull_universe.csv)
JPY_USD = 145.0
USD_PER_UNIT = {"XAUUSD": 100.0, "BTCUSD": 1.0, "NAS100": 1.0, "US500": 1.0,
                "USOIL": 1.0, "USDJPY": 100000.0 / JPY_USD,
                "GBPJPY": 100000.0 / JPY_USD, "EURUSD": 100000.0}
VOL_MIN = {"XAUUSD": 0.01, "BTCUSD": 0.01, "NAS100": 0.1, "US500": 0.1,
           "USOIL": 1.0, "USDJPY": 0.01, "GBPJPY": 0.01, "EURUSD": 0.01}
SPREAD_CM1 = {"XAUUSD": 0.19, "BTCUSD": 12.05, "NAS100": 0.97, "US500": 0.41,
              "USOIL": None, "USDJPY": 0.002, "GBPJPY": 0.009, "EURUSD": 0.00003}
WTI_SPREAD_FALLBACK = 0.050
SPREAD_SNAPSHOT = {"XAUUSD": 0.20, "BTCUSD": 12.0, "NAS100": 2.0, "US500": 1.12,
                   "USOIL": 0.12, "USDJPY": 0.001, "GBPJPY": 0.009,
                   "EURUSD": 0.00003}
COMMISSION_USD_PER_LOT = {"USDJPY": 7.0, "GBPJPY": 7.0, "EURUSD": 7.0}
SWAP_FRAC_NIGHT = {
    "EURUSD": (-6.399e-05, +1.578e-05), "USDJPY": (+3.809e-05, -1.031e-04),
    "GBPJPY": (+3.346e-05, -1.041e-04), "XAUUSD": (-1.572e-04, +6.074e-05),
    "US500": (-8.243e-06, +1.574e-06), "NAS100": (-2.080e-04, +3.971e-05),
    "BTCUSD": (-2.515e-04, -1.078e-04), "USOIL": (-3.581e-05, -7.073e-05),
}

RISK_PCT = 0.25
STOP_MULT, BUFFER, BE_R, PARTIAL_R, TRAIL_MULT = 1.8, 0.2, 1.5, 3.0, 2.5
RANGE_LEN, FAIL_LOOKBACK, TIME_STOP = 20, 48, 8


# ----------------------------------------------------------------- raw data

def read_mt(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip("<>").upper() for c in df.columns]
    df["dt"] = pd.to_datetime(df["DATE"] + " " + df["TIME"],
                              format="%Y.%m.%d %H:%M:%S")
    out = pd.DataFrame({"dt": df["dt"],
                        "o": pd.to_numeric(df["OPEN"]),
                        "h": pd.to_numeric(df["HIGH"]),
                        "l": pd.to_numeric(df["LOW"]),
                        "c": pd.to_numeric(df["CLOSE"]),
                        "spread_pts": pd.to_numeric(
                            df.get("SPREAD", 0), errors="coerce").fillna(0)})
    return out.sort_values("dt").drop_duplicates("dt").reset_index(drop=True)


def trim_head(df: pd.DataFrame) -> pd.DataFrame:
    """Documented data-cleaning rule (ASSUMPTIONS sec 1): drop the leading
    daily-granularity stretch; keep from the first bar where >=90% of the next
    200 bar-gaps are exactly 1h."""
    gap = df["dt"].diff().dt.total_seconds().fillna(3600.0).values
    ish = (gap == 3600.0).astype(float)
    frac = pd.Series(ish[::-1]).rolling(min(200, len(df)),
                                        min_periods=1).mean().values[::-1]
    i0 = int(np.where(frac >= 0.9)[0][0])
    return df.iloc[i0:].reset_index(drop=True)


def sma_atr(h, l, c, n=14):
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    return tr, tr.rolling(n, min_periods=n).mean()


def wilder_adx(h, l, c, n=14):
    up, dn = h.diff(), -l.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=h.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=h.index)
    tr, _ = sma_atr(h, l, c, n)
    rma = lambda s: s.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    atrw = rma(tr)
    pdi, mdi = 100 * rma(pdm) / atrw, 100 * rma(mdm) / atrw
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return rma(dx)


def prepare(sym: str) -> dict:
    ds = DATA_SYMBOL[sym]
    if ds == "WTI":
        h1 = read_mt(WTID / "WTI_H1.csv"); d1 = read_mt(WTID / "WTI_Daily.csv")
    else:
        h1 = read_mt(DUKA / f"{ds}_H1.csv"); d1 = read_mt(DUKA / f"{ds}_Daily.csv")
    h1 = trim_head(h1)
    o, h, l, c = (h1[k] for k in "ohlc")
    dt = h1["dt"].values
    n = len(h1)

    tr, atr = sma_atr(h, l, c, 14)
    atr_sma50 = atr.rolling(50, min_periods=50).mean()
    adx = wilder_adx(h, l, c, 14)
    sma20 = c.rolling(20, min_periods=20).mean()
    std20 = c.rolling(20, min_periods=20).std(ddof=0)
    bbw = 4.0 * std20 / sma20
    bbw_q25 = bbw.rolling(100, min_periods=100).quantile(0.25)
    rng = h - l
    r10 = rng.rolling(10, min_periods=10).mean()
    r50 = rng.rolling(50, min_periods=50).mean()
    body_hi, body_lo = np.maximum(o, c), np.minimum(o, c)
    wick = pd.Series(np.where(rng > 0,
                              ((h - body_hi) + (body_lo - l)) / rng, np.nan))
    wick10 = wick.rolling(10, min_periods=1).mean()  # NaN (h==l) skipped
    rh = h.rolling(RANGE_LEN, min_periods=RANGE_LEN).max().shift(1)
    rl = l.rolling(RANGE_LEN, min_periods=RANGE_LEN).min().shift(1)

    # failed breakouts: close beyond own prior-20 range, then within next 3
    # completed candles a close STRICTLY back inside; event stamped at confirm.
    cv, rhv, rlv = c.values, rh.values, rl.values
    ev_up, ev_dn = np.zeros(n), np.zeros(n)
    for j in np.where(np.isfinite(rhv) & (cv > rhv))[0]:
        for k in range(j + 1, min(j + 4, n)):
            if rlv[j] < cv[k] < rhv[j]:
                ev_up[k] += 1
                break
    for j in np.where(np.isfinite(rlv) & (cv < rlv))[0]:
        for k in range(j + 1, min(j + 4, n)):
            if rlv[j] < cv[k] < rhv[j]:
                ev_dn[k] += 1
                break
    cnt_up = pd.Series(ev_up).rolling(FAIL_LOOKBACK, min_periods=1).sum()
    cnt_dn = pd.Series(ev_dn).rolling(FAIL_LOOKBACK, min_periods=1).sum()

    # D1 / H4 (resample H1 anchored 00:00; usable iff close_time <= H1 close)
    d1 = d1.copy()
    d1["close_time"] = d1["dt"] + pd.Timedelta(days=1)
    d1["ema200"] = d1["c"].ewm(span=200, adjust=False, min_periods=200).mean()
    key = h1["dt"].dt.floor("4h")
    g = h1.groupby(key)
    h4 = pd.DataFrame({"o": g["o"].first(), "h": g["h"].max(),
                       "l": g["l"].min(), "c": g["c"].last()}).reset_index()
    h4["close_time"] = h4["dt"] + pd.Timedelta(hours=4)
    h4["ema50"] = h4["c"].ewm(span=50, adjust=False, min_periods=50).mean()
    _, h4["atr14"] = sma_atr(h4["h"], h4["l"], h4["c"], 14)
    h4["adx14"] = wilder_adx(h4["h"], h4["l"], h4["c"], 14)

    if sym == "USOIL":
        spv = h1["spread_pts"].values * 0.001
        spv = np.where(spv > 0, spv, WTI_SPREAD_FALLBACK)
    else:
        spv = np.full(n, SPREAD_CM1[sym])

    return {"sym": sym, "h1": h1, "d1": d1, "h4": h4, "dt": dt, "n": n,
            "o": o.values, "h": h.values, "l": l.values, "c": cv,
            "tr": tr.values, "atr": atr.values, "atr_sma50": atr_sma50.values,
            "adx": adx.values, "bbw": bbw.values, "bbw_q25": bbw_q25.values,
            "r10": r10.values, "r50": r50.values, "wick10": wick10.values,
            "rh": rhv, "rl": rlv, "cnt_up": cnt_up.values,
            "cnt_dn": cnt_dn.values, "spread": spv,
            "idx": {pd.Timestamp(t): i for i, t in enumerate(dt)}}


# ----------------------------------------------------------------- scores

def scores_at(P: dict, i: int, side: int) -> dict:
    """All 5 scores for the signal candle i, straight from the spec text."""
    o, h, l, c = P["o"], P["h"], P["l"], P["c"]
    tc = pd.Timestamp(P["dt"][i]) + pd.Timedelta(hours=1)   # signal close time
    d1, h4 = P["d1"], P["h4"]
    di = int(np.searchsorted(d1["close_time"].values, np.datetime64(tc),
                             side="right")) - 1
    hi = int(np.searchsorted(h4["close_time"].values, np.datetime64(tc),
                             side="right")) - 1
    assert di >= 20 and hi >= 10, "insufficient D1/H4 history"
    D1C, D1E = d1["c"].iloc[di], d1["ema200"].iloc[di]
    D1E20 = d1["ema200"].iloc[di - 20]
    H4C, H4E = h4["c"].iloc[hi], h4["ema50"].iloc[hi]
    H4E10 = h4["ema50"].iloc[hi - 10]
    H4ATR, H4ADX = h4["atr14"].iloc[hi], h4["adx14"].iloc[hi]
    rh, rl = P["rh"][i], P["rl"][i]
    rsize, mid = rh - rl, (rh + rl) / 2.0
    c1 = c[i - 1]
    atr, atr1, atr3 = P["atr"][i], P["atr"][i - 1], P["atr"][i - 3]
    need = [D1C, D1E, D1E20, H4C, H4E, H4E10, H4ATR, H4ADX, rh, rl, c1, atr,
            atr1, atr3, P["atr_sma50"][i - 1], P["adx"][i], P["bbw"][i - 1],
            P["bbw_q25"][i - 1], P["r10"][i - 1], P["r50"][i - 1],
            P["wick10"][i]]
    assert all(np.isfinite(v) for v in need) and atr > 0, "NaN input at signal"

    bull = int(D1C > D1E) + int(D1E > D1E20) + int(H4C > H4E) \
        + int(H4E > H4E10) + int(c1 > mid)
    bear = int(D1C < D1E) + int(D1E < D1E20) + int(H4C < H4E) \
        + int(H4E < H4E10) + int(c1 < mid)
    chop = int(P["adx"][i] < 20) + int(H4ADX < 20) \
        + int(abs(H4E - H4E10) < 0.5 * H4ATR) \
        + int(P["cnt_up"][i] + P["cnt_dn"][i] >= 2) \
        + int(P["wick10"][i] > 0.55)
    comp_base = int(atr1 < P["atr_sma50"][i - 1]) + int(rsize < 3.0 * atr1) \
        + int(P["bbw"][i - 1] <= P["bbw_q25"][i - 1]) \
        + int(P["r10"][i - 1] < P["r50"][i - 1])
    comp = comp_base + (int(c1 >= rl + 0.65 * rsize) if side > 0
                        else int(c1 <= rl + 0.35 * rsize))
    hl = h[i] - l[i]
    tr_i = P["tr"][i]
    shared = int(tr_i >= 1.0 * atr) + int(atr > atr3)
    if side > 0:
        exp = int(c[i] > rh) + int(c[i] >= rh + 0.2 * atr) + shared \
            + int((c[i] - l[i]) >= 0.75 * hl)
        fake = int((h[i] - max(o[i], c[i])) > 0.4 * atr) \
            + int((c[i] - l[i]) < 0.5 * hl) + int(bull < bear) \
            + int(tr_i > 2.5 * atr) + int(P["cnt_up"][i] >= 2)
        buffer_ok = (c[i] - rh) >= BUFFER * atr
        trend = bull
    else:
        exp = int(c[i] < rl) + int(c[i] <= rl - 0.2 * atr) + shared \
            + int((h[i] - c[i]) >= 0.75 * hl)
        fake = int((min(o[i], c[i]) - l[i]) > 0.4 * atr) \
            + int((h[i] - c[i]) < 0.5 * hl) + int(bear < bull) \
            + int(tr_i > 2.5 * atr) + int(P["cnt_dn"][i] >= 2)
        buffer_ok = (rl - c[i]) >= BUFFER * atr
        trend = bear
    return {"bull": bull, "bear": bear, "trend": trend, "chop": chop,
            "comp": comp, "exp": exp, "fake": fake, "buffer_ok": bool(buffer_ok),
            "atr_sig": float(atr), "rh": float(rh), "rl": float(rl),
            "legal": bool(trend >= 3 and comp >= 3 and exp >= 3
                          and chop <= 2 and fake <= 2 and buffer_ok)}


# ----------------------------------------------------------------- exit walk

def walk(P: dict, entry_i: int, side: int, entry: float, sdist: float,
         boundary: float) -> dict:
    """My own pessimistic bar walk per SPEC 18/20/21/22 + ASSUMPTIONS sec 5."""
    o, h, l, c, dt, atr = P["o"], P["h"], P["l"], P["c"], P["dt"], P["atr"]
    n = P["n"]
    s = side
    stop = entry - s * sdist
    be = partial = touched1 = pending_ts = False
    ppx = pdt = None
    best = -np.inf
    px_be, px_p, px_1r = (entry + s * BE_R * sdist, entry + s * PARTIAL_R * sdist,
                          entry + s * 1.0 * sdist)

    def tight(new):
        nonlocal stop
        stop = max(stop, new) if s > 0 else min(stop, new)

    def reason():
        if partial:
            return "runner_trail" if (stop - entry) * s > 1e-9 else "partial+runner"
        if be and abs(stop - entry) <= 1e-9:
            return "be_stop"
        return "stop"

    def fin(px, when, why, j):
        r_leg = (px - entry) * s / sdist
        rg = (0.5 * ((ppx - entry) * s / sdist) + 0.5 * r_leg) if partial else r_leg
        return {"exit_px": px, "exit_dt": pd.Timestamp(when), "reason": why,
                "bars": j - entry_i, "partial": partial, "ppx": ppx, "pdt": pdt,
                "r_gross": rg}

    for j in range(entry_i, n):
        od, cd = pd.Timestamp(dt[j]), pd.Timestamp(dt[j]) + pd.Timedelta(hours=1)
        if pending_ts:
            return fin(o[j], od, "time_stop", j)
        # open gaps (order proven: open is the first print)
        if (o[j] - stop) * s <= 0:
            return fin(o[j], od, reason(), j)
        if not partial and (o[j] - px_p) * s >= 0:
            partial, ppx, pdt, be, touched1 = True, o[j], od, True, True
            tight(entry)
        if not be and (o[j] - px_be) * s >= 0:
            be, touched1 = True, True
            tight(entry)                       # live for the rest of this bar
        adverse = l[j] if s > 0 else h[j]
        fav = h[j] if s > 0 else l[j]
        # intra-bar stop FIRST (stop path wins every ambiguity)
        if (adverse - stop) * s <= 0:
            return fin(stop, cd, reason(), j)
        # intra-bar triggers arm with no same-bar benefit
        if not partial and (fav - px_p) * s >= 0:
            partial, ppx, pdt, be, touched1 = True, px_p, cd, True, True
            tight(entry)
        elif not be and (fav - px_be) * s >= 0:
            be, touched1 = True, True
            tight(entry)
        if (fav - px_1r) * s >= 0:
            touched1 = True
        # emergency failed-breakout exit at the CLOSE, only before +1.5R
        if not be and (c[j] - boundary) * s < 0:
            return fin(c[j], cd, "fakeout_exit", j)
        # runner trail at completed closes only
        if c[j] * s > best:
            best = c[j] * s
        if partial and np.isfinite(atr[j]):
            tight(best * s - s * TRAIL_MULT * atr[j])
            tight(entry)
        if (j - entry_i + 1) >= TIME_STOP and not touched1:
            pending_ts = True
    return fin(c[n - 1], pd.Timestamp(dt[n - 1]) + pd.Timedelta(hours=1),
               "end_of_data", n - 1)


# ----------------------------------------------------------------- cost / size

def cm2_r(sym, side, entry, sdist, entry_dt, exit_dt, partial, pdt, r_gross,
          spread_entry_bar):
    sp1 = spread_entry_bar
    sp2 = max(sp1, SPREAD_SNAPSHOT[sym])
    comm = COMMISSION_USD_PER_LOT.get(sym, 0.0) / USD_PER_UNIT[sym]
    fr = SWAP_FRAC_NIGHT[sym][0 if side > 0 else 1]
    legs = [(pdt, 0.5), (exit_dt, 0.5)] if partial else [(exit_dt, 1.0)]
    ent = pd.Timestamp(entry_dt).normalize()
    swap = 0.0
    for d, w in legs:
        nights = (pd.Timestamp(d).normalize() - ent).days
        if nights > 0:
            swap += w * (-(nights * fr * entry)) / sdist
    return r_gross - ((1.5 * sp2 + comm) / sdist + swap)


# ----------------------------------------------------------------- audit one

def approx(a, b, tol=1e-6):
    if pd.isna(a) and pd.isna(b):
        return True
    try:
        return bool(np.isclose(float(a), float(b), rtol=tol, atol=1e-9))
    except (TypeError, ValueError):
        return a == b


def audit(P: dict, df: pd.DataFrame, k: int) -> list[str]:
    """Returns list of violation strings (empty = fully reproduced)."""
    t = df.iloc[k]
    v = []
    side = 1 if t["side"] == "long" else -1
    i = P["idx"].get(pd.Timestamp(t["dt_signal"]))
    if i is None:
        return [f"signal candle {t['dt_signal']} not found in raw H1 data"]

    # 1. signal legality: five gates + buffer on the right candles
    try:
        sc = scores_at(P, i, side)
    except AssertionError as e:
        return [f"signal inputs invalid at {t['dt_signal']}: {e}"]
    for mine, col in [(sc["bull"], "bull_score"), (sc["bear"], "bear_score"),
                      (sc["chop"], "chop_score"), (sc["comp"], "comp_score"),
                      (sc["exp"], "exp_score"), (sc["fake"], "fake_score")]:
        if int(mine) != int(t[col]):
            v.append(f"score mismatch {col}: mine {mine} vs csv {t[col]}")
    if not sc["legal"]:
        v.append(f"SIGNAL NOT LEGAL by my scores: trend {sc['trend']} comp "
                 f"{sc['comp']} exp {sc['exp']} chop {sc['chop']} fake "
                 f"{sc['fake']} buffer_ok {sc['buffer_ok']}")
    net = sc["trend"] + sc["comp"] + sc["exp"] - sc["chop"] - sc["fake"]
    if int(net) != int(t["net_regime"]):
        v.append(f"net_regime mismatch: mine {net} vs csv {t['net_regime']}")

    # 2. entry at next H1 open + stop from signal-close ATR
    if i + 1 >= P["n"]:
        return v + ["no next bar for entry"]
    if pd.Timestamp(P["dt"][i + 1]) != pd.Timestamp(t["dt_entry"]):
        v.append(f"dt_entry mismatch: next bar {P['dt'][i + 1]} vs csv "
                 f"{t['dt_entry']}")
    if not approx(P["o"][i + 1], t["entry"]):
        v.append(f"entry != next H1 open: open {P['o'][i + 1]} vs csv "
                 f"{t['entry']}")
    sdist = STOP_MULT * sc["atr_sig"]
    if not approx(sc["atr_sig"], t["atr_signal"]):
        v.append(f"atr_signal mismatch: mine {sc['atr_sig']} vs csv "
                 f"{t['atr_signal']}")
    if not approx(sdist, t["stop_dist"]):
        v.append(f"stop_dist != 1.8x signal ATR: mine {sdist} vs csv "
                 f"{t['stop_dist']}")
    if not approx(t["entry"] - side * sdist, t["initial_stop"]):
        v.append(f"initial_stop mismatch: mine {t['entry'] - side * sdist} "
                 f"vs csv {t['initial_stop']}")

    # 3. exit path re-simulation (pessimistic)
    boundary = sc["rh"] if side > 0 else sc["rl"]
    w = walk(P, i + 1, side, float(t["entry"]), sdist, boundary)
    if w["reason"] != t["exit_reason"]:
        v.append(f"exit_reason mismatch: mine {w['reason']} vs csv "
                 f"{t['exit_reason']}")
    if not approx(w["exit_px"], t["exit_price"]):
        v.append(f"exit_price mismatch: mine {w['exit_px']} vs csv "
                 f"{t['exit_price']}")
    if w["exit_dt"] != pd.Timestamp(t["dt_exit"]):
        v.append(f"dt_exit mismatch: mine {w['exit_dt']} vs csv {t['dt_exit']}")
    if int(w["bars"]) != int(t["bars_held"]):
        v.append(f"bars_held mismatch: mine {w['bars']} vs csv {t['bars_held']}")
    if bool(w["partial"]) != (str(t["partial_fired"]) == "True"):
        v.append(f"partial_fired mismatch: mine {w['partial']} vs csv "
                 f"{t['partial_fired']}")
    if w["partial"] and not approx(w["ppx"], t["partial_px"]):
        v.append(f"partial_px mismatch: mine {w['ppx']} vs csv "
                 f"{t['partial_px']}")
    if not approx(w["r_gross"], float(t["r_gross"]), tol=1e-9):
        v.append(f"r_gross mismatch: mine {w['r_gross']:.10f} vs csv "
                 f"{float(t['r_gross']):.10f}")

    # 4. sizing + CM2 net R + booked pnl
    eq = float(t["equity_at_entry"])
    upu = USD_PER_UNIT[P["sym"]]
    ideal = eq * RISK_PCT / 100.0 / (sdist * upu)
    if ideal < VOL_MIN[P["sym"]] - 1e-12:
        v.append(f"trade should have been SKIPPED (ideal lot {ideal:.4f} < "
                 f"min {VOL_MIN[P['sym']]})")
    step = VOL_MIN[P["sym"]]
    lot = round(round(ideal / step) * step, 8)
    if not approx(lot, float(t["lot"])):
        v.append(f"lot mismatch: mine {lot} vs csv {t['lot']}")
    if not approx(lot * sdist * upu, float(t["risk_usd"]), tol=1e-6):
        v.append(f"risk_usd mismatch: mine {lot * sdist * upu} vs csv "
                 f"{t['risk_usd']}")
    r2 = cm2_r(P["sym"], side, float(t["entry"]), sdist,
               t["dt_entry"], w["exit_dt"], w["partial"], w["pdt"],
               w["r_gross"], float(P["spread"][i + 1]))
    if not approx(r2, float(t["r_cm2"]), tol=1e-7):
        v.append(f"r_cm2 mismatch: mine {r2:.8f} vs csv "
                 f"{float(t['r_cm2']):.8f}")
    if not approx(r2 * lot * sdist * upu, float(t["pnl_usd"]), tol=1e-5):
        v.append(f"pnl_usd mismatch: mine {r2 * lot * sdist * upu:.4f} vs "
                 f"csv {t['pnl_usd']}")

    # 5. slot legality: flat at signal; 3-loser pause honored
    if k > 0:
        prev = df.iloc[k - 1]
        sig_close = pd.Timestamp(t["dt_signal"]) + pd.Timedelta(hours=1)
        if pd.Timestamp(prev["dt_exit"]) > sig_close:
            v.append(f"OVERLAP: previous trade exited {prev['dt_exit']} "
                     f"AFTER this signal close {sig_close}")
    if k >= 3:
        last3 = df.iloc[k - 3:k]["r_gross"].astype(float)
        if (last3 < 0).all():
            prev = df.iloc[k - 1]
            # exit bar index: close-stamped exits are open+1h, open-stamped not
            ex = pd.Timestamp(prev["dt_exit"])
            je = P["idx"].get(ex - pd.Timedelta(hours=1))
            if je is None:
                je = P["idx"].get(ex)
            if je is not None and i - je < 21:
                v.append(f"PAUSE VIOLATION: 3 straight losers ended bar {je} "
                         f"({prev['dt_exit']}) but signal taken at bar {i} "
                         f"(gap {i - je} < 21)")
    return v


# ----------------------------------------------------------------- sampling

STRATA = [  # (symbol, side, exit_reason) -- >=4 symbols, both sides, all reasons
    ("XAUUSD", "long", "stop"), ("XAUUSD", "short", "runner_trail"),
    ("BTCUSD", "long", "fakeout_exit"), ("BTCUSD", "short", "be_stop"),
    ("NAS100", "long", "time_stop"), ("NAS100", "short", "stop"),
    ("US500", "long", "runner_trail"), ("US500", "short", "fakeout_exit"),
    ("USOIL", "long", "partial+runner"), ("USOIL", "short", "time_stop"),
    ("GBPJPY", "long", "be_stop"), ("EURUSD", "short", "runner_trail"),
]


def main():
    rng = np.random.default_rng(20260702)
    picks = []
    dfs = {}
    for sym in sorted({s for s, _, _ in STRATA}):
        dfs[sym] = pd.read_csv(OUT / f"trades_{sym}_A_CM2_0.25pct.csv")
    for sym, side, reason in STRATA:
        df = dfs[sym]
        m = df[(df["side"] == side) & (df["exit_reason"] == reason)]
        if len(m) == 0:
            m = df[df["exit_reason"] == reason]        # fallback: drop side
        if len(m) == 0:
            m = df[df["side"] == side]                 # fallback: drop reason
        k = int(m.index[rng.integers(len(m))])
        picks.append((sym, k))

    total_viol = 0
    reproduced = 0
    prepared = {}
    for sym, k in picks:
        if sym not in prepared:
            print(f"-> loading raw data for {sym} ...")
            prepared[sym] = prepare(sym)
        t = dfs[sym].iloc[k]
        tag = (f"{sym} row {k}: {t['side']} sig {t['dt_signal']} -> "
               f"{t['exit_reason']} @ {t['dt_exit']} r_gross "
               f"{float(t['r_gross']):+.3f}")
        viol = audit(prepared[sym], dfs[sym], k)
        if viol:
            total_viol += len(viol)
            print(f"[VIOLATION] {tag}")
            for x in viol:
                print(f"    - {x}")
        else:
            reproduced += 1
            print(f"[OK]        {tag}")

    print()
    print(f"-> {reproduced}/12 trades fully reproduced from raw candles; "
          f"{total_viol} violation(s)")
    sys.exit(0 if total_viol == 0 else 1)


if __name__ == "__main__":
    main()
