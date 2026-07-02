"""Shared, parity-validated helpers for the drought-hunt scripts.
fast_sim is the numpy re-implementation of pbf.sim (allow_overlap=False case), proven
identical to pbf.sim by the parity gate in drought_hunt.py. Import from here so the
scanner and the impact test use ONE engine."""
import pathlib
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA = ROOT / "research" / "dukascopy" / "data"


def load_h1(symbol):
    df = pd.read_csv(DATA / f"{symbol}_H1.csv")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], format="%Y.%m.%d %H:%M:%S")
    for c in ["open", "high", "low", "close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values("dt").reset_index(drop=True)
    pc = df["close"].shift(1)
    df["tr"] = pd.concat([(df.high - df.low).abs(), (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    ch = df["close"].diff()
    gain = ch.clip(lower=0).rolling(14, min_periods=14).mean()
    loss = (-ch.clip(upper=0)).rolling(14, min_periods=14).mean()
    df["rsi14"] = 100 - 100 / (1 + gain / loss.replace(0, np.nan))
    df["ema20"] = df["close"].ewm(span=20, adjust=False, min_periods=20).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    df["ema200"] = df["close"].ewm(span=200, adjust=False, min_periods=200).mean()
    df["ema50_slope"] = df["ema50"] - df["ema50"].shift(48)
    df["don_hi20"] = df["high"].rolling(20).max().shift(1)
    df["don_lo20"] = df["low"].rolling(20).min().shift(1)
    df["don_hi55"] = df["high"].rolling(55).max().shift(1)
    df["don_lo55"] = df["low"].rolling(55).min().shift(1)
    return df


def arrays(df):
    return (df["open"].values, df["high"].values, df["low"].values, df["close"].values,
            df["atr14"].values, df["dt"].values)


def families(df):
    up, dn = df["close"] > df["ema200"], df["close"] < df["ema200"]
    return {
        "don_break_L20": (df["close"] > df["don_hi20"], +1),
        "don_break_L55": (df["close"] > df["don_hi55"], +1),
        "don_break_S20": (df["close"] < df["don_lo20"], -1),
        "don_break_S55": (df["close"] < df["don_lo55"], -1),
        "pullback_L":    (up & (df["rsi14"] < 40) & (df["close"] > df["ema50"]), +1),
        "bounce_S":      (dn & (df["rsi14"] > 60) & (df["close"] < df["ema50"]), -1),
        "mom_L":         ((df["close"] > df["ema50"]) & (df["ema50_slope"] > 0), +1),
        "mom_S":         ((df["close"] < df["ema50"]) & (df["ema50_slope"] < 0), -1),
    }


def fast_sim(o, h, l, c, atr, sig, dt, side, k, target_r, max_hold, symbol, module):
    """numpy pbf.sim for allow_overlap=False/one_per_day=False. PARITY-VALIDATED.
    2026-07-02 HONEST-EXIT PORT (audit fixes, see docs/FABLE5_DESK_AUDIT.md): the
    same entry-bar exit check + gap-aware fills that landed in pbf.sim() were
    ported here so this reference engine stays in parity with the live path."""
    n = len(c); trades = []; i = 1; pos = None

    def _exit(pos, i, bars_held, allow_timeout=True):
        hi, lo, op = h[i], l[i], o[i]
        if side == 1:
            gap_sl, gap_tp = op <= pos["sl"], op >= pos["tp"]
            hit_sl, hit_tp = lo <= pos["sl"], hi >= pos["tp"]
        else:
            gap_sl, gap_tp = op >= pos["sl"], op <= pos["tp"]
            hit_sl, hit_tp = hi >= pos["sl"], lo <= pos["tp"]
        if gap_sl:                       # opened through the stop -> fill at open
            return float(op), (float(op) - pos["entry_px"]) / pos["stop_dist"] * side, "SL"
        if gap_tp:                       # opened through the target -> fill at open
            return float(op), (float(op) - pos["entry_px"]) / pos["stop_dist"] * side, "TP"
        if hit_sl:                       # both-hit intrabar = SL-first (conservative)
            return pos["sl"], -1.0, "SL"
        if hit_tp:
            return pos["tp"], float(target_r), "TP"
        if allow_timeout and (max_hold > 0) and (bars_held >= max_hold):
            return float(c[i]), (float(c[i]) - pos["entry_px"]) / pos["stop_dist"] * side, "TIMEOUT"
        return None

    def _record(pos, i, expx, r, reason, bars_held):
        trades.append(dict(symbol=symbol, module=module,
                           side="long" if side == 1 else "short",
                           entry_dt=pos["entry_dt"], exit_dt=dt[i],
                           entry_px=pos["entry_px"], exit_px=expx,
                           stop_dist=pos["stop_dist"], r=r, reason=reason, hold_h=bars_held))

    while i < n:
        if pos is not None:
            bars_held = i - pos["entry_i"]
            ex = _exit(pos, i, bars_held)
            if ex is not None:
                expx, r, reason = ex
                _record(pos, i, expx, r, reason, bars_held)
                pos = None
        if pos is None and sig[i - 1]:
            sd = k * atr[i - 1]
            if sd > 0 and not np.isnan(sd):
                epx = float(o[i])
                pos = dict(entry_i=i, entry_dt=dt[i], entry_px=epx, stop_dist=sd,
                           sl=epx - side * sd, tp=epx + side * sd * target_r)
                ex = _exit(pos, i, 0, allow_timeout=False)   # entry-bar check (hold 0)
                if ex is not None:
                    expx, r, reason = ex
                    _record(pos, i, expx, r, reason, 0)
                    pos = None
        i += 1
    if pos is not None:
        expx = float(c[n - 1]); r = (expx - pos["entry_px"]) / pos["stop_dist"] * side
        trades.append(dict(symbol=symbol, module=module, side="long" if side == 1 else "short",
                           entry_dt=pos["entry_dt"], exit_dt=dt[n - 1], entry_px=pos["entry_px"],
                           exit_px=expx, stop_dist=pos["stop_dist"], r=r, reason="END",
                           hold_h=n - 1 - pos["entry_i"]))
    return trades
