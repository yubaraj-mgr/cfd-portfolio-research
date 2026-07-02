#!/usr/bin/env python
"""H1 Compression Breakout Runner v1.0 -- spec-exact backtest engine.

BINDING CONTRACT: research/breakout_runner/SPEC.md (user spec, verbatim). This engine
implements the spec EXACTLY -- no added indicators, no optimization. House honesty
conventions (2026-07-02 re-cost) OVERLAY the execution model:
  - signals only on COMPLETED candles; entry at next H1 open (Version A);
  - exit checks run on the ENTRY bar too; a bar OPENING beyond a stop fills at the OPEN;
  - same-bar ambiguity resolved PESSIMISTICALLY (stop-first); an intra-bar trigger arms
    its stop change with no same-bar benefit unless bar structure proves order
    (open-gap triggers ARE order-proven: the open is the first print of the bar);
  - swap = SWAP_FRAC_NIGHT convention from portfolio_backtest_full.py
    (calendar nights x fraction-of-price, scale-free).
Every judgment call is documented in research/breakout_runner/ASSUMPTIONS.md.

Usage:
  python engine.py run --symbol XAUUSD --version A --cost CM2 --risk 0.25
  python engine.py portfolio --version A --cost CM2 --risk 0.25
  python engine.py selftest          (H4 resampler cross-check vs BTCUSD.a_H4.csv)
Outputs: research/breakout_runner/out/trades_{...}.csv + summary_{...}.json
"""
from __future__ import annotations

import argparse
import json
from collections import deque
from dataclasses import dataclass, asdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DUKA = ROOT / "research" / "dukascopy" / "data"
WTID = ROOT / "research" / "diversifier" / "commodity_deep_data"
BB_DIR = ROOT / "data" / "mt5_broker_blackbull"
OUT = Path(__file__).resolve().parent / "out"

EQUITY0 = 12_000.0
JPY_USD = 145.0          # fixed USDJPY for JPY-quote tick-value conversion (pbf convention)

# Spec section 24 tie order
TIE_ORDER = ["XAUUSD", "BTCUSD", "NAS100", "US500", "USOIL", "USDJPY", "GBPJPY", "EURUSD"]
TIE_IDX = {s: i for i, s in enumerate(TIE_ORDER)}

DATA_SYMBOL = {  # spec symbol -> data file symbol
    "XAUUSD": "XAUUSD.a", "BTCUSD": "BTCUSD.a", "NAS100": "USTEC.a", "US500": "US500.a",
    "USOIL": "WTI", "USDJPY": "USDJPY.a", "GBPJPY": "GBPJPY.a", "EURUSD": "EURUSD.a",
}

# USD P&L per 1.0 price-unit move per 1.0 lot (blackbull_universe.csv contract specs;
# JPY-quote pairs converted at fixed USDJPY=145 -- see ASSUMPTIONS.md)
USD_PER_UNIT = {
    "XAUUSD": 100.0, "BTCUSD": 1.0, "NAS100": 1.0, "US500": 1.0, "USOIL": 1.0,
    "USDJPY": 100000.0 / JPY_USD, "GBPJPY": 100000.0 / JPY_USD, "EURUSD": 100000.0,
}
VOL_MIN = {"XAUUSD": 0.01, "BTCUSD": 0.01, "NAS100": 0.1, "US500": 0.1, "USOIL": 1.0,
           "USDJPY": 0.01, "GBPJPY": 0.01, "EURUSD": 0.01}
VOL_STEP = dict(VOL_MIN)  # step == min for all 8 (blackbull_universe.csv)

# CM1 spread (price units): house-measured real spreads (pbf SPREAD_PRICE, gold re-cost
# 0.19 2026-07-01). USOIL = per-entry-bar SPREAD column (None => per-bar, see loader).
SPREAD_CM1 = {"XAUUSD": 0.19, "BTCUSD": 12.05, "NAS100": 0.97, "US500": 0.41,
              "USOIL": None, "USDJPY": 0.002, "GBPJPY": 0.009, "EURUSD": 0.00003}
WTI_SPREAD_FALLBACK = 0.050   # median of nonzero SPREAD col (50 pts x 0.001)

# Current BlackBull snapshot spread (blackbull_universe.csv spread_pts x point);
# 0-entries fall back to CM1. CM2 uses max(CM1, snapshot).
SPREAD_SNAPSHOT = {"XAUUSD": 0.20, "BTCUSD": 12.0, "NAS100": 2.0, "US500": 1.12,
                   "USOIL": 0.12, "USDJPY": 0.001, "GBPJPY": 0.009, "EURUSD": 0.00003}

COMMISSION_USD_PER_LOT = {"USDJPY": 7.0, "GBPJPY": 7.0, "EURUSD": 7.0}  # round-trip, pbf conv.

# (long, short) fraction-of-price per calendar night, SIGNED as broker pays it
# (negative = you PAY). Copied verbatim from portfolio_backtest_full.SWAP_FRAC_NIGHT.
SWAP_FRAC_NIGHT = {
    "EURUSD": (-6.399e-05, +1.578e-05),
    "USDJPY": (+3.809e-05, -1.031e-04),
    "GBPJPY": (+3.346e-05, -1.041e-04),
    "XAUUSD": (-1.572e-04, +6.074e-05),
    "US500":  (-8.243e-06, +1.574e-06),
    "NAS100": (-2.080e-04, +3.971e-05),
    "BTCUSD": (-2.515e-04, -1.078e-04),
    "USOIL":  (-3.581e-05, -7.073e-05),
}

COST_MODELS = ("CM0", "CM1", "CM2", "CM3")


@dataclass
class Params:
    """Spec defaults. Only section-28 robustness knobs are exposed."""
    range_len: int = 20        # sec 7 (also drives failed-breakout ranges)
    stop_mult: float = 1.8     # sec 18
    buffer: float = 0.2        # sec 14/15 entry-rule breakout buffer (x ATR)
    comp_mult: float = 3.0     # sec 11 item 2 (range < comp_mult x ATR)
    time_stop: int = 8         # sec 22 (0 = none)
    # fixed by spec (not knobs):
    be_r: float = 1.5
    partial_r: float = 3.0
    trail_mult: float = 2.5
    fail_lookback: int = 48
    pause_losers: int = 3
    pause_bars: int = 20

    def tag(self) -> str:
        base = Params()
        bits = []
        for k in ("range_len", "stop_mult", "buffer", "comp_mult", "time_stop"):
            if getattr(self, k) != getattr(base, k):
                bits.append(f"{k}{getattr(self, k)}")
        return ("_" + "-".join(bits)) if bits else ""


# ------------------------------------------------------------------ data loading

def _read_mt_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip("<>").upper() for c in df.columns]
    df["dt"] = pd.to_datetime(df["DATE"] + " " + df["TIME"], format="%Y.%m.%d %H:%M:%S")
    out = pd.DataFrame({
        "dt": df["dt"],
        "o": pd.to_numeric(df["OPEN"]), "h": pd.to_numeric(df["HIGH"]),
        "l": pd.to_numeric(df["LOW"]), "c": pd.to_numeric(df["CLOSE"]),
        "spread_pts": pd.to_numeric(df.get("SPREAD", 0), errors="coerce").fillna(0),
    })
    return out.sort_values("dt").drop_duplicates("dt").reset_index(drop=True)


def _trim_nonhourly_head(df: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """BTCUSD.a_H1.csv is DAILY-granularity until ~2023-06 (data-vendor artifact).
    Trim the leading stretch: keep from the first bar where >=90% of the next 200
    bar-gaps are exactly 1h (normal weekend/session gaps stay under the 10%)."""
    gap = df["dt"].diff().dt.total_seconds().fillna(3600.0).values
    is_h = (gap == 3600.0).astype(float)
    n = len(df)
    win = min(200, max(n, 1))
    frac = pd.Series(is_h[::-1]).rolling(win, min_periods=1).mean().values[::-1]
    ok = np.where(frac >= 0.9)[0]
    if len(ok) == 0:
        raise ValueError("no sustained hourly stretch found")
    i0 = int(ok[0])
    note = ""
    if i0 > 0:
        note = (f"trimmed {i0} leading non-hourly bars "
                f"({df['dt'].iloc[0]} .. {df['dt'].iloc[i0 - 1]})")
        df = df.iloc[i0:].reset_index(drop=True)
    return df, note


def _wilder_adx(h: pd.Series, l: pd.Series, c: pd.Series, n: int = 14) -> pd.Series:
    up, dn = h.diff(), -l.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=h.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=h.index)
    pc = c.shift(1)
    tr = pd.concat([(h - l), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    rma = lambda s: s.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    atr = rma(tr)
    pdi = 100 * rma(pdm) / atr
    mdi = 100 * rma(mdm) / atr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return rma(dx)


def _atr_sma(h: pd.Series, l: pd.Series, c: pd.Series, n: int = 14) -> pd.Series:
    pc = c.shift(1)
    tr = pd.concat([(h - l), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=n).mean()


def build_h4(h1: pd.DataFrame) -> pd.DataFrame:
    """Resample H1 -> H4 anchored to 00:00 server time. An H4 bar is usable only once
    its grid close time (open+4h) has passed -- conservative on short sessions."""
    key = h1["dt"].dt.floor("4h")
    g = h1.groupby(key)
    h4 = pd.DataFrame({
        "o": g["o"].first(), "h": g["h"].max(), "l": g["l"].min(), "c": g["c"].last(),
    }).reset_index().rename(columns={"dt": "dt"})
    h4["close_time"] = h4["dt"] + pd.Timedelta(hours=4)
    h4["ema50"] = h4["c"].ewm(span=50, adjust=False, min_periods=50).mean()
    h4["atr14"] = _atr_sma(h4["h"], h4["l"], h4["c"], 14)
    h4["adx14"] = _wilder_adx(h4["h"], h4["l"], h4["c"], 14)
    return h4


def load_symbol(sym: str) -> dict:
    ds = DATA_SYMBOL[sym]
    if ds == "WTI":
        h1 = _read_mt_csv(WTID / "WTI_H1.csv")
        d1 = _read_mt_csv(WTID / "WTI_Daily.csv")
    else:
        h1 = _read_mt_csv(DUKA / f"{ds}_H1.csv")
        d1 = _read_mt_csv(DUKA / f"{ds}_Daily.csv")
    h1, trim_note = _trim_nonhourly_head(h1)

    d1["close_time"] = d1["dt"] + pd.Timedelta(days=1)
    d1["ema200"] = d1["c"].ewm(span=200, adjust=False, min_periods=200).mean()
    h4 = build_h4(h1)

    # per-bar CM1 spread for USOIL (real SPREAD column, point=0.001); constant otherwise
    if sym == "USOIL":
        sp = h1["spread_pts"].values * 0.001
        sp = np.where(sp > 0, sp, WTI_SPREAD_FALLBACK)
    else:
        sp = np.full(len(h1), SPREAD_CM1[sym], dtype=float)

    return {"sym": sym, "h1": h1, "d1": d1, "h4": h4, "spread_cm1": sp,
            "trim_note": trim_note}


def load_m15(sym: str) -> pd.DataFrame | None:
    ds = DATA_SYMBOL[sym]
    cands = [DUKA / f"{ds}_M15.csv", BB_DIR / f"{ds}_M15_bb.csv", BB_DIR / f"{ds}_M15.csv"]
    for p in cands:
        if p.exists():
            return _read_mt_csv(p)
    return None


# ------------------------------------------------------------------ signal computation

def compute_signals(sd: dict, p: Params) -> dict:
    """All scores at the H1 signal-candle close, spec sections 7-15. Returns arrays
    aligned to h1 index. NO lookahead: D1/H4 via close_time <= h1 signal close."""
    h1 = sd["h1"]
    o = h1["o"].values; h = h1["h"].values; l = h1["l"].values; c = h1["c"].values
    dt = h1["dt"].values
    n = len(h1)
    tc = dt + np.timedelta64(1, "h")          # H1 signal close time

    pc = np.concatenate([[np.nan], c[:-1]])
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    atr = pd.Series(tr).rolling(14, min_periods=14).mean().values
    atr_sma50 = pd.Series(atr).rolling(50, min_periods=50).mean().values
    adx = _wilder_adx(h1["h"], h1["l"], h1["c"], 14).values

    sma20 = pd.Series(c).rolling(20, min_periods=20).mean()
    std20 = pd.Series(c).rolling(20, min_periods=20).std(ddof=0)
    bbw = ((4.0 * std20) / sma20).values            # (upper-lower)/middle
    bbw_q25 = pd.Series(bbw).rolling(100, min_periods=100).quantile(0.25).values

    rng = pd.Series(h - l)
    r10 = rng.rolling(10, min_periods=10).mean().values
    r50 = rng.rolling(50, min_periods=50).mean().values

    body_hi = np.maximum(o, c); body_lo = np.minimum(o, c)
    hl = h - l
    with np.errstate(invalid="ignore", divide="ignore"):
        wick = np.where(hl > 0, ((h - body_hi) + (body_lo - l)) / hl, np.nan)
    wick10 = pd.Series(wick).rolling(10, min_periods=1).mean().values  # skips h==l candles

    # prior N-hour range EXCLUDING the signal candle (sec 7)
    rh = pd.Series(h).rolling(p.range_len, min_periods=p.range_len).max().shift(1).values
    rl = pd.Series(l).rolling(p.range_len, min_periods=p.range_len).min().shift(1).values
    rsize = rh - rl
    mid = (rh + rl) / 2.0

    # failed breakouts (sec 10 def): close beyond prior range, then a close back
    # strictly INSIDE that old range within the next 3 completed candles. Event is
    # timestamped at the CONFIRMING candle (when it becomes knowable).
    ev_up = np.zeros(n); ev_dn = np.zeros(n)
    up_idx = np.where(np.isfinite(rh) & (c > rh))[0]
    dn_idx = np.where(np.isfinite(rl) & (c < rl))[0]
    for j in up_idx:
        for k in range(j + 1, min(j + 4, n)):
            if rl[j] < c[k] < rh[j]:
                ev_up[k] += 1
                break
    for j in dn_idx:
        for k in range(j + 1, min(j + 4, n)):
            if rl[j] < c[k] < rh[j]:
                ev_dn[k] += 1
                break
    cnt_up = pd.Series(ev_up).rolling(p.fail_lookback, min_periods=1).sum().values
    cnt_dn = pd.Series(ev_dn).rolling(p.fail_lookback, min_periods=1).sum().values

    # ---- multi-TF mapping (zero lookahead: usable iff close_time <= signal close)
    d1 = sd["d1"]; h4 = sd["h4"]
    d1_ct = d1["close_time"].values; h4_ct = h4["close_time"].values
    d1i = np.searchsorted(d1_ct, tc, side="right") - 1
    h4i = np.searchsorted(h4_ct, tc, side="right") - 1
    d1_c = d1["c"].values; d1_e = d1["ema200"].values
    h4_c = h4["c"].values; h4_e = h4["ema50"].values
    h4_atr = h4["atr14"].values; h4_adx = h4["adx14"].values

    d1_ok = d1i >= 20
    h4_ok = h4i >= 10
    d1cl = np.clip(d1i, 0, len(d1_c) - 1); h4cl = np.clip(h4i, 0, len(h4_c) - 1)
    D1C = d1_c[d1cl]; D1E = d1_e[d1cl]; D1E20 = d1_e[np.clip(d1cl - 20, 0, None)]
    H4C = h4_c[h4cl]; H4E = h4_e[h4cl]; H4E10 = h4_e[np.clip(h4cl - 10, 0, None)]
    H4ATR = h4_atr[h4cl]; H4ADX = h4_adx[h4cl]

    prev = lambda a: np.concatenate([[np.nan], a[:-1]])            # value at i-1
    prev3 = lambda a: np.concatenate([[np.nan] * 3, a[:-3]])       # value at i-3
    c1 = prev(c); atr1 = prev(atr); atrs1 = prev(atr_sma50)
    bbw1 = prev(bbw); q25_1 = prev(bbw_q25); r10_1 = prev(r10); r50_1 = prev(r50)
    atr3 = prev3(atr)

    with np.errstate(invalid="ignore"):
        # sec 8/9 trend
        bull = (d1_ok & (D1C > D1E)).astype(int) + (d1_ok & (D1E > D1E20)).astype(int) \
             + (h4_ok & (H4C > H4E)).astype(int) + (h4_ok & (H4E > H4E10)).astype(int) \
             + (c1 > mid).astype(int)
        bear = (d1_ok & (D1C < D1E)).astype(int) + (d1_ok & (D1E < D1E20)).astype(int) \
             + (h4_ok & (H4C < H4E)).astype(int) + (h4_ok & (H4E < H4E10)).astype(int) \
             + (c1 < mid).astype(int)
        # sec 10 chop (side-neutral)
        chop = (adx < 20).astype(int) + (H4ADX < 20).astype(int) \
             + (np.abs(H4E - H4E10) < 0.5 * H4ATR).astype(int) \
             + ((cnt_up + cnt_dn) >= 2).astype(int) + (wick10 > 0.55).astype(int)
        # sec 11 compression (all values from BEFORE the breakout candle)
        comp_base = (atr1 < atrs1).astype(int) + (rsize < p.comp_mult * atr1).astype(int) \
                  + (bbw1 <= q25_1).astype(int) + (r10_1 < r50_1).astype(int)
        comp_l = comp_base + (c1 >= rl + 0.65 * rsize).astype(int)
        comp_s = comp_base + (c1 <= rl + 0.35 * rsize).astype(int)
        # sec 12 expansion (on the breakout candle; ATR at signal close)
        exp_shared = (tr >= 1.0 * atr).astype(int) + (atr > atr3).astype(int)
        exp_l = (c > rh).astype(int) + (c >= rh + 0.2 * atr).astype(int) + exp_shared \
              + ((c - l) >= 0.75 * hl).astype(int)
        exp_s = (c < rl).astype(int) + (c <= rl - 0.2 * atr).astype(int) + exp_shared \
              + ((h - c) >= 0.75 * hl).astype(int)
        # sec 13 fakeout risk
        fake_l = ((h - body_hi) > 0.4 * atr).astype(int) + ((c - l) < 0.5 * hl).astype(int) \
               + (bull < bear).astype(int) + (tr > 2.5 * atr).astype(int) \
               + (cnt_up >= 2).astype(int)
        fake_s = ((body_lo - l) > 0.4 * atr).astype(int) + ((h - c) < 0.5 * hl).astype(int) \
               + (bear < bull).astype(int) + (tr > 2.5 * atr).astype(int) \
               + (cnt_dn >= 2).astype(int)

        valid = (d1_ok & h4_ok
                 & np.isfinite(atr) & np.isfinite(atr1) & np.isfinite(atr3)
                 & np.isfinite(atrs1) & np.isfinite(adx) & np.isfinite(bbw1)
                 & np.isfinite(q25_1) & np.isfinite(rh) & np.isfinite(rl)
                 & np.isfinite(r10_1) & np.isfinite(r50_1) & np.isfinite(wick10)
                 & np.isfinite(H4ATR) & np.isfinite(H4ADX) & np.isfinite(H4E)
                 & np.isfinite(H4E10) & np.isfinite(D1E) & np.isfinite(D1E20)
                 & (atr > 0))
        # sec 14/15 final entry rules
        sig_l = valid & (bull >= 3) & (comp_l >= 3) & (exp_l >= 3) & (chop <= 2) \
              & (fake_l <= 2) & ((c - rh) >= p.buffer * atr)
        sig_s = valid & (bear >= 3) & (comp_s >= 3) & (exp_s >= 3) & (chop <= 2) \
              & (fake_s <= 2) & ((rl - c) >= p.buffer * atr)

    return {"o": o, "h": h, "l": l, "c": c, "dt": dt, "tc": tc, "atr": atr, "n": n,
            "rh": rh, "rl": rl, "bull": bull, "bear": bear, "chop": chop,
            "comp_l": comp_l, "comp_s": comp_s, "exp_l": exp_l, "exp_s": exp_s,
            "fake_l": fake_l, "fake_s": fake_s, "sig_l": sig_l, "sig_s": sig_s,
            "spread_cm1": sd["spread_cm1"]}


# ------------------------------------------------------------------ position mechanics

def open_position(sym: str, sg: dict, sig_i: int, entry_i: int, side: int,
                  entry_px: float, entry_dt, equity: float, risk_pct: float,
                  p: Params, version: str) -> dict | None:
    """Sizes on the POSITION (broker lot rounding to NEAREST step; ideal<min => skip)."""
    atr_sig = float(sg["atr"][sig_i])
    sdist = p.stop_mult * atr_sig
    if not np.isfinite(sdist) or sdist <= 0:
        return None
    risk_usd = equity * risk_pct / 100.0
    upu = USD_PER_UNIT[sym]
    lot_ideal = risk_usd / (sdist * upu)
    if lot_ideal < VOL_MIN[sym] - 1e-12:
        return None  # spec sec 19: below broker minimum -> SKIP
    step = VOL_STEP[sym]
    lot = round(lot_ideal / step) * step
    lot = round(lot, 8)
    risk_actual = lot * sdist * upu
    boundary = float(sg["rh"][sig_i]) if side > 0 else float(sg["rl"][sig_i])
    return {
        "sym": sym, "version": version, "side": side, "sig_i": sig_i, "entry_i": entry_i,
        "entry_dt": entry_dt, "entry": float(entry_px), "sdist": float(sdist),
        "stop": float(entry_px) - side * sdist, "boundary": boundary,
        "be_armed": False, "partial_done": False, "partial_px": np.nan, "partial_dt": None,
        "touched_1r": False, "pending_ts": False, "best_close": -np.inf,
        "lot": lot, "risk_usd": risk_actual, "risk_pct": risk_pct, "eq_at_entry": equity,
        "atr_sig": atr_sig,
        "spread_cm1": float(sg["spread_cm1"][entry_i]),
        "scores": {k: int(sg[k][sig_i]) for k in
                   ("bull", "bear", "chop", "comp_l", "comp_s", "exp_l", "exp_s",
                    "fake_l", "fake_s")},
        "dt_signal": sg["dt"][sig_i],
    }


def _tighten(pos: dict, new_stop: float) -> None:
    s = pos["side"]
    pos["stop"] = max(pos["stop"], new_stop) if s > 0 else min(pos["stop"], new_stop)


def _stop_reason(pos: dict) -> str:
    s = pos["side"]; e = pos["entry"]
    if pos["partial_done"]:
        return "runner_trail" if (pos["stop"] - e) * s > 1e-9 else "partial+runner"
    if pos["be_armed"] and abs(pos["stop"] - e) <= 1e-9:
        return "be_stop"
    return "stop"


def step_position(pos: dict, sg: dict, j: int, p: Params) -> dict | None:
    """Process H1 bar j for an open position. Returns closed-trade dict or None.
    Order of operations documented in ASSUMPTIONS.md (pessimistic same-bar rules)."""
    o = float(sg["o"][j]); h = float(sg["h"][j]); l = float(sg["l"][j])
    c = float(sg["c"][j]); s = pos["side"]; e = pos["entry"]; sd = pos["sdist"]
    bar_open_dt = sg["dt"][j]
    bar_close_dt = sg["dt"][j] + np.timedelta64(1, "h")
    entry_bar = (j == pos["entry_i"])
    px_be = e + s * p.be_r * sd
    px_p = e + s * p.partial_r * sd

    def close_all(price: float, dt_, reason: str) -> dict:
        r_leg = (price - e) * s / sd
        if pos["partial_done"]:
            r_partial = (pos["partial_px"] - e) * s / sd
            r_gross = 0.5 * r_partial + 0.5 * r_leg
        else:
            r_gross = r_leg
        return {**{k: pos[k] for k in ("sym", "version", "side", "entry_dt", "entry",
                                       "sdist", "lot", "risk_usd", "risk_pct",
                                       "eq_at_entry", "atr_sig", "spread_cm1",
                                       "dt_signal", "partial_done", "partial_px",
                                       "partial_dt")},
                "initial_stop": e - s * sd, "exit_px": price, "exit_dt": dt_,
                "exit_reason": reason, "bars_held": j - pos["entry_i"],
                "r_gross": r_gross, "exit_i": j, "scores": pos["scores"]}

    def do_partial(price: float, dt_) -> None:
        pos["partial_done"] = True
        pos["partial_px"] = price
        pos["partial_dt"] = dt_
        pos["be_armed"] = True
        pos["touched_1r"] = True
        _tighten(pos, e)  # runner floor = breakeven

    # A. pending time stop -> exit at this bar's OPEN
    if pos["pending_ts"]:
        return close_all(o, bar_open_dt, "time_stop")

    # B/C. open-gap checks (order proven: the open is the bar's first print).
    # Skipped on a Version-B entry bar (its open predates the M15 entry).
    if not (entry_bar and pos["version"] == "B"):
        if (o - pos["stop"]) * s <= 0:
            return close_all(o, bar_open_dt, _stop_reason(pos))
        if not pos["partial_done"] and (o - px_p) * s >= 0:
            do_partial(o, bar_open_dt)          # gapped beyond +3R: fill half at open
        if not pos["be_armed"] and (o - px_be) * s >= 0:
            pos["be_armed"] = True; pos["touched_1r"] = True
            _tighten(pos, e)                    # BE stop live for the rest of this bar

    adverse = l if s > 0 else h
    fav = h if s > 0 else l

    # D1. intra-bar stop check FIRST (pessimistic: stop-path wins every ambiguity)
    if (adverse - pos["stop"]) * s <= 0:
        return close_all(pos["stop"], bar_close_dt, _stop_reason(pos))

    # D2. triggers observed intra-bar arm from now on, no same-bar stop benefit
    if not pos["partial_done"] and (fav - px_p) * s >= 0:
        do_partial(e + s * p.partial_r * sd, bar_close_dt)
    elif not pos["be_armed"] and (fav - px_be) * s >= 0:
        pos["be_armed"] = True; pos["touched_1r"] = True
        _tighten(pos, e)                        # takes effect from the NEXT bar's checks
    if (fav - (e + s * 1.0 * sd)) * s >= 0:
        pos["touched_1r"] = True                # sec 22 +1R touch test

    # D3. emergency failed-breakout exit at CLOSE, only before +1.5R was reached
    # (a same-bar +1.5R touch precedes the close by construction -> suppresses it)
    if not pos["be_armed"] and (c - pos["boundary"]) * s < 0:
        return close_all(c, bar_close_dt, "fakeout_exit")

    # D4. runner trail, updated only at completed H1 closes, never loosened
    sc = c * s
    if sc > pos["best_close"]:
        pos["best_close"] = sc
    if pos["partial_done"]:
        atr_now = float(sg["atr"][j])
        if np.isfinite(atr_now):
            cand = pos["best_close"] * s - s * p.trail_mult * atr_now
            _tighten(pos, cand)
        _tighten(pos, e)

    # D5. time-stop arming: 8 completed candles since entry (entry bar counts)
    if p.time_stop and (j - pos["entry_i"] + 1) >= p.time_stop and not pos["touched_1r"]:
        pos["pending_ts"] = True
    return None


# ------------------------------------------------------------------ costs

def trade_costs(t: dict) -> dict:
    """All cost models on the POSITION. Round-trip spread/commission/slippage on total
    volume; swap per leg (0.5 weight each when the partial fired), scale-free pbf conv."""
    sym = t["sym"]; sd = t["sdist"]; s = "long" if t["side"] > 0 else "short"
    sp1 = t["spread_cm1"]
    comm = COMMISSION_USD_PER_LOT.get(sym, 0.0) / USD_PER_UNIT[sym]  # price units/lot RT
    sp2 = max(sp1, SPREAD_SNAPSHOT[sym])

    fr = SWAP_FRAC_NIGHT[sym][0 if t["side"] > 0 else 1]
    legs = []
    if t["partial_done"] and t["partial_dt"] is not None:
        legs = [(t["partial_dt"], 0.5), (t["exit_dt"], 0.5)]
    else:
        legs = [(t["exit_dt"], 1.0)]
    swap_r = 0.0
    ent = pd.Timestamp(t["entry_dt"]).normalize()
    for dt_, w in legs:
        nights = (pd.Timestamp(dt_).normalize() - ent).days
        if nights > 0:
            swap_r += w * (-(nights * fr * t["entry"])) / sd

    cm1 = (sp1 + comm) / sd + swap_r
    cm1_ns = (sp1 + comm) / sd
    cm2 = (1.5 * sp2 + comm) / sd + swap_r        # spread + 0.5xspread slippage
    cm3 = (3.0 * sp2 + comm) / sd + swap_r        # 2x spread + 2x slippage
    rg = t["r_gross"]
    return {"r_cm0": rg, "r_cm1": rg - cm1, "r_cm1_noswap": rg - cm1_ns,
            "r_cm2": rg - cm2, "r_cm3": rg - cm3}


def r_col(cost: str) -> str:
    return {"CM0": "r_cm0", "CM1": "r_cm1", "CM2": "r_cm2", "CM3": "r_cm3"}[cost]


# ------------------------------------------------------------------ M15 refinement (sec 17)

def m15_entry(m15: pd.DataFrame, tc, side: int, level: float, atr_sig: float,
              p: Params) -> tuple[float, object] | None:
    """Observe the next 4 completed M15 candles after the H1 signal close.
    Returns (entry_px, entry_dt) or None (skip). Decisions in ASSUMPTIONS.md."""
    dts = m15["dt"].values
    i0 = np.searchsorted(dts, tc, side="left")
    win_end = tc + np.timedelta64(1, "h")
    idx = [k for k in range(i0, min(i0 + 8, len(m15))) if dts[k] < win_end][:4]
    if not idx:
        return None
    s = side
    pb_ref = None  # trigger level: high of pullback candle (long) / low (short)
    for k in idx:
        o = float(m15["o"].iloc[k]); h = float(m15["h"].iloc[k])
        l = float(m15["l"].iloc[k]); c = float(m15["c"].iloc[k])
        fav = h if s > 0 else l
        near = l if s > 0 else h
        # (a) entry trigger vs the latest pullback candle's extreme
        if pb_ref is not None and (fav - pb_ref) * s > 0:
            px = o if (o - pb_ref) * s > 0 else pb_ref
            return px, dts[k] + np.timedelta64(15, "m")
        # (b) rule 1: any close back beyond the breakout level invalidates
        if (c - level) * s < 0:
            return None
        # (c) rule 2: pullback within 0.5 x H1 ATR14 of the level
        if (near - (level + s * 0.5 * atr_sig)) * s <= 0:
            pb_ref = h if s > 0 else l
    return None


# ------------------------------------------------------------------ single-symbol run

def simulate_symbol(sym: str, sg: dict, p: Params, version: str, cost: str,
                    risk_pct: float, start: pd.Timestamp, end: pd.Timestamp,
                    m15: pd.DataFrame | None) -> dict:
    n = sg["n"]; dt = sg["dt"]
    startable = (dt >= np.datetime64(start)) & (dt <= np.datetime64(end))
    trades = []; skips_minlot = 0; skips_m15 = 0; n_sig = 0
    pos = None; pending = None
    last3 = deque(maxlen=p.pause_losers); pause_until = -1
    equity = EQUITY0
    rc = r_col(cost)

    for j in range(n):
        if pending is not None and pending[0] == j:
            _, side, sig_i, epx, edt = pending
            pending = None
            if pos is None:
                px = float(sg["o"][j]) if version == "A" else epx
                pdt = dt[j] if version == "A" else edt
                cand = open_position(sym, sg, sig_i, j, side, px, pdt, equity,
                                     risk_pct, p, version)
                if cand is None:
                    skips_minlot += 1
                else:
                    pos = cand
        if pos is not None:
            done = step_position(pos, sg, j, p)
            if done is not None:
                done.update(trade_costs(done))
                done["pnl_usd"] = done[rc] * done["risk_usd"]
                equity += done["pnl_usd"]
                done["equity_after"] = equity
                trades.append(done)
                last3.append(done["r_gross"])
                if len(last3) == p.pause_losers and all(r < 0 for r in last3):
                    pause_until = j + p.pause_bars   # sec 23: ignore next 20 signal bars
                pos = None
        if pos is None and pending is None and startable[j] and j > pause_until \
                and j + 1 < n:
            side = 0
            if sg["sig_l"][j]:
                side = 1
            elif sg["sig_s"][j]:
                side = -1
            if side != 0:
                n_sig += 1
                if version == "A":
                    pending = (j + 1, side, j, None, None)
                else:
                    level = float(sg["rh"][j]) if side > 0 else float(sg["rl"][j])
                    got = m15_entry(m15, sg["tc"][j], side, level,
                                    float(sg["atr"][j]), p)
                    if got is None:
                        skips_m15 += 1
                    else:
                        pending = (j + 1, side, j, got[0], got[1])

    if pos is not None:
        j = n - 1
        r_leg = (float(sg["c"][j]) - pos["entry"]) * pos["side"] / pos["sdist"]
        done = {**{k: pos[k] for k in ("sym", "version", "side", "entry_dt", "entry",
                                       "sdist", "lot", "risk_usd", "risk_pct",
                                       "eq_at_entry", "atr_sig", "spread_cm1",
                                       "dt_signal", "partial_done", "partial_px",
                                       "partial_dt")},
                "initial_stop": pos["entry"] - pos["side"] * pos["sdist"],
                "exit_px": float(sg["c"][j]), "exit_dt": dt[j] + np.timedelta64(1, "h"),
                "exit_reason": "end_of_data", "bars_held": j - pos["entry_i"],
                "r_gross": (0.5 * ((pos["partial_px"] - pos["entry"]) * pos["side"]
                                   / pos["sdist"]) + 0.5 * r_leg)
                           if pos["partial_done"] else r_leg,
                "exit_i": j, "scores": pos["scores"]}
        done.update(trade_costs(done))
        done["pnl_usd"] = done[rc] * done["risk_usd"]
        equity += done["pnl_usd"]
        done["equity_after"] = equity
        trades.append(done)

    return {"trades": trades, "skips_minlot": skips_minlot, "skips_m15": skips_m15,
            "n_signals": n_sig, "equity_final": equity}


# ------------------------------------------------------------------ portfolio run (sec 24)

def simulate_portfolio(sgs: dict[str, dict], p: Params, version: str, cost: str,
                       risk_pct: float, start: pd.Timestamp, end: pd.Timestamp,
                       m15s: dict, max_open: int = 2, max_risk: float = 0.50) -> dict:
    rc = r_col(cost)
    syms = list(sgs)
    # key bars by int64 epoch-ns (mixed datetime64 units hash unreliably as dict keys)
    keys = {s: sgs[s]["dt"].astype("datetime64[ns]").astype(np.int64) for s in syms}
    ts_all = np.unique(np.concatenate([keys[s] for s in syms]))
    bar_at = {s: dict(zip(keys[s].tolist(), range(sgs[s]["n"]))) for s in syms}
    positions: dict[str, dict] = {}
    pendings: dict[str, tuple] = {}
    last3 = {s: deque(maxlen=p.pause_losers) for s in syms}
    pause_until = {s: -1 for s in syms}
    trades = []; skips_minlot = 0; skips_m15 = 0; skips_caps = 0; n_sig = 0
    equity = EQUITY0

    for ts in ts_all:
        tkey = int(ts)
        # 1. entries first, judged against positions open BEFORE this bar (conservative)
        cands = []
        for s in syms:
            j = bar_at[s].get(tkey)
            if j is None or s not in pendings or pendings[s][0] != j:
                continue
            cands.append((s, j) + pendings[s][1:])
        # drop consumed/expired pendings for symbols whose bar advanced past target
        for s in list(pendings):
            j = bar_at[s].get(tkey)
            if j is not None and pendings[s][0] <= j:
                del pendings[s]
        if cands:
            # rank: Net Regime Score desc, then spec tie order
            def net_of(cd):
                s, j, side, sig_i = cd[0], cd[1], cd[2], cd[3]
                g = sgs[s]
                tr_ = g["bull"][sig_i] if side > 0 else g["bear"][sig_i]
                cp = g["comp_l"][sig_i] if side > 0 else g["comp_s"][sig_i]
                ex = g["exp_l"][sig_i] if side > 0 else g["exp_s"][sig_i]
                fk = g["fake_l"][sig_i] if side > 0 else g["fake_s"][sig_i]
                return tr_ + cp + ex - g["chop"][sig_i] - fk
            cands.sort(key=lambda cd: (-net_of(cd), TIE_IDX[cd[0]]))
            for cd in cands:
                s, j, side, sig_i, epx, edt = cd
                if s in positions:
                    continue
                open_risk = sum(pp["risk_pct"] for pp in positions.values())
                if len(positions) >= max_open or open_risk + risk_pct > max_risk + 1e-9:
                    skips_caps += 1
                    continue
                g = sgs[s]
                px = float(g["o"][j]) if version == "A" else epx
                pdt = g["dt"][j] if version == "A" else edt
                cand = open_position(s, g, sig_i, j, side, px, pdt, equity,
                                     risk_pct, p, version)
                if cand is None:
                    skips_minlot += 1
                else:
                    positions[s] = cand
        # 2. bar management per symbol
        for s in syms:
            j = bar_at[s].get(tkey)
            if j is None:
                continue
            if s in positions:
                done = step_position(positions[s], sgs[s], j, p)
                if done is not None:
                    done.update(trade_costs(done))
                    done["pnl_usd"] = done[rc] * done["risk_usd"]
                    equity += done["pnl_usd"]
                    done["equity_after"] = equity
                    trades.append(done)
                    last3[s].append(done["r_gross"])
                    if len(last3[s]) == p.pause_losers and all(r < 0 for r in last3[s]):
                        pause_until[s] = j + p.pause_bars
                    del positions[s]
            # 3. signal detection at this bar's close
            g = sgs[s]
            if s in positions or s in pendings or j <= pause_until[s] or j + 1 >= g["n"]:
                continue
            if not (g["dt"][j] >= np.datetime64(start) and g["dt"][j] <= np.datetime64(end)):
                continue
            side = 1 if g["sig_l"][j] else (-1 if g["sig_s"][j] else 0)
            if side != 0:
                n_sig += 1
                if version == "A":
                    pendings[s] = (j + 1, side, j, None, None)
                else:
                    level = float(g["rh"][j]) if side > 0 else float(g["rl"][j])
                    got = m15_entry(m15s[s], g["tc"][j], side, level,
                                    float(g["atr"][j]), p)
                    if got is None:
                        skips_m15 += 1
                    else:
                        pendings[s] = (j + 1, side, j, got[0], got[1])

    # close stragglers at each symbol's last close
    for s, pos in list(positions.items()):
        g = sgs[s]; j = g["n"] - 1
        r_leg = (float(g["c"][j]) - pos["entry"]) * pos["side"] / pos["sdist"]
        done = {**{k: pos[k] for k in ("sym", "version", "side", "entry_dt", "entry",
                                       "sdist", "lot", "risk_usd", "risk_pct",
                                       "eq_at_entry", "atr_sig", "spread_cm1",
                                       "dt_signal", "partial_done", "partial_px",
                                       "partial_dt")},
                "initial_stop": pos["entry"] - pos["side"] * pos["sdist"],
                "exit_px": float(g["c"][j]), "exit_dt": g["dt"][j] + np.timedelta64(1, "h"),
                "exit_reason": "end_of_data", "bars_held": j - pos["entry_i"],
                "r_gross": (0.5 * ((pos["partial_px"] - pos["entry"]) * pos["side"]
                                   / pos["sdist"]) + 0.5 * r_leg)
                           if pos["partial_done"] else r_leg,
                "exit_i": j, "scores": pos["scores"]}
        done.update(trade_costs(done))
        done["pnl_usd"] = done[rc] * done["risk_usd"]
        equity += done["pnl_usd"]
        done["equity_after"] = equity
        trades.append(done)

    trades.sort(key=lambda t: pd.Timestamp(t["exit_dt"]))
    return {"trades": trades, "skips_minlot": skips_minlot, "skips_m15": skips_m15,
            "skips_caps": skips_caps, "n_signals": n_sig, "equity_final": equity}


# ------------------------------------------------------------------ reporting

def trades_frame(trades: list[dict]) -> pd.DataFrame:
    rows = []
    for t in trades:
        sc = t["scores"]
        long = t["side"] > 0
        tr_ = sc["bull"] if long else sc["bear"]
        cp = sc["comp_l"] if long else sc["comp_s"]
        ex = sc["exp_l"] if long else sc["exp_s"]
        fk = sc["fake_l"] if long else sc["fake_s"]
        rows.append({
            "dt_signal": pd.Timestamp(t["dt_signal"]),
            "dt_entry": pd.Timestamp(t["entry_dt"]),
            "dt_exit": pd.Timestamp(t["exit_dt"]),
            "side": "long" if long else "short",
            "entry": t["entry"], "initial_stop": t["initial_stop"],
            "exit_price": t["exit_px"], "exit_reason": t["exit_reason"],
            "bars_held": t["bars_held"],
            "bull_score": sc["bull"], "bear_score": sc["bear"], "chop_score": sc["chop"],
            "comp_score": cp, "exp_score": ex, "fake_score": fk,
            "net_regime": tr_ + cp + ex - sc["chop"] - fk,
            "r_gross": t["r_gross"], "r_cm1": t["r_cm1"],
            "r_cm1_noswap": t["r_cm1_noswap"], "r_cm2": t["r_cm2"], "r_cm3": t["r_cm3"],
            # extras (position accounting / audit)
            "symbol": t["sym"], "stop_dist": t["sdist"], "atr_signal": t["atr_sig"],
            "partial_fired": bool(t["partial_done"]),
            "partial_px": t["partial_px"], "lot": t["lot"],
            "risk_usd": t["risk_usd"], "equity_at_entry": t["eq_at_entry"],
            "pnl_usd": t["pnl_usd"], "equity_after": t["equity_after"],
        })
    return pd.DataFrame(rows)


def _metrics(r: pd.Series) -> dict:
    if len(r) == 0:
        return {"n": 0}
    wins = r[r > 0]; losses = r[r <= 0]
    pf = float(wins.sum() / -losses.sum()) if losses.sum() < 0 else float("inf")
    cum = r.cumsum(); dd = cum - cum.cummax()
    return {"n": int(len(r)), "sum_r": round(float(r.sum()), 2),
            "avg_r": round(float(r.mean()), 4),
            "win_rate": round(float((r > 0).mean()), 4),
            "avg_win_r": round(float(wins.mean()), 3) if len(wins) else None,
            "avg_loss_r": round(float(losses.mean()), 3) if len(losses) else None,
            "pf": round(pf, 3), "maxdd_r": round(float(dd.min()), 2)}


def summarize(df: pd.DataFrame, res: dict, cost: str, risk_pct: float,
              meta: dict) -> dict:
    out = {"config": meta, "n_signals": res["n_signals"],
           "n_trades": int(len(df)), "skips_minlot": res["skips_minlot"],
           "skips_m15": res.get("skips_m15", 0)}
    if "skips_caps" in res:
        out["skips_caps"] = res["skips_caps"]
    if len(df) == 0:
        return out
    df = df.sort_values("dt_exit")
    out["period_traded"] = [str(df["dt_signal"].min()), str(df["dt_exit"].max())]
    for cm in ("r_gross", "r_cm1", "r_cm1_noswap", "r_cm2", "r_cm3"):
        out[cm] = _metrics(df[cm])
    rc = {"CM0": "r_gross", "CM1": "r_cm1", "CM2": "r_cm2", "CM3": "r_cm3"}[cost]
    eq = pd.concat([pd.Series([EQUITY0]), df["equity_after"]])
    dd_pct = (eq / eq.cummax() - 1).min()
    out["equity"] = {"model": cost, "risk_pct": risk_pct, "start": EQUITY0,
                     "final": round(float(df["equity_after"].iloc[-1]), 2),
                     "return_pct": round(float(df["equity_after"].iloc[-1] / EQUITY0 - 1)
                                         * 100, 2),
                     "maxdd_pct_trade_granularity": round(float(dd_pct) * 100, 2)}
    out["exit_reasons"] = df["exit_reason"].value_counts().to_dict()
    out["by_side"] = {s: _metrics(df.loc[df["side"] == s, rc])
                      for s in ("long", "short")}
    out["yearly_r_" + rc] = {int(y): round(float(g[rc].sum()), 2)
                             for y, g in df.groupby(df["dt_exit"].dt.year)}
    return out


# ------------------------------------------------------------------ selftest

def selftest() -> None:
    print("-> H4 resampler cross-check vs BTCUSD.a_H4.csv (post 2023-06-07 hourly zone)")
    sd = load_symbol("BTCUSD")
    ours = build_h4(sd["h1"])
    ref = _read_mt_csv(DUKA / "BTCUSD.a_H4.csv")
    cut = pd.Timestamp("2023-06-08")
    m = ours[ours["dt"] >= cut].merge(ref[ref["dt"] >= cut], on="dt",
                                      suffixes=("_us", "_ref"))
    ok = np.isclose(m[["o_us", "h_us", "l_us", "c_us"]].values,
                    m[["o_ref", "h_ref", "l_ref", "c_ref"]].values,
                    rtol=0, atol=1e-6).all(axis=1)
    print(f"   joint H4 bars: {len(m)}, exact OHLC match: {ok.mean() * 100:.2f}%")
    bad = m[~ok]
    if len(bad):
        print("   first mismatches:")
        print(bad.head(3).to_string())
    if sd["trim_note"]:
        print("   note:", sd["trim_note"])
    print("-> lookahead guard: D1/H4 usable only when close_time <= H1 signal close")
    sg = compute_signals(sd, Params())
    i = sd["h1"].index[sd["h1"]["dt"].dt.hour == 2][-1]  # 02:00 bar closes 03:00
    tc = sd["h1"]["dt"].iloc[i] + pd.Timedelta(hours=1)
    d1ct = sd["d1"]["close_time"]
    h4ct = sd["h4"]["close_time"]
    d1i = np.searchsorted(d1ct.values, np.datetime64(tc), side="right") - 1
    h4i = np.searchsorted(h4ct.values, np.datetime64(tc), side="right") - 1
    assert d1ct.iloc[d1i] <= tc and (d1i + 1 >= len(d1ct) or d1ct.iloc[d1i + 1] > tc)
    assert h4ct.iloc[h4i] <= tc and (h4i + 1 >= len(h4ct) or h4ct.iloc[h4i + 1] > tc)
    print(f"   H1 close {tc}: latest D1 close_time {d1ct.iloc[d1i]}, "
          f"latest H4 close_time {h4ct.iloc[h4i]} -- OK")
    print("-> selftest done")


# ------------------------------------------------------------------ CLI

def main() -> None:
    ap = argparse.ArgumentParser(description="H1 Compression Breakout Runner v1.0")
    sub = ap.add_subparsers(dest="mode", required=True)
    for name in ("run", "portfolio"):
        q = sub.add_parser(name)
        if name == "run":
            q.add_argument("--symbol", required=True, choices=TIE_ORDER)
        else:
            q.add_argument("--symbols", default=",".join(TIE_ORDER))
        q.add_argument("--version", default="A", choices=["A", "B"])
        q.add_argument("--cost", default="CM2", choices=list(COST_MODELS))
        q.add_argument("--risk", type=float, default=0.25, help="risk %% per trade")
        q.add_argument("--start", default="2018-01-01")
        q.add_argument("--end", default="2026-12-31")
        q.add_argument("--range-len", type=int, default=20)
        q.add_argument("--stop-mult", type=float, default=1.8)
        q.add_argument("--buffer", type=float, default=0.2)
        q.add_argument("--comp-mult", type=float, default=3.0)
        q.add_argument("--time-stop", type=int, default=8)
    sub.add_parser("selftest")
    a = ap.parse_args()

    if a.mode == "selftest":
        selftest()
        return

    p = Params(range_len=a.range_len, stop_mult=a.stop_mult, buffer=a.buffer,
               comp_mult=a.comp_mult, time_stop=a.time_stop)
    start, end = pd.Timestamp(a.start), pd.Timestamp(a.end)
    OUT.mkdir(parents=True, exist_ok=True)

    if a.mode == "run":
        syms = [a.symbol]
    else:
        syms = [s.strip() for s in a.symbols.split(",") if s.strip()]

    sgs = {}; m15s = {}; notes = {}
    for s in syms:
        sd = load_symbol(s)
        sgs[s] = compute_signals(sd, p)
        notes[s] = {"bars": int(sd["h1"].shape[0]),
                    "data_range": [str(sd["h1"]["dt"].iloc[0]),
                                   str(sd["h1"]["dt"].iloc[-1])],
                    "trim_note": sd["trim_note"]}
        if a.version == "B":
            m = load_m15(s)
            if m is None:
                raise SystemExit(f"[FAIL] no M15 data on disk for {s} "
                                 f"(see ASSUMPTIONS.md for coverage)")
            m15s[s] = m
            notes[s]["m15_range"] = [str(m["dt"].iloc[0]), str(m["dt"].iloc[-1])]

    meta = {"version": a.version, "cost": a.cost, "risk_pct": a.risk,
            "start": str(start.date()), "end": str(end.date()),
            "params": asdict(p), "equity0": EQUITY0, "data": notes}

    if a.mode == "run":
        s = syms[0]
        res = simulate_symbol(s, sgs[s], p, a.version, a.cost, a.risk, start, end,
                              m15s.get(s))
        df = trades_frame(res["trades"])
        stem = f"{s}_{a.version}_{a.cost}_{a.risk}pct{p.tag()}"
        meta["symbol"] = s
    else:
        res = simulate_portfolio(sgs, p, a.version, a.cost, a.risk, start, end, m15s)
        df = trades_frame(res["trades"])
        stem = f"PORTFOLIO_{a.version}_{a.cost}_{a.risk}pct{p.tag()}"
        meta["symbols"] = syms

    csv_path = OUT / f"trades_{stem}.csv"
    df.to_csv(csv_path, index=False)
    summ = summarize(df, res, a.cost, a.risk, meta)
    js_path = OUT / f"summary_{stem}.json"
    js_path.write_text(json.dumps(summ, indent=2, default=str), encoding="utf-8")

    print(f"-> wrote {csv_path}")
    print(f"-> wrote {js_path}")
    print(f"-> signals: {res['n_signals']}  trades: {len(df)}  "
          f"skips_minlot: {res['skips_minlot']}  skips_m15: {res.get('skips_m15', 0)}"
          + (f"  skips_caps: {res['skips_caps']}" if "skips_caps" in res else ""))
    if len(df):
        rc = {"CM0": "r_gross", "CM1": "r_cm1", "CM2": "r_cm2", "CM3": "r_cm3"}[a.cost]
        print(f"-> total R ({a.cost}): {df[rc].sum():+.2f}   gross: "
              f"{df['r_gross'].sum():+.2f}   win rate: {(df[rc] > 0).mean():.1%}")
        print("-> exit reasons:", dict(df["exit_reason"].value_counts()))
        print(f"-> equity {EQUITY0:.0f} -> {df.sort_values('dt_exit')['equity_after'].iloc[-1]:.2f}")


if __name__ == "__main__":
    main()
