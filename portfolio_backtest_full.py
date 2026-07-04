#!/usr/bin/env python3
"""
Full Portfolio Backtest — Institutional Audit
Rebuilt from live EA source code (June 2026)
All 5 EAs: JPY_ThreePair, BTC_Stacked, US500_PDL, USTEC_EMA20, XAUUSD_Inside

Run with:  python portfolio_backtest_full.py
Outputs:   portfolio_trades.csv, portfolio_equity.csv, portfolio_report.txt
"""

from __future__ import annotations
import warnings
warnings.filterwarnings("ignore")

from pathlib import Path
from datetime import date
from itertools import product
import sys

import numpy as np
import pandas as pd

# ─────────────────────────────── PATHS ────────────────────────────────────────
# Paths are centralized in config.py (Step 1 of ROADMAP.md). These imports
# resolve to byte-identical paths as the previous hardcoded literals.
from config import CANDLE_2018, SHORT_HUNT, BTC_DIR
from config import PROJECT_ROOT as OUT_DIR

# ─────────────────────────── BROKER COST DATA ─────────────────────────────────
# From strategy_historical_spread_summary_fast.csv (7-day live sample)
# XAUUSD RE-COSTED 2026-07-01: the old 0.09 was a 7-day liquid-hours sample that
# UNDER-counted real gold spread. Measured against 429k BlackBull M5 bars
# (2019-2026): median $0.19, p90 $0.25, p99 $0.33 — roughly flat across hours. Bumped
# to the real median 0.19. The H1 gold edge is robust to it (Reclaim avgR 0.62->0.60,
# PF 1.70; Breakout untouched); the higher cost only kills tight-stop / lower-TF gold.
# See scratchpad gold_spread_sensitivity.py.
# GATE-AUDIT COST REBALANCE 2026-07-03 (docs/GATE_CALIBRATION_AUDIT.md, cost-calibration
# agent vs live BlackBull fills + bar-median SPREAD columns): BlackBull plain symbols are
# SPREAD-ONLY (no FX commission) — the old model charged a $7/lot commission ON TOP of
# raw-ECN spreads. Rebalanced to measured BAR-MEDIAN spreads with commission zeroed; net
# effect ~neutral for EURUSD/GBPJPY/USDJPY/USDCHF (composition swap), AUDJPY was genuinely
# ~1.7x under-costed. WTI was SILENTLY COSTED AT ZERO (missing key) while the June-2026
# live feed pins at 0.12 (2018-26 median 0.056) — charged at today's 0.12 per the
# forward-planning convention (same doctrine as gold at 0.19).
SPREAD_PRICE = {
    "BTCUSD.a": 12.05,
    "USDJPY.a":  0.012,
    "AUDJPY.a":  0.024,
    "GBPJPY.a":  0.020,
    "US500.a":   0.41,
    "USTEC.a":   0.97,
    "XAUUSD.a":  0.19,
    "EURUSD.a":  0.00010,
    "USDCHF.a":  0.00012,
    "WTI":       0.12,
}
# AUDIT FIX 2026-07-02 (HIGH-2): overnight SWAP was never modeled — at current rates
# it eats a large share of gold-long P&L (winners avg 12 nights held). Modeled as a
# FRACTION OF PRICE per calendar night, (long, short), SIGNED as the broker pays it:
# negative = you PAY, positive = you RECEIVE. Swap is interest on NOTIONAL, so it
# must scale with price — a fixed price-units convention (first attempt) overcharged
# 2005 gold ($400, tiny stops) ~9x and even 2018 gold ~3x; caught by falsification
# before baseline 8. Charged as nights x frac x entry_px / stop_dist; calendar
# nights x nightly-frac is already unbiased for the broker's 7-units-per-week
# schedule (5 rollovers, Wed 3x) — no extra weekly factor (a 7/5 factor on top was
# a 1.4x double-count, caught by adversarial review the same day).
# Snapshot of live BlackBull specs / prices 2026-07-02 (mode-1: points*point/mid;
# mode-5: currency/vpp/mid). Forward-looking model: today's RATE LEVEL applied to
# history (in ZIRP years the true drag was smaller). Sanity (%/yr long): gold -5.7,
# NAS100 -7.6, EURUSD -2.3, JPY-pair longs +1.2..+1.8 (carry), BTC -9.2.
# NOTE: US500 reads implausibly cheap (-0.3%/yr) vs NAS100 (-7.6%/yr) — broker's
# stated mode taken at face value; index modules are mostly intraday so impact ~0.
SWAP_FRAC_NIGHT = {
    "EURUSD.a": (-6.399e-05, +1.578e-05),
    "USDCHF.a": (+5.794e-05, -1.393e-04),
    "USDJPY.a": (+3.809e-05, -1.031e-04),
    "AUDJPY.a": (+4.805e-05, -1.191e-04),
    "GBPJPY.a": (+3.346e-05, -1.041e-04),
    "XAUUSD.a": (-1.572e-04, +6.074e-05),
    "US500.a":  (-8.243e-06, +1.574e-06),
    "USTEC.a":  (-2.080e-04, +3.971e-05),
    # BTC updated 2026-07-03 (gate audit): live broker SPEC implies -15.4%/yr long — the
    # 2026-07-02 snapshot was 1.7x optimistic (-9.2%/yr). Set to spec.
    "BTCUSD.a": (-4.280e-04, -1.830e-04),
    "WTI":      (-3.581e-05, -7.073e-05),
}
TICK_SIZE = {
    "BTCUSD.a": 0.01, "USDJPY.a": 0.001, "AUDJPY.a": 0.001,
    "GBPJPY.a": 0.001, "US500.a": 0.01, "USTEC.a": 0.01, "XAUUSD.a": 0.01,
    "EURUSD.a": 0.00001, "USDCHF.a": 0.00001,
}
TICK_VALUE_USD = {
    # For JPY-quoted pairs: 1 lot = 100,000 base units, 1 tick (0.001) = 100 JPY ≈ $0.69 at USDJPY~145
    "BTCUSD.a": 1.0,
    "USDJPY.a": 0.69,
    "AUDJPY.a": 0.69,
    "GBPJPY.a": 0.69,
    "US500.a":  1.0,
    "USTEC.a":  1.0,
    "XAUUSD.a": 1.0,
    "EURUSD.a": 1.0,   # 1 lot = 100k EUR, 1 tick (0.00001) = $1
    "USDCHF.a": 1.10,  # 1 lot = 100k USD, 1 tick (0.00001)=1 CHF ≈ $1.10 at USDCHF~0.91
}
COMMISSION_PER_LOT = {
    # FX commissions zeroed 2026-07-03 (gate audit): BlackBull plain symbols are
    # spread-only; the commission is now inside the measured bar-median spreads above.
    "BTCUSD.a": 0.0, "USDJPY.a": 0.0, "AUDJPY.a": 0.0,
    "GBPJPY.a": 0.0, "US500.a": 0.0, "USTEC.a": 0.0, "XAUUSD.a": 0.0,
    "EURUSD.a": 0.0, "USDCHF.a": 0.0,
}

# ─────────────────────────── DATA LOADING ─────────────────────────────────────

def _read_csv(path: Path) -> pd.DataFrame:
    # Auto-detect separator (MT5 exports can be comma or tab)
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [c.strip("<>").lower().strip() for c in df.columns]
    if "time" in df.columns:
        df["dt"] = pd.to_datetime(
            df["date"].astype(str).str.strip() + " " + df["time"].astype(str).str.strip(),
            format="%Y.%m.%d %H:%M:%S",
        )
    else:
        df["dt"] = pd.to_datetime(df["date"].astype(str).str.strip(), format="%Y.%m.%d")
    for col in ["open", "high", "low", "close"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.sort_values("dt").reset_index(drop=True)


def load_h1(symbol: str) -> pd.DataFrame:
    for d in [CANDLE_2018, SHORT_HUNT, BTC_DIR]:
        p = d / f"{symbol}_H1.csv"
        if p.exists():
            return _read_csv(p)
    raise FileNotFoundError(f"H1 not found: {symbol}\nSearched in:\n  {CANDLE_2018}\n  {SHORT_HUNT}\n  {BTC_DIR}")


def load_d1(symbol: str) -> pd.DataFrame:
    for d in [CANDLE_2018, SHORT_HUNT, BTC_DIR]:
        p = d / f"{symbol}_Daily.csv"
        if p.exists():
            return _read_csv(p)
    raise FileNotFoundError(f"D1 not found: {symbol}")


def load_h4(symbol: str) -> pd.DataFrame | None:
    for d in [CANDLE_2018, SHORT_HUNT]:
        p = d / f"{symbol}_H4.csv"
        if p.exists():
            return _read_csv(p)
    return None


def load_m15(symbol: str) -> pd.DataFrame:
    """M15 loader (ORB). Extracted 2026-07-04 (mini flip Phase 2) so the live engine
    can monkeypatch it like load_h1/load_d1/load_h4 — behavior identical to the
    previous inline _read_csv call in build_orb_indices_trades."""
    return _read_csv(CANDLE_2018 / f"{symbol}_M15.csv")


# ─────────────────────────── INDICATOR ENGINE ─────────────────────────────────
# Indicator helpers and feature builders are centralized in src/data/indicators.py
# (Step 5 of ROADMAP.md). Imported verbatim — behavior is unchanged. The legacy
# _ema/_atr/... aliases keep those names importable from this module.
from src.data.indicators import (
    ema as _ema, atr as _atr, slope as _slope, atr_rank as _atr_rank,
    hh as _hh, ll as _ll,
    add_h1_features, add_d1_features, add_h4_features,
)
from src.strategy.module_meta import MODULE_RISK_PCT


def prep_h1(symbol: str) -> pd.DataFrame:
    return add_h1_features(load_h1(symbol))


def prep_d1(symbol: str, lookback: int = 10) -> pd.DataFrame:
    return add_d1_features(load_d1(symbol), lookback)


def prep_h4(symbol: str, lookback: int = 10) -> pd.DataFrame | None:
    h4 = load_h4(symbol)
    if h4 is None:
        return None
    return add_h4_features(h4, lookback)


def merge_d1_to_h1(h: pd.DataFrame, d: pd.DataFrame) -> pd.DataFrame:
    """
    EA convention: d1[1] = last CLOSED daily bar (yesterday).
                   d1[2] = 2 completed daily bars back.
    Uses .map() to avoid pandas join key_0 collision bug.
    """
    h = h.copy()
    d_indexed = d.set_index("date_")
    cols = ["close", "ema50", "ema200", "slope50", "slope200",
            "is_inside", "strong_green", "d1_ret_pct", "high", "low", "open"]
    cols = [c for c in cols if c in d_indexed.columns]

    def make_lookup(df_cols, shift_days):
        lk = d_indexed[df_cols].copy()
        lk.index = [
            (pd.Timestamp(dt) + pd.Timedelta(days=shift_days)).date()
            for dt in lk.index
        ]
        # forward-fill across weekends / holidays
        full_idx = pd.date_range(
            pd.Timestamp(min(lk.index)), pd.Timestamp(max(lk.index)), freq="D"
        )
        lk = lk.reindex([d.date() for d in full_idx]).ffill()
        return lk

    lookup1 = make_lookup(cols, 1)          # d1[1] = yesterday
    lookup2 = make_lookup(["high", "low"], 2)  # d1[2] = two days back

    # Map by date (h["date_"] is already a Python date object)
    for col in cols:
        h[f"d1_{col}"] = h["date_"].map(lookup1[col])

    h["d1_prev2_high"] = h["date_"].map(lookup2["high"])
    h["d1_prev2_low"]  = h["date_"].map(lookup2["low"])

    return h


def merge_h4_to_h1(h: pd.DataFrame, h4: pd.DataFrame) -> pd.DataFrame:
    """
    At each H1 bar T, use the last H4 bar that FULLY CLOSED before T.
    H4 bar opening at S closes at S+4h, so we need close_time <= T.
    """
    h4_shifted = h4[["dt", "ema50", "slope50"]].copy()
    h4_shifted["close_dt"] = h4_shifted["dt"] + pd.Timedelta(hours=4)
    h4_shifted = h4_shifted.sort_values("close_dt")
    h4_for_merge = h4_shifted[["close_dt", "ema50", "slope50"]].rename(
        columns={"close_dt": "dt", "ema50": "h4_ema50", "slope50": "h4_slope50"}
    )
    h_sorted = h.sort_values("dt").copy()
    merged = pd.merge_asof(
        h_sorted.reset_index(),
        h4_for_merge,
        on="dt",
        direction="backward",
    ).set_index("index")
    return merged.sort_index()


# ──────────────────────────── TRADE SIMULATOR ─────────────────────────────────

def sim(h: pd.DataFrame, signal: pd.Series, side: int,
        stop_fn, target_r: float, max_hold: int,
        symbol: str, module: str,
        one_per_day: bool = False,
        allow_overlap: bool = False) -> list[dict]:
    """
    Bar-by-bar H1 trade simulator.

    signal      : boolean Series (True = signal fired on CLOSED bar i-1)
    side        : +1 long / -1 short
    stop_fn     : callable(closed_bar_row) -> stop distance in price (positive)
    target_r    : TP as multiple of stop
    max_hold    : max H1 bars to hold (0 = unlimited, e.g. GBPJPY in live EA)
    one_per_day : only 1 entry per calendar day (USDJPY short, US500)
    allow_overlap: bypass HasOpenPosition check (JPY EA AllowOverlap=true)
    """
    trades = []
    open_positions: list[dict] = []
    last_entry_day = None

    def _exit_check(p, row, bars_held, allow_timeout=True):
        """Exit decision for position p on this bar. AUDIT FIXES 2026-07-02:
        GAP-AWARE fills — a bar that OPENS beyond the stop fills at the OPEN, not
        at the stop price (1,608 historical SL exits gapped through the stop; the
        old exact-stop fill hid ~-1,199R of real loss, worst single case -22.4R
        booked as -1R). Symmetrically, an open beyond the target fills at the open
        (favorable). Intrabar both-hit stays SL-first (conservative, unchanged)."""
        hi, lo, o = float(row["high"]), float(row["low"]), float(row["open"])
        if side == 1:
            gap_sl, gap_tp = o <= p["sl"], o >= p["tp"]
            hit_sl, hit_tp = lo <= p["sl"], hi >= p["tp"]
        else:
            gap_sl, gap_tp = o >= p["sl"], o <= p["tp"]
            hit_sl, hit_tp = hi >= p["sl"], lo <= p["tp"]
        if gap_sl:                      # opened through the stop -> real fill = open
            return o, (o - p["entry_px"]) / p["stop_dist"] * side, "SL"
        if gap_tp:                      # opened through the target -> filled at open
            return o, (o - p["entry_px"]) / p["stop_dist"] * side, "TP"
        if hit_sl:                      # intrabar; both-hit = SL-first (conservative)
            return p["sl"], -1.0, "SL"
        if hit_tp:
            return p["tp"], float(target_r), "TP"
        if allow_timeout and (max_hold > 0) and (bars_held >= max_hold):
            c = float(row["close"])
            return c, (c - p["entry_px"]) / p["stop_dist"] * side, "TIMEOUT"
        return None

    for i in range(1, len(h)):
        row     = h.iloc[i]       # current bar (where price moves)
        sig_row = h.iloc[i - 1]  # closed bar that generated the signal

        # ── 1. Manage open positions ──────────────────────────────────────────
        still_open = []
        for p in open_positions:
            bars_held = i - p["entry_i"]
            ex = _exit_check(p, row, bars_held)
            if ex is None:
                still_open.append(p)
                continue
            exit_px, r_val, reason = ex
            p.update(exit_dt=row["dt"], exit_px=exit_px, r=r_val,
                     reason=reason, hold_h=bars_held)
            trades.append(p.copy())

        open_positions = still_open

        # ── 2. Check for new entry ────────────────────────────────────────────
        if not bool(signal.iloc[i - 1]):
            continue

        # AllowOverlap=false: block if ANY position open in this module
        if not allow_overlap and open_positions:
            continue

        # One-per-day gate
        if one_per_day:
            today = row["dt"].date()
            if today == last_entry_day:
                continue

        stop_d = float(stop_fn(sig_row))
        if stop_d <= 0 or np.isnan(stop_d):
            continue

        entry_px = float(row["open"])
        sl = entry_px - side * stop_d
        tp = entry_px + side * stop_d * target_r

        pos = dict(
            symbol=symbol, module=module,
            side="long" if side == 1 else "short",
            entry_dt=row["dt"], entry_px=entry_px,
            sl=sl, tp=tp, stop_dist=stop_d, entry_i=i,
            exit_dt=None, exit_px=None, r=None,
            reason=None, hold_h=None,
        )
        # ENTRY-BAR EXIT CHECK (audit CRITICAL-1, 2026-07-02): the entry bar's own
        # high/low can hit the stop or target within the entry hour — the old sim
        # only started exit checks on the NEXT bar, so 10.3% of trades that touched
        # their SL on the entry bar were booked optimistically (~-1,010R phantom
        # P&L under this sim's own SL-first convention). Entry is at this bar's
        # open, so SL/TP (derived from that open) can only be hit intrabar here,
        # never gapped. A same-bar exit holds 0 full bars.
        ex = _exit_check(pos, row, 0, allow_timeout=False)
        if ex is not None:
            exit_px, r_val, reason = ex
            pos.update(exit_dt=row["dt"], exit_px=exit_px, r=r_val,
                       reason=reason, hold_h=0)
            trades.append(pos.copy())
        else:
            open_positions.append(pos)
        if one_per_day:
            last_entry_day = row["dt"].date()

    # Force-close anything still open at end of data
    if open_positions:
        last = h.iloc[-1]
        for p in open_positions:
            exit_px   = float(last["close"])
            r_val     = (exit_px - p["entry_px"]) / p["stop_dist"] * side
            bars_held = len(h) - 1 - p["entry_i"]
            p.update(exit_dt=last["dt"], exit_px=exit_px, r=r_val,
                     reason="END", hold_h=bars_held)
            trades.append(p.copy())

    return trades


# ──────────────────────────── COST MODEL ──────────────────────────────────────

def cost_in_r(symbol: str, stop_dist: float) -> float:
    """
    Round-trip cost (spread + commission) expressed as fraction of 1R.
    Formula: cost_R = (spread_price_units + comm_price_units) / stop_dist
    Commission in price units = comm_per_lot * tick_size / tick_value
    """
    spread     = SPREAD_PRICE.get(symbol, 0.0)
    comm       = COMMISSION_PER_LOT.get(symbol, 0.0)
    ts         = TICK_SIZE.get(symbol, 0.01)
    tv         = TICK_VALUE_USD.get(symbol, 1.0)
    comm_price = comm * ts / tv
    if stop_dist <= 0:
        return 0.0
    return (spread + comm_price) / stop_dist


# ──────────────────────── JPY SIGNAL FUNCTIONS ────────────────────────────────

def audjpy_long(allow_overlap: bool = True, use_filter: bool = False) -> list[dict]:
    sym = "AUDJPY.a"
    h = prep_h1(sym)
    d = prep_d1(sym)
    h = merge_d1_to_h1(h, d)
    # D1 EMA200 bull + H1 EMA50 reclaim + Asia hours
    bull    = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    reclaim = (h["low"] <= h["ema50"]) & (h["close"] > h["ema50"]) & (h["close"] > h["open"])
    hour_ok = h["hour"].between(0, 7)
    cal_ok  = ~((h["dow"] == 3) | (h["month"] == 11)) if use_filter else pd.Series(True, index=h.index)
    sig     = bull & reclaim & hour_ok & cal_ok
    return sim(h, sig, +1, lambda r: 1.25 * r["atr14"], 7.0, 48, sym, "AUDJPY_Long",
               allow_overlap=allow_overlap)


def audjpy_short(allow_overlap: bool = True, use_filter: bool = False) -> list[dict]:
    sym = "AUDJPY.a"
    h = prep_h1(sym)
    d = prep_d1(sym)
    h = merge_d1_to_h1(h, d)
    # D1 EMA50 bear + H1 EMA50 reject + NY hours
    bear    = (h["d1_close"] < h["d1_ema50"]) & (h["d1_slope50"] < 0)
    reject  = (h["high"] >= h["ema50"]) & (h["close"] < h["ema50"]) & (h["close"] < h["open"])
    hour_ok = h["hour"].between(13, 17)
    cal_ok  = ~((h["dow"] == 3) | (h["month"] == 11)) if use_filter else pd.Series(True, index=h.index)
    sig     = bear & reject & hour_ok & cal_ok
    return sim(h, sig, -1, lambda r: 1.25 * r["atr14"], 7.0, 48, sym, "AUDJPY_Short",
               allow_overlap=allow_overlap)


def gbpjpy_long(allow_overlap: bool = True, use_filter: bool = False) -> list[dict]:
    sym = "GBPJPY.a"
    h = prep_h1(sym)
    d = prep_d1(sym)
    h = merge_d1_to_h1(h, d)
    # StrongGreenD1 + H1 EMA50 reclaim + Asia hours
    # TIMEOUT DISABLED (commented out in live EA)
    sg      = h["d1_strong_green"].fillna(False).astype(bool)
    reclaim = (h["low"] <= h["ema50"]) & (h["close"] > h["ema50"]) & (h["close"] > h["open"])
    hour_ok = h["hour"].between(0, 7)
    cal_ok  = ~((h["dow"] == 3) | (h["month"] == 11)) if use_filter else pd.Series(True, index=h.index)
    sig     = sg & reclaim & hour_ok & cal_ok
    return sim(h, sig, +1, lambda r: 1.25 * r["atr14"], 7.0, 0, sym, "GBPJPY_Long",
               allow_overlap=allow_overlap)


def gbpjpy_short(allow_overlap: bool = True, use_filter: bool = False) -> list[dict]:
    sym = "GBPJPY.a"
    h  = prep_h1(sym)
    d  = prep_d1(sym)
    h4 = prep_h4(sym)
    h  = merge_d1_to_h1(h, d)
    if h4 is not None:
        h = merge_h4_to_h1(h, h4)
        h4_bear = h["h4_ema50"].notna() & \
                  (h["close"].shift(1) < h["h4_ema50"]) & (h["h4_slope50"] < 0)
    else:
        print("  WARNING: GBPJPY H4 data not found. GBPJPY_Short will have zero trades.")
        h4_bear = pd.Series(False, index=h.index)
    # H4 bear + H1 12h-high false breakout (London hours)
    # TIMEOUT DISABLED (commented out in live EA)
    false_bo = (h["high"] > h["hh12"]) & (h["close"] < h["hh12"]) & (h["close"] < h["open"])
    hour_ok  = h["hour"].between(8, 15)
    cal_ok   = ~((h["dow"] == 3) | (h["month"] == 11)) if use_filter else pd.Series(True, index=h.index)
    sig      = h4_bear & false_bo & hour_ok & cal_ok
    def stop_fn(r):
        return max(float(r["high"]) - float(r["close"]), 0.75 * float(r["atr14"]))
    return sim(h, sig, -1, stop_fn, 7.0, 0, sym, "GBPJPY_Short",
               allow_overlap=allow_overlap)


def eurusd_failed_nr7_short() -> list[dict]:
    """
    EURUSD Failed NR7 Breakout Short — RR=3, mean-reversion module.
    Added 2026-06-23 to smooth portfolio equity curve.

    Logic: Previous D1 bar was the narrowest range of last 7 days (NR7 — volatility compression).
           On the H1, price breaks above prev day's high (fake breakout, retail trapped long),
           but the H1 bar CLOSES back below that high (rejection). Go short — bet the breakout fails.

    Why EURUSD works here: EURUSD chops and reverts rather than trending. NR7 breakouts fail
    frequently. This is the OPPOSITE of the BTC/JPY range-breakout logic, providing genuine
    uncorrelated diversification to the portfolio.

    Backtest (2018-2026, RR=3): PF 1.39, OOS PF 1.71 (+54.6R), IS PF 1.16 (+17.7R)
    Parameter-robust: positive at RR=2 (OOS PF 1.54) and RR=4 (OOS PF 1.44).
    """
    sym = "EURUSD.a"
    h = prep_h1(sym)
    d = prep_d1(sym)

    # NR7: previous D1 bar had narrowest high-low range of last 7 days
    d["d1_range"] = d["high"] - d["low"]
    d["nr7"]      = d["d1_range"] == d["d1_range"].rolling(7, min_periods=7).min()
    d["date_"]    = d["dt"].dt.date

    # Map prev NR7 to H1 bars (shift 1 day forward = "yesterday was NR7")
    d_indexed = d.set_index("date_")
    nr7_lk    = d_indexed["nr7"].copy()
    nr7_lk.index = [(pd.Timestamp(dt) + pd.Timedelta(days=1)).date() for dt in nr7_lk.index]
    full_idx  = pd.date_range(pd.Timestamp(min(nr7_lk.index)), pd.Timestamp(max(nr7_lk.index)), freq="D")
    nr7_lk    = nr7_lk.reindex([d.date() for d in full_idx]).ffill()
    h["prev_nr7"] = h["date_"].map(nr7_lk).fillna(False).astype(bool)

    # Merge D1 to get prev day high (d1_high = yesterday's high)
    h = merge_d1_to_h1(h, d)

    # Signal: yesterday NR7 + H1 breaks prev day high + closes back below it + bearish bar
    false_bo = (h["high"]  > h["d1_high"]) & \
               (h["close"] < h["d1_high"]) & \
               (h["close"] < h["open"])
    sig = h["prev_nr7"] & false_bo

    def stop_fn(r):
        # Stop above bar's high (where the fake breakout went)
        return max(float(r["high"]) - float(r["close"]), 1.25 * float(r["atr14"]))

    return sim(h, sig, -1, stop_fn, 3.0, 0, sym, "EURUSD_FailedNR7_Short",
               allow_overlap=True)


def eurusd_mr_dipfade_long(allow_overlap: bool = True) -> list[dict]:
    """EURUSD mean-reversion dip-fade LONG (added 2026-06-26).

    Range-day snapback: in a FLAT daily regime (|D1 EMA50 slope| < 0.10), during
    the US session (16:00-23:00), after 3 consecutive DOWN H1 closes, buy the
    bounce. Stop 1.5*ATR14, target 2R, time-stop 24h.

    NOT a duplicate of EURUSD_FailedNR7_Short (that is a SHORT off a failed NR7
    breakout). This is a LONG with a completely different trigger. Validated:
    win 48.5%, PF 1.40, +0.209R, survives 2x-3x cost (MR_Stress_Test.md)."""
    sym = "EURUSD.a"
    h = prep_h1(sym)
    d = prep_d1(sym)
    h = merge_d1_to_h1(h, d)
    flat = h["d1_slope50"].abs() < 0.10
    us   = h["hour"].between(16, 23)
    dn   = h["close"] < h["close"].shift(1)
    sig  = flat & us & dn & dn.shift(1) & dn.shift(2)
    return sim(h, sig, +1, lambda r: 1.5 * r["atr14"], 2.0, 24, sym,
               "EURUSD_MR_DipFade_Long", allow_overlap=allow_overlap)


def usdjpy_mr_dipfade_long(allow_overlap: bool = True) -> list[dict]:
    """USDJPY mean-reversion dip-fade LONG (added 2026-06-26).

    Same idea as EURUSD but 2 consecutive DOWN H1 closes and a 4R target (JPY
    bounces run further). FLAT daily regime + US session + stop 1.5*ATR + hold 24h.

    NOT a duplicate of USDJPY_Long (that buys NEW HIGHS = a low-vol breakout in an
    uptrend). This buys WEAKNESS in a flat market — opposite trigger, never the
    same bar. Validated: win 42.8%, PF 1.29, +0.173R, plateau 25/27 (stress)."""
    sym = "USDJPY.a"
    h = prep_h1(sym)
    d = prep_d1(sym)
    h = merge_d1_to_h1(h, d)
    flat = h["d1_slope50"].abs() < 0.10
    us   = h["hour"].between(16, 23)
    dn   = h["close"] < h["close"].shift(1)
    sig  = flat & us & dn & dn.shift(1)
    return sim(h, sig, +1, lambda r: 1.5 * r["atr14"], 4.0, 24, sym,
               "USDJPY_MR_DipFade_Long", allow_overlap=allow_overlap)


def usdchf_mr_stretch_short(allow_overlap: bool = True) -> list[dict]:
    """USDCHF mean-reversion stretch-fade SHORT (added 2026-06-26).

    Sell the over-extended bounce: in a daily DOWNTREND (D1 close < D1 EMA50),
    during the US session, when H1 close pokes > EMA20 + 2.5*ATR14 above its mean,
    fade it short. Stop 1.5*ATR14, target 2R, time-stop 12h.

    Brand-new asset (not previously traded). Validated: win 53.1%, PF 1.35,
    +0.128R; positive at all realistic costs (0.8-3bps), 8/10 years green
    (MR_FX_Full_Report.md, usdchf_cost_check.py). Narrower plateau than EUR/JPY
    (the one to watch), but survives real-life costs comfortably."""
    sym = "USDCHF.a"
    h = prep_h1(sym)
    d = prep_d1(sym)
    h = merge_d1_to_h1(h, d)
    trend_dn = h["d1_close"] < h["d1_ema50"]
    us       = h["hour"].between(16, 23)
    stretched = h["close"] > h["ema20"] + 2.5 * h["atr14"]
    sig = trend_dn & us & stretched
    return sim(h, sig, -1, lambda r: 1.5 * r["atr14"], 2.0, 12, sym,
               "USDCHF_MR_StretchFade_Short", allow_overlap=allow_overlap)


def build_wti_trades(allow_overlap: bool = False) -> list[dict]:
    """WTI crude Donchian-55 breakdown SHORT (H1) — commodity-crash drought insurance.

    LIVE-ONLY diversifier (NOT part of the golden-master pbf.main() book; validated
    on Dukascopy deep history 2010-2026, not IC). The only diversifier to clear the
    real-spread cost gate (PF 1.02) — pays in deflationary commodity crashes
    (2014-16 oil crash, 2020), bleeds small in calm/up regimes. Deployed at 0.50%
    (MODULE_RISK_PCT["WTI_Donchian55_Short"], magic 990023).

    Signal — IDENTICAL to WTI_Donchian55_Short_EA + commodity_drought_hunt.py
    ("don_break_S55" k2 RR2), and pbf.sim reproduces the validated fast_sim
    (drought_hunt_helpers) exactly — see tests/test_wti_live_parity.py:
        dlo55  = low.rolling(55).min().shift(1)   (55 closed H1 bars)
        signal = H1 close < dlo55                 (breakdown short)
        side=-1, stop = 2.0*ATR14 (simple-MA), target_r=2.0 (RR2), no timeout.
    allow_overlap defaults False (one position at a time — matches the deployed EA).
    """
    sym = "WTI"
    h = prep_h1(sym)
    don_lo55 = h["low"].rolling(55).min().shift(1)
    sig = h["close"] < don_lo55
    return sim(h, sig, -1, lambda r: 2.0 * float(r["atr14"]), 2.0, 0, sym,
               "WTI_Donchian55_Short", allow_overlap=allow_overlap)


def usdjpy_long(allow_overlap: bool = True, use_filter: bool = False) -> list[dict]:
    sym = "USDJPY.a"
    h = prep_h1(sym)
    d = prep_d1(sym)
    h = merge_d1_to_h1(h, d)
    # D1 EMA200 bull + ATR rank200 < 0.20 (low volatility) + 12h breakout
    bull     = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    low_vol  = h["atr_rank200"] < 0.20
    breakout = (h["high"] > h["hh12"]) & (h["close"] > h["hh12"])
    cal_ok   = ~((h["dow"] == 3) | (h["month"] == 11)) if use_filter else pd.Series(True, index=h.index)
    sig      = bull & low_vol & breakout & cal_ok
    def stop_fn(r):
        return max(float(r["close"]) - float(r["ll12"]), float(r["atr14"]))
    return sim(h, sig, +1, stop_fn, 7.0, 48, sym, "USDJPY_Long",
               allow_overlap=allow_overlap)


def usdjpy_short(allow_overlap: bool = True, use_filter: bool = False) -> list[dict]:
    sym = "USDJPY.a"
    h = prep_h1(sym)
    d = prep_d1(sym)
    h = merge_d1_to_h1(h, d)
    # D1 EMA200 bear + NY hours + prev-prev-day-high rejection + one-per-day
    bear      = (h["d1_close"] < h["d1_ema200"]) & (h["d1_slope200"] < 0)
    hour_ok   = h["hour"].between(13, 17)
    pdh_rej   = (h["high"] > h["d1_prev2_high"]) & \
                (h["close"] < h["d1_prev2_high"]) & (h["close"] < h["open"])
    cal_ok    = ~((h["dow"] == 3) | (h["month"] == 11)) if use_filter else pd.Series(True, index=h.index)
    sig       = bear & hour_ok & pdh_rej & cal_ok
    def stop_fn(r):
        return max(float(r["high"]) - float(r["close"]), 0.5 * float(r["atr14"]))
    return sim(h, sig, -1, stop_fn, 7.0, 24, sym, "USDJPY_Short",
               one_per_day=True, allow_overlap=allow_overlap)


# ──────────────────────── NON-JPY SIGNAL FUNCTIONS ───────────────────────────

def build_ustec_trades() -> list[dict]:
    """
    USTEC (Nasdaq-100) — 2-module system.

    Module 1: EMA20_Reclaim Long — D1 EMA200 bull + H1 EMA20 reclaim. RR=6. risk=0.25%
              Simplified from live EA (dropped slope/ATR/hour filters — those over-filtered
              to 26 OOS trades). Scan: IS PF=1.25, OOS PF=1.36 (1922 OOS trades).
              Fires ~470/yr so risk_pct=0.25 to control simultaneous position exposure.

    Module 2: NR7_Breakout Short — prev D1 was NR7 + H1 breaks below prev day low
              + bearish close. No trend filter. RR=7. risk=0.25%.
              Scan: IS PF=1.37, OOS PF=1.69 (335 OOS trades).
              Hedges M1 — makes money in bear/compression regimes when M1 loses.
              Combined: every year positive 2018-2026. OOS PF=1.40, SumR=+752R.

    Added 2026-06-23.
    """
    sym = "USTEC.a"
    h  = prep_h1(sym)
    d  = prep_d1(sym)
    h4 = prep_h4(sym)
    h  = merge_d1_to_h1(h, d)

    # Build NR7 on D1 and map to H1
    d_copy = d.copy()
    d_copy["d1_range"] = d_copy["high"] - d_copy["low"]
    d_copy["nr7"]      = d_copy["d1_range"] == d_copy["d1_range"].rolling(7).min()
    d_copy["date_"]    = d_copy["dt"].dt.date if "dt" in d_copy.columns else d_copy.index.date

    nr7_lk = d_copy.set_index("date_")["nr7"].copy()
    nr7_lk.index = [(pd.Timestamp(dt) + pd.Timedelta(days=1)).date() for dt in nr7_lk.index]
    full_idx = pd.date_range(pd.Timestamp(min(nr7_lk.index)), pd.Timestamp(max(nr7_lk.index)), freq="D")
    nr7_lk   = nr7_lk.reindex([d.date() for d in full_idx]).ffill()
    h["prev_nr7_d1"] = h["date_"].map(nr7_lk).fillna(False).astype(bool)

    all_trades = []

    # ── Module 1: D1EMA50-hours EMA20 Reclaim Long (RR=6) — cleaner variant ──────
    # Re-added 2026-06-27 (Book C). Faster D1 trend gate (EMA50 vs EMA200) + H1 EMA20
    # reclaim + US/EU session hours 08-18 GMT. Validated 8/9 yrs green, train avgR
    # +0.218 / test +0.103 / forward +0.301 — more year-robust than plain EMA20 reclaim.
    # Thin but genuine all-weather edge; small 0.10% risk (set in MODULE_RISK_PCT).
    h["hour_"] = pd.to_datetime(h["dt"]).dt.hour
    bull    = (h["d1_close"] > h["d1_ema50"])
    reclaim = (h["low"] <= h["ema20"]) & (h["close"] > h["ema20"]) & (h["close"] > h["open"])
    sig_m1  = bull & reclaim & h["hour_"].between(8, 18)
    m1_trades = sim(h, sig_m1, +1, lambda r: max(1.25 * float(r["atr14"]), 1e-6), 6.0, 0,
                    sym, "USTEC_D1EMA50_Reclaim", allow_overlap=True)
    all_trades.extend(m1_trades)

    # ── Module 2: NR7 Breakout Short (RR=7, new) ─────────────────────────────
    # Match scan exactly: prev_nr7 + low breaks below prev day low + bearish close
    # No bear filter (scan proved it works in all regimes — OOS PF 1.69, 335 trades)
    # Stop = 1.25*ATR only. risk_pct=0.25 — high freq (~120/yr, allow_overlap)
    nr7_brk = h["prev_nr7_d1"] & \
              (h["low"]   < h["d1_low"]) & \
              (h["close"] < h["open"])
    sig_m2  = nr7_brk
    m2_trades = sim(h, sig_m2, -1, lambda r: max(1.25 * float(r["atr14"]), 1e-6), 7.0, 0,
                    sym, "USTEC_NR7_Short", allow_overlap=True)
    for t in m2_trades:
        t["risk_pct"] = 0.25
    all_trades.extend(m2_trades)

    return all_trades


def build_us500_trades() -> list[dict]:
    """
    US500 — 2-Module System (replaced single PDL long 2026-06-23)

    Module 1: PDL_Sweep Long (RR=5, upgraded from RR=4)
              Same live EA logic — D1 EMA50 bull + slope > 0 + PDL sweep + hours 8-15
              RR bumped 4→5 (scan: OOS PF=2.18 at RR=5 vs ~1.6 at RR=4)
              Stop = max(close-low, 0.5*ATR). one_per_day=True.

    Module 2: NR7_Breakout Short (RR=5, new)
              Prev D1 was NR7 + H1 low breaks prev day low + bearish close
              Stop = 1.25*ATR. risk_pct=0.25 (high freq ~130/yr, 2020-2021 bull risk)
              Scan: IS PF=1.30, OOS PF=1.72, 1073 trades — large sample, real edge
    """
    sym = "US500.a"
    h = prep_h1(sym)
    d = prep_d1(sym)
    h = merge_d1_to_h1(h, d)

    # Build NR7 on D1 → map to next calendar day on H1
    d_copy = d.copy()
    d_copy["d1_range"] = d_copy["high"] - d_copy["low"]
    d_copy["nr7"]      = d_copy["d1_range"] == d_copy["d1_range"].rolling(7).min()
    d_copy["date_"]    = d_copy["dt"].dt.date if "dt" in d_copy.columns else d_copy.index.date
    nr7_lk = d_copy.set_index("date_")["nr7"].copy()
    nr7_lk.index = [(pd.Timestamp(dt) + pd.Timedelta(days=1)).date() for dt in nr7_lk.index]
    full_idx = pd.date_range(pd.Timestamp(min(nr7_lk.index)), pd.Timestamp(max(nr7_lk.index)), freq="D")
    nr7_lk   = nr7_lk.reindex([d_.date() for d_ in full_idx]).ffill()
    h["prev_nr7_d1"] = h["date_"].map(nr7_lk).fillna(False).astype(bool)

    all_trades = []

    # ── Module 1: PDL Sweep Long (RR=5) ──────────────────────────────────────
    bull      = (h["d1_close"] > h["d1_ema50"]) & (h["d1_slope50"] > 0)
    pdl_sweep = (h["low"] < h["d1_prev2_low"]) & \
                (h["close"] > h["d1_prev2_low"]) & (h["close"] > h["open"])
    hour_ok   = h["hour"].between(8, 15)
    sig_m1    = bull & pdl_sweep & hour_ok
    def stop_m1(r):
        return max(float(r["close"]) - float(r["low"]), 0.50 * float(r["atr14"]))
    m1_trades = sim(h, sig_m1, +1, stop_m1, 5.0, 24, sym, "US500_PDL_Sweep",
                    one_per_day=True, allow_overlap=False)
    all_trades.extend(m1_trades)

    # ── Module 2: NR7 Breakout Short (RR=5, risk_pct=0.25) ───────────────────
    nr7_brk = h["prev_nr7_d1"] & \
              (h["low"]   < h["d1_low"]) & \
              (h["close"] < h["open"])
    sig_m2  = nr7_brk
    m2_trades = sim(h, sig_m2, -1, lambda r: max(1.25 * float(r["atr14"]), 1e-6), 5.0, 0,
                    sym, "US500_NR7_Short", allow_overlap=True)
    for t in m2_trades:
        t["risk_pct"] = 0.25
    all_trades.extend(m2_trades)

    return all_trades


def build_xauusd_trades() -> list[dict]:
    """
    XAUUSD — 3-module combined system. All RR=7, all long-only.
    Each module has its own sim() call → independent position lists → never block each other.

    Module 1: InsideBreakout  — D1 EMA200 bull + D1 inside day + H1 12h range breakout
                                RR upgraded 4→7 (scan: OOS PF 3.2)
    Module 2: EMA20_Reclaim   — D1 EMA200 bull + H1 EMA20 dip-and-reclaim
                                RR=7 (scan: OOS PF 1.71, IS PF 1.43)
    Module 3: H4Bull_EMA20    — H4 EMA50 bull + positive slope + H1 EMA20 reclaim
                                RR=7 (scan: OOS PF 2.14)

    Added 2026-06-23. Short side tested and rejected — gold is structurally bullish 2022+,
    all short strategies showed negative OOS at every RR.
    """
    sym = "XAUUSD.a"
    h  = prep_h1(sym)
    d  = prep_d1(sym)
    h4 = prep_h4(sym)
    h  = merge_d1_to_h1(h, d)
    if h4 is not None:
        h = merge_h4_to_h1(h, h4)

    all_trades = []

    # ── Module 1: InsideBreakout (RR=7, upgraded from RR=4) ───────────────────
    bull_d1   = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    inside    = h["d1_is_inside"].fillna(False).astype(bool)
    breakout  = (h["high"] > h["hh12"]) & (h["close"] > h["hh12"])
    sig_m1    = bull_d1 & inside & breakout
    def stop_m1(r):
        return max(float(r["close"]) - float(r["ll12"]), float(r["atr14"]))
    all_trades.extend(sim(h, sig_m1, +1, stop_m1, 7.0, 0, sym,
                          "XAUUSD_InsideBreakout", allow_overlap=True))

    # ── Module 2: EMA20 Reclaim Long (RR=8.8, risk per MODULE_RISK_PCT) ─────────
    # RR tuned 7 -> 8.8 on 2026-06-27 (user). Validation: gold's train-block avgR rises
    # with RR; ~RR9 is the risk-adjusted peak (shallowest DD, shortest losing streak,
    # best all-weather avgR). 8.8 captures ~RR9 with a hair more fill cushion.
    # Risk reduced to 0.25% (vs 1% for rest of portfolio) because this module fires
    # ~500 times/year (multiple times per day). At full 1% risk, simultaneous positions
    # during gold corrections caused portfolio MaxDD to blow out to -83.8%.
    # At 0.25% risk, max simultaneous exposure is capped to manageable levels.
    bull_d1   = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    reclaim   = (h["low"]   <= h["ema20"]) & \
                (h["close"]  > h["ema20"]) & \
                (h["close"]  > h["open"])
    sig_m2    = bull_d1 & reclaim
    def stop_m2(r):
        return max(1.25 * float(r["atr14"]), 1e-6)
    m2_trades = sim(h, sig_m2, +1, stop_m2, 8.8, 0, sym,
                    "XAUUSD_EMA20_Reclaim", allow_overlap=True)
    for t in m2_trades:
        t["risk_pct"] = 0.25   # override: 0.25% risk per trade, not 1%
    all_trades.extend(m2_trades)

    # Module 3 (H4Bull_EMA20) removed 2026-06-23:
    # IS PF only 1.10 (too thin), near-identical signal to M2 (no diversification benefit).
    # OOS PF 2.14 looks strong but IS weakness means it's not robust enough to trust.

    # Donchian-20 Breakdown SHORT — TESTED 2026-06-28, REJECTED on execution cost.
    # The drought brute-force found it (drought DD -56%->-45%, +99R IC) and it cleared 5
    # statistical gates, BUT the MQL5 headless tester on REAL IC gold spread returned PF 0.96
    # (net LOSS) vs the Python model's +99R. Root cause: the edge sits exactly on RR3's 25%
    # breakeven win rate and ONLY exists at a tight 1xATR stop, where real gold spread (~$0.40
    # all-in) is a large fraction of risk and flips it negative; wider stops have NO edge at all
    # (k2 gross +1R, k3 -26R). The Python flat-cost model (0.023R/trade) under-counted gold
    # spread. NOT DEPLOYED. See research/dukascopy/DROUGHT_HUNT_FINDINGS.md (cost-gate section).

    return all_trades


# ──────────────────────── BTC 5-MODULE SIGNALS ────────────────────────────────

def build_btc_trades(allow_overlap: bool = True) -> list[dict]:
    sym = "BTCUSD.a"
    h  = prep_h1(sym)
    d  = prep_d1(sym)
    h4 = prep_h4(sym)
    h  = merge_d1_to_h1(h, d)

    # Fix column name after merge
    if "d1_d1_ret_pct" in h.columns:
        h = h.rename(columns={"d1_d1_ret_pct": "d1_ret_pct"})

    all_trades = []

    # BTC EA uses HasModulePosition — each module blocks its own re-entry.
    # allow_overlap is FALSE per module. (MaxOpenModuleTrades=5 means all 5 modules
    # can have positions simultaneously, but each MODULE is limited to 1 at a time.)

    # Module 1: EMA50 reclaim long | 2R | 48h | Asia 0-7
    bull    = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    atr_ok  = h["atrpct"] >= 0.50
    reclaim = (h["low"] <= h["ema50"]) & (h["close"] > h["ema50"]) & (h["close"] > h["open"])
    sig1    = bull & atr_ok & reclaim & h["hour"].between(0, 7)
    all_trades.extend(sim(h, sig1, +1, lambda r: 1.25 * r["atr14"], 2.0, 48,
                          sym, "BTC_EMA50_Long", allow_overlap=False))

    # Module 2: D1 green >2% + 12h breakout | 3R | NO timeout | 0-15h
    big_green = h["d1_ret_pct"].fillna(0) > 2.0
    def stop_m2(r):
        return max(float(r["close"]) - float(r["ll12"]), float(r["atr14"]))
    sig2 = bull & big_green & (h["high"] > h["hh12"]) & (h["close"] > h["hh12"]) & h["hour"].between(0, 15)
    all_trades.extend(sim(h, sig2, +1, stop_m2, 3.0, 0,
                          sym, "BTC_Momentum_Long", allow_overlap=False))

    # Module 3: PDL sweep reclaim | 4R | 24h | Asia 0-7
    pdl_sweep = (h["low"] < h["d1_prev2_low"]) & \
                (h["close"] > h["d1_prev2_low"]) & (h["close"] > h["open"])
    def stop_m3(r):
        return max(float(r["close"]) - float(r["low"]), 0.50 * float(r["atr14"]))
    sig3 = bull & pdl_sweep & h["hour"].between(0, 7)
    all_trades.extend(sim(h, sig3, +1, stop_m3, 4.0, 24,
                          sym, "BTC_PDL_Sweep_Long", allow_overlap=False))

    # Module 4: D1 EMA50 bear + low-vol breakdown SHORT | 4R | 48h | NY 16-23
    d1_bear = (h["d1_close"] < h["d1_ema50"]) & (h["d1_slope50"] < 0)
    low_vol = h["atr_rank100"] < 0.25
    def stop_m4(r):
        return max(float(r["hh12"]) - float(r["close"]), float(r["atr14"]))
    sig4 = d1_bear & low_vol & (h["low"] < h["ll12"]) & (h["close"] < h["ll12"]) & h["hour"].between(16, 23)
    all_trades.extend(sim(h, sig4, -1, stop_m4, 4.0, 48,
                          sym, "BTC_D1Bear_Short", allow_overlap=False))

    # Module 5: H4 EMA50 bear + prev-prev-day-high sweep reject SHORT | 4R | 24h | any hour
    if h4 is not None:
        h_m5 = merge_h4_to_h1(h, h4)
        h4_bear = h_m5["h4_ema50"].notna() & \
                  (h_m5["close"].shift(1) < h_m5["h4_ema50"]) & (h_m5["h4_slope50"] < 0)
        sweep_rej = (h_m5["high"] > h_m5["d1_prev2_high"]) & \
                    (h_m5["close"] < h_m5["d1_prev2_high"]) & (h_m5["close"] < h_m5["open"])
        def stop_m5(r):
            return max(float(r["high"]) - float(r["close"]), 0.50 * float(r["atr14"]))
        sig5 = h4_bear & sweep_rej
        all_trades.extend(sim(h_m5, sig5, -1, stop_m5, 4.0, 24,
                              sym, "BTC_H4PDH2_Short", allow_overlap=False))
    else:
        print("  WARNING: BTC H4 data not found. BTC_H4PDH2_Short skipped.")

    return all_trades


# ────────────────────────── PORTFOLIO SIMULATION ──────────────────────────────

def apply_costs(trades: list[dict], cost_r_override: float | None = None) -> list[dict]:
    for t in trades:
        if cost_r_override is not None:
            c = cost_r_override
        else:
            c = cost_in_r(t["symbol"], float(t["stop_dist"])) if t["stop_dist"] > 0 else 0.0
            # AUDIT FIX 2026-07-02 (HIGH-2): overnight swap, in R. Scale-free:
            # nights x (fraction-of-price per night) x entry_px / stop_dist —
            # swap is interest on notional, so it scales with the trade's own
            # price level (works for 2005 gold and 2026 gold alike). Calendar
            # nights x nightly frac is already unbiased (see SWAP_FRAC_NIGHT).
            # Signed: negative broker swap -> positive cost; positive swap
            # (JPY-pair longs, gold/index shorts) -> credit. pd.notna guards
            # None AND NaT exit_dt (research scripts feed partial ledgers).
            sw = SWAP_FRAC_NIGHT.get(t["symbol"])
            if sw is not None and t["stop_dist"] > 0 and pd.notna(t.get("exit_dt")):
                nights = (pd.Timestamp(t["exit_dt"]).normalize()
                          - pd.Timestamp(t["entry_dt"]).normalize()).days
                if nights > 0:
                    frac = sw[0] if t["side"] == "long" else sw[1]
                    c += -(nights * frac * float(t["entry_px"])) / float(t["stop_dist"])
            # GATE-AUDIT FIX 2026-07-03: SHORT stop-outs trigger on the ASK, which the
            # bid-based OHLC never shows — both live short SL exits to date fired at
            # 3.8x/4.7x-median spread spikes. Modeled as trigger-at-ask at median
            # spread: one extra spread on top of the round-turn, shorts + reason SL
            # only. (Longs stop on the bid = already exact in bid bars.)
            if t.get("side") == "short" and t.get("reason") == "SL" and t["stop_dist"] > 0:
                c += SPREAD_PRICE.get(t["symbol"], 0.0) / float(t["stop_dist"])
        t["cost_r"]  = c
        t["r_net"]   = (t["r"] - c) if t["r"] is not None else None
        t["r_gross"] = t["r"]
    return trades


def portfolio_equity(trades_df: pd.DataFrame, initial_equity: float,
                     risk_pct: float, sizing_cap: float | None = None) -> pd.DataFrame:
    """
    Correct concurrent-position compound simulation.

    Lot size is FIXED at entry (based on equity at that moment).
    Concurrent trades do NOT re-compound each other mid-flight.
    This matches how the EA works: LotByRisk is called at entry,
    and that lot size is frozen until the trade closes.

    Algorithm:
      - Build an event timeline of all entries and exits.
      - At each ENTRY  → record equity_at_entry for that trade.
      - At each EXIT   → pnl = equity_at_entry * risk_pct% * r_net.
      - equity is updated only when trades CLOSE.

    sizing_cap (REALISM — the "compounding ceiling"):
      None  → unbounded fixed-fractional (the textbook fantasy: positions scale
              with equity forever, so growth is exponential without limit).
      float → the maximum equity used for POSITION SIZING. Once the account
              grows past this cap, position size stops scaling (broker max-lot +
              liquidity limits in real life), so risk-per-trade is frozen in
              dollars and growth becomes ~LINEAR instead of exponential — which
              is how a real account actually behaves. P&L is still credited to
              the true (uncapped) equity; only the SIZE is capped.
    """
    # Build event list
    records = trades_df.reset_index(drop=True)
    events = []
    for i, row in records.iterrows():
        # ENTRIES (0) sort BEFORE exits (1) at the same timestamp — REQUIRED for
        # the honest sim's same-bar hold_h=0 trades (entry_dt == exit_dt): the
        # entry must book its equity_at_entry before its own exit consumes it.
        # (The old comment here claimed the opposite ordering — audit 2026-07-02.)
        events.append((row["entry_dt"], 0, "entry", i))
        events.append((row["exit_dt"],  1, "exit",  i))
    events.sort(key=lambda x: (x[0], x[1]))

    equity = initial_equity
    entry_equity: dict[int, float] = {}   # trade_index → equity at entry
    rows = []

    for (dt, _, etype, idx) in events:
        t = records.loc[idx]
        if etype == "entry":
            entry_equity[idx] = equity
        else:
            eq_at_entry = entry_equity.pop(idx, equity)
            r_net       = float(t["r_net"]) if pd.notna(t["r_net"]) else 0.0
            trade_risk  = float(t["risk_pct"]) if "risk_pct" in t and pd.notna(t["risk_pct"]) else risk_pct
            size_eq     = eq_at_entry if sizing_cap is None else min(eq_at_entry, sizing_cap)  # global compounding ceiling
            risk_usd    = size_eq * trade_risk / 100.0
            # per-trade broker ceiling: cap dollar risk at the symbol's max-lot (realistic sizing).
            if "max_risk_usd" in t and pd.notna(t["max_risk_usd"]) and t["max_risk_usd"] > 0:
                risk_usd = min(risk_usd, float(t["max_risk_usd"]))
            pnl         = risk_usd * r_net
            equity     += pnl
            rows.append({
                "exit_dt": dt,
                "equity":  equity,
                "pnl":     pnl,
                "symbol":  t["symbol"],
                "module":  t["module"],
                "r_net":   r_net,
            })

    return pd.DataFrame(rows)


# IC Markets real per-symbol specs (extracted from MT5, saved on disk). Used to turn
# the fantasy (unbounded) equity curve into a REALISTIC one: a real broker caps lots
# per order (vol_max), so position size — and therefore dollar growth — cannot scale
# forever. Past that point growth is linear, not exponential.
BROKER_SPECS_CSV = OUT_DIR / "reports/broker_specs/ic_markets_au_demo_specs.csv"


def _load_broker_specs() -> dict:
    """symbol -> {vol_max, tick_value, tick_size}. Returns {} if specs file is absent."""
    if not BROKER_SPECS_CSV.exists():
        return {}
    sp = pd.read_csv(BROKER_SPECS_CSV, skiprows=1)
    sp = sp[sp["vol_min"] != "NOT_AVAILABLE"].copy()
    for c in ("vol_max", "tick_value", "tick_size"):
        sp[c] = pd.to_numeric(sp[c], errors="coerce")
    return {r["symbol"]: r for _, r in sp.iterrows()}


def realistic_capped_equity(trades_df: pd.DataFrame, initial: float, risk_pct: float):
    """
    The fantasy equity curve with the broker's REAL max-lot ceiling applied per trade:
        max_risk_$ = vol_max * (stop_dist / tick_size) * tick_value
    Returns the capped equity_df, or None if the broker-specs file is absent.
    """
    specs = _load_broker_specs()
    if not specs:
        return None

    def lookup(sym):
        for key in (sym, sym.replace(".a", ""), sym.replace(".a", "") + ".a", sym + ".a"):
            if key in specs:
                return specs[key]
        return None

    td = trades_df.copy()
    caps = np.full(len(td), np.inf)
    for pos, (_, row) in enumerate(td.iterrows()):
        sp = lookup(row["symbol"])
        if sp is not None and pd.notna(row.get("stop_dist")) and sp["tick_size"] > 0:
            caps[pos] = sp["vol_max"] * (row["stop_dist"] / sp["tick_size"]) * sp["tick_value"]
    td["max_risk_usd"] = caps
    return portfolio_equity(td, initial, risk_pct)          # honors the max_risk_usd column


def _max_dd_r(r_series: np.ndarray) -> float:
    if len(r_series) == 0:
        return 0.0
    cum  = np.cumsum(r_series)
    peak = np.maximum.accumulate(np.concatenate([[0], cum]))
    dd   = cum - peak[1:]
    return float(dd.min())


def compute_stats(trades_df: pd.DataFrame, equity_df: pd.DataFrame, initial: float) -> dict:
    r            = trades_df["r_net"].dropna()
    eq           = equity_df["equity"].values
    wins         = r[r > 0]
    losses       = r[r < 0]
    gross_profit = float(wins.sum())
    gross_loss   = float(abs(losses.sum()))

    peak   = np.maximum.accumulate(np.concatenate([[initial], eq]))
    dd_pct = (eq - peak[1:]) / peak[1:] * 100
    max_dd = float(dd_pct.min()) if len(dd_pct) > 0 else 0.0

    if len(equity_df) > 0:
        start_dt = pd.to_datetime(equity_df["exit_dt"].iloc[0])
        end_dt   = pd.to_datetime(equity_df["exit_dt"].iloc[-1])
        years    = max((end_dt - start_dt).days / 365.25, 0.01)
        final_eq = float(eq[-1])
        if final_eq <= 0:
            cagr = -100.0   # account blown up — CAGR undefined, report total loss
        else:
            cagr = ((final_eq / initial) ** (1 / years) - 1) * 100
    else:
        final_eq = initial
        years    = 0.0
        cagr     = 0.0

    return {
        "trades":           len(r),
        "wins":             int((r > 0).sum()),
        "losses":           int((r < 0).sum()),
        "win_rate_pct":     float((r > 0).mean() * 100) if len(r) else 0.0,
        "profit_factor":    gross_profit / gross_loss if gross_loss > 0 else float("inf"),
        "avg_r":            float(r.mean()) if len(r) else 0.0,
        "median_r":         float(r.median()) if len(r) else 0.0,
        "sum_r":            float(r.sum()),
        "max_dd_pct":       max_dd,
        "final_equity":     final_eq,
        "net_profit":       final_eq - initial,
        "total_return_pct": (final_eq / initial - 1) * 100,
        "cagr_pct":         cagr,
        "years":            years,
    }


COST_LEVELS = [0.05, 0.08, 0.10, 0.12, 0.15, 0.20]
RISK_LEVELS  = [0.5, 1.0, 1.5, 2.0]


def build_orb_indices_trades(syms=("USTEC.a", "US500.a")) -> list[dict]:
    """
    US-session Opening-Range Breakout — long only, indices (USTEC + US500).
    syms: default = both (golden master unchanged); the live engine passes only
    ("US500.a",) — USTEC_ORB_Long is CUT (mini flip) and needs no live M15 feed.
    Added 2026-06-27 from the GitHub strategy hunt (the one candidate that cleared every gate:
    screening, session-window robustness, redundancy, portfolio impact, RR sweep, stop sweep).

    OR     = high of the M15 bars in 16:00-17:00 server time (the US cash open, located
             empirically — range spikes ~2.2x there).
    Entry  = during 17:00-21:00, an M15 bar CLOSES above the OR high -> next-bar open, LONG,
             one trade per day, no overlap.
    Stop   = 1.25 x ATR14 (M15).   Target = RR 5.   max_hold = 20 M15 bars (5h, INTRADAY).

    HOLD STAYS AT 20 (5h): longer holds earn more standalone avgR but go overnight and LOSE the
    negative book-correlation (-0.18/-0.24) that is ORB's entire value -> 12h test WORSENED
    portfolio DD -30.9%->-33.2%. Thin standalone (~35% win, PF ~1.1); valuable as an intraday
    DIVERSIFIER (the portfolio-impact test cut MaxDD -30.9%->-30.2% and lifted Ret/DD 193->210
    at 0.25% risk). Mirrors MQL5 Indices_ORB_Session_Breakout_EA (MT5 count parity <0.5%).
    See research/github_hunt/ORB_EDGE_REPORT.md.
    """
    all_trades = []
    for sym in syms:
        h = load_m15(sym)
        h["atr14"] = _atr(h, 14)
        h["date_"] = h["dt"].dt.date
        h["tod"]   = h["dt"].dt.hour * 60 + h["dt"].dt.minute
        in_or = (h["tod"] >= 16 * 60) & (h["tod"] < 17 * 60)
        in_bo = (h["tod"] >= 17 * 60) & (h["tod"] < 21 * 60)
        orh   = h[in_or].groupby("date_")["high"].max()
        h["orh"] = h["date_"].map(orh)
        sig = in_bo & h["orh"].notna() & (h["close"] > h["orh"])
        mod = f"{sym.split('.')[0]}_ORB_Long"
        all_trades.extend(sim(h, sig, +1, lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                              5.0, 20, sym, mod, one_per_day=True, allow_overlap=False))
    return all_trades


# MINI FLIP Phase 3 (2026-07-04): the 5 MINI v5 structure longs — LIVE-ONLY builder,
# NOT called by main(), so the golden master is untouched (CLAUDE.md operational fact).
# Ported VERBATIM from the FROZEN runner research/mini_v5/mini_v5.py (structure_trades
# + STRUCT); trade-for-trade parity vs the frozen refs
# research/stop_audit/ref_mini_v5_root_trades.csv is enforced by
# tests/test_structure_live_parity.py — any drift here is a parity bug, not a tweak.
#
# k-pivot swing structure: bar i is a swing high/low if it is the STRICT unique
# extreme of the +/-k window (confirmed k bars later — no lookahead). state = HH+HL
# count of the last two swings (2 = uptrend, 0 = downtrend). Signal = close crosses
# above the last swing high while state == want (2 -> BOS continuation, 0 -> CHOCH
# reversal). Long only, stop = max(close - last swing low, ATR14), no timeout,
# no overlap within a module.
# symbol -> list of (module, k, want_state, rr)
STRUCT_SPECS = {
    "US500.a":  [("US500_BOS_Long", 3, 2, 5.0), ("US500_CHOCH_Long", 3, 0, 5.0)],
    "GBPJPY.a": [("GBPJPY_CHOCH_Long", 8, 0, 5.0), ("GBPJPY_BOS_Long", 8, 2, 7.0)],
    "AUDJPY.a": [("AUDJPY_CHOCH_Long", 8, 0, 5.0)],
}


def build_structure_trades(struct=None, live_overlap=False) -> list[dict]:
    """live_overlap (Phase 3 point-in-time finding): the LIVE adapter must pass True.
    On the engine's bounded H1 window, the sim's in-window no-overlap replay creates
    PHANTOM blockers — near the window's warmup edge the in-window swing state hasn't
    converged to full history yet, so the replay can take an entry the real backtest
    never took; with no timeout and RR 5-7 that phantom stays "open" for weeks and
    silently suppresses a GENUINE fresh signal (caught on real data: GBPJPY_CHOCH_Long
    2026-05-18 blocked by a phantom 04-06 entry). Live no-overlap is enforced against
    BROKER truth instead (try_order's per-magic position check; MODULE_META overlap
    stays False). Default False = the frozen backtest/ref behavior — parity vs
    research/stop_audit/ref_mini_v5_root_trades.csv is proven at the default."""
    out = []
    for sym, specs in (struct or STRUCT_SPECS).items():
        h = prep_h1(sym).reset_index(drop=True)
        hi_, lo_, cl = h["high"].values, h["low"].values, h["close"].values
        n = len(h)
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

            for name, kk, want, rr in specs:
                if kk != k:
                    continue
                sig = pd.Series((state == want) & cross_up, index=hh.index).fillna(False)
                out.extend(sim(hh, sig, +1, stop_fn, rr, 0, sym, name,
                               allow_overlap=live_overlap))
    return out


# ────────────────────────────── MAIN ──────────────────────────────────────────

def main():
    print("\n=== PORTFOLIO BACKTEST — FULL RUN ===\n")
    print("Reading EA source logic from:")
    print(f"  CANDLE_2018 : {CANDLE_2018}")
    print(f"  SHORT_HUNT  : {SHORT_HUNT}")
    print(f"  BTC_DIR     : {BTC_DIR}")
    print(f"  OUTPUT DIR  : {OUT_DIR}\n")

    all_trades = []

    print("── JPY ThreePair (AllowOverlap=true, UseCalendarFilter=false, RR=7) ──")
    all_trades.extend(audjpy_long(allow_overlap=True,  use_filter=False))
    all_trades.extend(audjpy_short(allow_overlap=True, use_filter=False))
    all_trades.extend(gbpjpy_long(allow_overlap=True,  use_filter=False))
    # GBPJPY Short DISABLED 2026-06-23 — regime failure 2023-2026
    # WR 13.7%, PF 1.01, MaxDD_R -70.75R. BOJ ultra-loose policy drove
    # GBPJPY into sustained bull market, killing short selectivity.
    # Matches EA change: EnableGBPJPY_Short = false
    # all_trades.extend(gbpjpy_short(allow_overlap=True, use_filter=False))
    all_trades.extend(usdjpy_long(allow_overlap=True,  use_filter=False))
    all_trades.extend(usdjpy_short(allow_overlap=True, use_filter=False))
    jpy_count = len(all_trades)
    print(f"  JPY trades so far: {jpy_count}")

    print("── BTC Stacked 5-Module ──")
    all_trades.extend(build_btc_trades(allow_overlap=True))
    print(f"  BTC trades: {len(all_trades) - jpy_count}")

    # USTEC RE-ADDED 2026-06-27 (Book C) — validated edges only: D1EMA50-hours reclaim
    # (cleaner M1) + NR7-short. Both survived the 2025-26 forward holdout. Small 0.10%
    # risk each (thin but genuine diversifiers). See XAUUSD_USTEC_Edge_Report.md.
    print("── USTEC 2-Module (D1EMA50-hours Reclaim RR=6 + NR7_Short RR=7, 0.10% ea) ──")
    ustec_t = build_ustec_trades()
    all_trades.extend(ustec_t)
    print(f"  USTEC trades: {len(ustec_t)}")

    print("── US500 2-Module (PDL_Sweep Long RR=5 + NR7_Short RR=5 @ 0.25%) ──")
    us500_t = build_us500_trades()
    all_trades.extend(us500_t)
    print(f"  US500 trades: {len(us500_t)}")

    # ORB ADDED 2026-06-27 — US-session opening-range breakout (long, USTEC+US500), the one
    # GitHub-hunt candidate that cleared all gates. Intraday diversifier (negatively correlated
    # with the book -> cuts MaxDD). 0.25% risk each. See build_orb_indices_trades / ORB_EDGE_REPORT.md.
    print("── Indices ORB (US-session opening-range breakout, long, USTEC+US500, 0.25% ea) ──")
    orb_t = build_orb_indices_trades()
    all_trades.extend(orb_t)
    print(f"  ORB trades: {len(orb_t)}")

    print("── XAUUSD 3-Module System (InsideBreakout + EMA20_Reclaim + H4Bull_EMA20, RR=7) ──")
    xau_t = build_xauusd_trades()
    all_trades.extend(xau_t)
    print(f"  XAUUSD trades: {len(xau_t)}")

    print("── EURUSD Failed NR7 Short (RR=3, mean-reversion, added 2026-06-23) ──")
    eur_t = eurusd_failed_nr7_short()
    all_trades.extend(eur_t)
    print(f"  EURUSD trades: {len(eur_t)}")

    print("── MR Dip-Fade sleeve (FLAT-regime range fades, RR=2/4, added 2026-06-26) ──")
    eurmr_t = eurusd_mr_dipfade_long()
    all_trades.extend(eurmr_t)
    print(f"  EURUSD MR dip-fade trades: {len(eurmr_t)}")
    jpymr_t = usdjpy_mr_dipfade_long()
    all_trades.extend(jpymr_t)
    print(f"  USDJPY MR dip-fade trades: {len(jpymr_t)}")
    chfmr_t = usdchf_mr_stretch_short()
    all_trades.extend(chfmr_t)
    print(f"  USDCHF MR stretch-fade trades: {len(chfmr_t)}")

    print(f"\nTotal raw trades: {len(all_trades)}")

    # ── Optional single-asset filter (CLI: --only EURUSD) ────────────────────
    # Produces the SAME full institutional report but for ONE asset only, e.g.
    #   python portfolio_backtest_full.py --only EURUSD
    # Matches any symbol CONTAINING the substring (case-insensitive). Writes to
    # separate files (portfolio_report_EURUSD.txt, ...) so the full run is kept.
    import sys
    _args = sys.argv[1:]
    only = None
    if "--only" in _args:
        _i = _args.index("--only")
        if _i + 1 < len(_args):
            only = _args[_i + 1]
    for _a in _args:
        if _a.startswith("--only="):
            only = _a.split("=", 1)[1]
    out_suffix = ""
    if only:
        # Accept one OR several assets, comma-separated: --only XAUUSD,USTEC
        _wanted = [w.strip().upper() for w in only.split(",") if w.strip()]
        out_suffix = "_" + "_".join(_wanted)
        _before = len(all_trades)
        all_trades = [t for t in all_trades
                      if any(w in str(t["symbol"]).upper() for w in _wanted)]
        _syms = sorted(set(t["symbol"] for t in all_trades))
        print(f"\n── FILTER --only {','.join(_wanted)}: kept {len(all_trades)} of "
              f"{_before} trades  syms={_syms} ──")
        if not all_trades:
            print(f"  No trades match '{only}'. Try: EURUSD, USDJPY, XAUUSD, USTEC, "
                  f"US500, BTCUSD, AUDJPY, GBPJPY, USDCHF.")
            return

    # Apply real costs
    all_trades = apply_costs(all_trades)
    trades_df  = pd.DataFrame(all_trades)
    trades_df["entry_dt"] = pd.to_datetime(trades_df["entry_dt"])
    trades_df["exit_dt"]  = pd.to_datetime(trades_df["exit_dt"])

    # Save trade list
    trades_out = OUT_DIR / f"portfolio_trades{out_suffix}.csv"
    trades_df[[
        "symbol", "module", "side", "entry_dt", "exit_dt",
        "entry_px", "exit_px", "stop_dist", "r_gross", "cost_r", "r_net",
        "reason", "hold_h"
    ]].to_csv(trades_out, index=False)
    print(f"\nTrades saved → {trades_out}")

    # Base scenario equity curve: $3,000, per-strategy FIXED risk.
    BASE_CAP  = 3000
    BASE_RISK = 1.0   # fallback for any module not in MODULE_RISK_PCT
    # Tag every trade with its module's fixed risk%; portfolio_equity() reads this
    # per-trade risk_pct column (line ~854) so the equity curve reflects real sizing.
    trades_df["risk_pct"] = trades_df["module"].map(MODULE_RISK_PCT).fillna(BASE_RISK)
    base_eq   = portfolio_equity(trades_df, BASE_CAP, BASE_RISK)
    eq_out    = OUT_DIR / f"portfolio_equity{out_suffix}.csv"
    base_eq.to_csv(eq_out, index=False)
    print(f"Equity curve saved → {eq_out}")

    # Per-strategy breakdown
    strat_rows = []
    for mod, grp in trades_df.groupby("module"):
        r  = grp["r_net"].dropna()
        gp = float(r[r > 0].sum())
        gl = float(abs(r[r < 0].sum()))
        strat_rows.append({
            "Module":   mod,
            "Symbol":   grp["symbol"].iloc[0],
            "N":        len(r),
            "WR%":      round(float((r > 0).mean() * 100), 1) if len(r) else 0,
            "AvgR":     round(float(r.mean()), 3) if len(r) else 0,
            "SumR":     round(float(r.sum()), 1),
            "PF":       round(gp / gl, 2) if gl > 0 else "inf",
            "MaxDD_R":  round(_max_dd_r(r.values), 2),
            "Verdict":  "TRADE" if float(r.mean()) > 0.08 else
                        ("MARGINAL" if float(r.mean()) > 0 else "REJECT"),
        })
    per_strat = pd.DataFrame(strat_rows).sort_values("SumR", ascending=False)

    # Per-symbol breakdown
    sym_rows = []
    for sym, grp in trades_df.groupby("symbol"):
        r  = grp["r_net"].dropna()
        gp = float(r[r > 0].sum())
        gl = float(abs(r[r < 0].sum()))
        sym_rows.append({
            "Symbol": sym,
            "N":      len(r),
            "WR%":    round(float((r > 0).mean() * 100), 1),
            "AvgR":   round(float(r.mean()), 3),
            "SumR":   round(float(r.sum()), 1),
            "PF":     round(gp / gl, 2) if gl > 0 else "inf",
        })
    per_sym = pd.DataFrame(sym_rows).sort_values("SumR", ascending=False)

    # Stress test: vary cost and risk
    print("\nRunning cost/risk stress tests...")
    stress_rows = []
    for cr in COST_LEVELS:
        # Drop the per-module risk_pct so the stress grid is a clean UNIFORM-risk
        # sensitivity (varies rk across all trades); the base scenario above keeps
        # the real per-strategy sizing.
        td = trades_df.drop(columns=["risk_pct"], errors="ignore").copy()
        td["r_net"] = td["r_gross"] - cr
        for rk in RISK_LEVELS:
            eq = portfolio_equity(td, BASE_CAP, rk)
            st = compute_stats(td, eq, BASE_CAP)
            blown = st["final_equity"] <= 0 or st["cagr_pct"] <= -100
            stress_rows.append({
                "CostR":   cr,
                "Risk%":   rk,
                "FinalEq": "BLOWN UP" if blown else f"${st['final_equity']:>12,.0f}",
                "WR%":     f"{st['win_rate_pct']:.1f}",
                "PF":      f"{st['profit_factor']:.2f}",
                "MaxDD%":  f"{st['max_dd_pct']:.1f}",
                "CAGR%":   "BLOWN" if blown else f"{st['cagr_pct']:.1f}",
            })
    stress_df = pd.DataFrame(stress_rows)

    # Yearly PnL table
    trades_df["year"] = trades_df["exit_dt"].dt.year
    yearly_rows = []
    for yr, grp in trades_df.groupby("year"):
        r  = grp["r_net"].dropna()
        gp = float(r[r > 0].sum())
        gl = float(abs(r[r < 0].sum()))
        yearly_rows.append({
            "Year": yr,
            "N":    len(r),
            "WR%":  round(float((r > 0).mean() * 100), 1),
            "SumR": round(float(r.sum()), 1),
            "PF":   round(gp / gl, 2) if gl > 0 else "inf",
        })
    yearly_df = pd.DataFrame(yearly_rows)

    # Worst losing streak
    r_seq = trades_df.sort_values("exit_dt")["r_net"].values
    max_streak = cur = 0
    for rv in r_seq:
        cur = (cur + 1) if rv < 0 else 0
        max_streak = max(max_streak, cur)

    # Build stats for base scenario
    base_stats = compute_stats(trades_df, base_eq, BASE_CAP)

    # REALISTIC ceiling: same trades, but position size capped at IC's real max-lot
    # (broker-sourced). Turns the unbounded fantasy into the honest linear-after-cap
    # number, reported on every run. Base curve/trades above are untouched.
    real_eq = realistic_capped_equity(trades_df, BASE_CAP, BASE_RISK)
    real_stats = compute_stats(trades_df, real_eq, BASE_CAP) if real_eq is not None else None
    if real_stats is not None:
        # where realism starts to matter: first exit where the capped curve falls >10%
        # below the fantasy curve (same trades/order, so the two align positionally).
        _bite = "n/a"
        if len(real_eq) == len(base_eq) and len(base_eq):
            ratio = real_eq["equity"].values / np.maximum(base_eq["equity"].values, 1e-9)
            below = np.where(ratio < 0.90)[0]
            if len(below):
                _bite = f"{pd.to_datetime(base_eq['exit_dt'].iloc[below[0]]):%Y-%m-%d}"
        realistic_lines = [
            "── REALISTIC CEILING (broker max-lot cap) ───────────────────────────",
            "  The 'Final equity' above is fixed-fractional with NO size cap (the",
            "  textbook fantasy — lots scale with equity forever). A real broker caps",
            "  lots per order (IC vol_max), so past a point your size — and dollar",
            "  growth — stops scaling and turns LINEAR. With IC's REAL max-lot applied:",
            f"    Realistic final equity : ${real_stats['final_equity']:,.0f}",
            f"    Realistic CAGR         : {real_stats['cagr_pct']:.1f}%  ({real_stats['years']:.1f} yrs)",
            f"    Realistic max DD       : {real_stats['max_dd_pct']:.1f}%",
            f"    Realism starts to bite : {_bite}  (capped curve >10% below fantasy)",
            f"    (uncapped 'fantasy'    : ${base_stats['final_equity']:,.0f})",
            "  NOTE: broker HARD limit; real slippage bites earlier/lower. From "
            f"${BASE_CAP:,} start — the capped number does NOT scale linearly with deposit.",
            "",
        ]
    else:
        realistic_lines = []

    # Print full report to console and file
    sep = "=" * 72
    lines = [
        sep,
        "PORTFOLIO BACKTEST — INSTITUTIONAL AUDIT",
        f"Generated : {pd.Timestamp.now():%Y-%m-%d %H:%M:%S}",
        f"Capital   : ${BASE_CAP:,}  |  Risk: per-strategy fixed "
        f"({min(MODULE_RISK_PCT.values()):.2f}-{max(MODULE_RISK_PCT.values()):.2f}%/trade)  |  Leverage: 1:500",
        sep,
        "",
        "── HEADLINE METRICS ─────────────────────────────────────────────────",
        f"  Period           : {trades_df['entry_dt'].min():%Y-%m-%d} → {trades_df['exit_dt'].max():%Y-%m-%d}",
        f"  Total trades     : {base_stats['trades']:,}",
        f"  Win rate         : {base_stats['win_rate_pct']:.1f}%",
        f"  Profit factor    : {base_stats['profit_factor']:.2f}",
        f"  Sum R (net)      : {base_stats['sum_r']:.2f}R",
        f"  Average R (net)  : {base_stats['avg_r']:.4f}R",
        f"  Median R (net)   : {base_stats['median_r']:.4f}R",
        f"  Max closed DD    : {base_stats['max_dd_pct']:.1f}%",
        f"  Worst loss streak: {max_streak} consecutive",
        f"  Final equity     : ${base_stats['final_equity']:,.0f}",
        f"  Net profit       : ${base_stats['net_profit']:,.0f}",
        f"  Total return     : {base_stats['total_return_pct']:.1f}%",
        f"  CAGR             : {base_stats['cagr_pct']:.1f}%  ({base_stats['years']:.1f} yrs)",
        "",
        *realistic_lines,
        "── PER-STRATEGY RANKING (sorted by SumR) ────────────────────────────",
        per_strat.to_string(index=False),
        "",
        "── PER-SYMBOL RESULTS ───────────────────────────────────────────────",
        per_sym.to_string(index=False),
        "",
        "── YEAR-BY-YEAR BREAKDOWN ───────────────────────────────────────────",
        yearly_df.to_string(index=False),
        "",
        "── COST / RISK STRESS TEST ($3,000 base) ────────────────────────────",
        stress_df.to_string(index=False),
        "",
        "── HOLDING TIME DISTRIBUTION ────────────────────────────────────────",
    ]
    hh = trades_df["hold_h"].dropna()
    lines += [
        f"  Average : {hh.mean():.1f}h  |  Median: {hh.median():.1f}h  |  Max: {hh.max():.0f}h",
        f"  <4h    : {(hh<4).mean()*100:.1f}%",
        f"  4-24h  : {((hh>=4)&(hh<=24)).mean()*100:.1f}%",
        f"  24-48h : {((hh>24)&(hh<=48)).mean()*100:.1f}%",
        f"  >48h   : {(hh>48).mean()*100:.1f}%",
        "",
        "── COST BREAKDOWN ───────────────────────────────────────────────────",
        f"  Avg all-in cost : {trades_df['cost_r'].mean():.4f}R per trade",
    ]
    for sym2, cv in trades_df.groupby("symbol")["cost_r"].mean().items():
        lines.append(f"    {sym2:<15}: {cv:.4f}R")
    lines += ["", sep, "END OF REPORT", sep]

    report_text = "\n".join(lines)
    report_out  = OUT_DIR / f"portfolio_report{out_suffix}.txt"
    with open(report_out, "w", encoding="utf-8") as f:
        f.write(report_text)

    print("\n" + report_text)
    print(f"\n── Files written ──────────────────────────────────────────────────")
    print(f"  {trades_out}")
    print(f"  {eq_out}")
    print(f"  {report_out}")


if __name__ == "__main__":
    main()
