"""Macro-trend family gauntlet (USDX + ZN 10yr T-note), drought hunt 2.
Honest rules: signal on closed D1 bar t -> execute t+1 OPEN; entry-bar exit check;
gap fills at open; costs charged pessimistically. ASCII-only prints.
Engine: fast_sim from drought_hunt_helpers (parity-proven) for stop/target rules;
state_sim below adds ONLY exit-on-opposite-signal-at-next-open (same conventions).
"""
import pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = ROOT / "research" / "drought_hunt2"
sys.path.insert(0, str(ROOT / "research" / "dukascopy"))
from drought_hunt_helpers import fast_sim

DROUGHT = ("2013-01-01", "2017-12-31")
CHOP = ("2011-01-01", "2012-12-31")
MODERN = ("2018-01-01", "2026-12-31")


def load_yf(path):
    df = pd.read_csv(path)
    df["dt"] = pd.to_datetime(df["Date"])
    df = df.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close"})
    df = df[["dt", "open", "high", "low", "close"]].dropna().sort_values("dt").reset_index(drop=True)
    # sanity: drop bars with zero range AND equal to prev close duplicates are fine; drop bad rows
    df = df[(df.high >= df.low) & (df.low > 0)].reset_index(drop=True)
    pc = df["close"].shift(1)
    df["tr"] = pd.concat([(df.high - df.low), (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    df["ema20"] = df["close"].ewm(span=20, adjust=False, min_periods=20).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    df["don_hi55"] = df["high"].rolling(55).max().shift(1)
    df["don_lo55"] = df["low"].rolling(55).min().shift(1)
    df["don_hi20"] = df["high"].rolling(20).max().shift(1)
    df["don_lo20"] = df["low"].rolling(20).min().shift(1)
    df["mom252"] = df["close"] - df["close"].shift(252)
    return df


def state_sim(df, state, k, symbol, module):
    """state = +1/-1/0 series computed on CLOSED bars. Enter at next open when state
    flips to +-1; exit at next open when state flips away; disaster stop k*ATR with
    entry-bar check + gap fill at open. No TP. Same honesty conventions as fast_sim."""
    o, h, l, c = df.open.values, df.high.values, df.low.values, df.close.values
    atr, dt = df.atr14.values, df.dt.values
    st = state.values
    n = len(c); trades = []; pos = None
    for i in range(1, n):
        if pos is not None:
            side = pos["side"]
            # stop check on this bar (gap first)
            op, hi, lo = o[i], h[i], l[i]
            gap_sl = (op <= pos["sl"]) if side == 1 else (op >= pos["sl"])
            hit_sl = (lo <= pos["sl"]) if side == 1 else (hi >= pos["sl"])
            exit_px = None; reason = None
            if gap_sl:
                exit_px, reason = float(op), "SL_GAP"
            elif hit_sl:
                exit_px, reason = float(pos["sl"]), "SL"
            elif st[i - 1] != side:  # signal flipped on closed bar i-1 -> exit at open i
                exit_px, reason = float(op), "FLIP"
            if exit_px is not None:
                r = (exit_px - pos["entry_px"]) / pos["stop_dist"] * side
                trades.append(dict(symbol=symbol, module=module,
                                   side="long" if side == 1 else "short",
                                   entry_dt=pos["entry_dt"], exit_dt=dt[i],
                                   entry_px=pos["entry_px"], exit_px=exit_px,
                                   stop_dist=pos["stop_dist"], r=r, reason=reason,
                                   hold_h=i - pos["entry_i"]))
                pos = None
        if pos is None and st[i - 1] != 0 and (i - 2 < 0 or st[i - 2] != st[i - 1]):
            side = int(st[i - 1]); sd = k * atr[i - 1]
            if sd > 0 and not np.isnan(sd):
                epx = float(o[i])
                pos = dict(entry_i=i, entry_dt=dt[i], entry_px=epx, stop_dist=sd,
                           sl=epx - side * sd, side=side)
                # entry-bar stop check
                op, hi, lo = o[i], h[i], l[i]
                hit = (lo <= pos["sl"]) if side == 1 else (hi >= pos["sl"])
                if hit:
                    r = -1.0
                    trades.append(dict(symbol=symbol, module=module,
                                       side="long" if side == 1 else "short",
                                       entry_dt=pos["entry_dt"], exit_dt=dt[i],
                                       entry_px=epx, exit_px=float(pos["sl"]),
                                       stop_dist=sd, r=r, reason="SL", hold_h=0))
                    pos = None
    if pos is not None:
        i = n - 1; side = pos["side"]
        r = (float(c[i]) - pos["entry_px"]) / pos["stop_dist"] * side
        trades.append(dict(symbol=symbol, module=module, side="long" if side == 1 else "short",
                           entry_dt=pos["entry_dt"], exit_dt=dt[i], entry_px=pos["entry_px"],
                           exit_px=float(c[i]), stop_dist=pos["stop_dist"], r=r,
                           reason="END", hold_h=i - pos["entry_i"]))
    return trades


def cost_trades(trades, spread, swap_long_px, swap_short_px, mult=1.0):
    """spread & swaps in PRICE units. swap per CALENDAR night (pessimistic ~ Wed3x+wkd).
    Returns df with r_net."""
    if not trades:
        return pd.DataFrame()
    t = pd.DataFrame(trades)
    t["entry_dt"] = pd.to_datetime(t.entry_dt); t["exit_dt"] = pd.to_datetime(t.exit_dt)
    nights = (t.exit_dt.dt.normalize() - t.entry_dt.dt.normalize()).dt.days.clip(lower=0)
    swap_px = np.where(t.side.eq("long"), swap_long_px, swap_short_px) * nights
    t["cost_r"] = (spread * mult + np.abs(swap_px) * mult) / t.stop_dist
    # swaps here are all negative-carry magnitudes charged as cost (overcharge convention)
    t["r_net"] = t.r - t.cost_r
    return t


def stats(t, lo=None, hi=None):
    if len(t) == 0:
        return dict(n=0, net=0.0, win=0.0)
    m = t
    if lo:
        m = m[(m.exit_dt >= lo) & (m.exit_dt <= hi)]
    if len(m) == 0:
        return dict(n=0, net=0.0, win=0.0)
    return dict(n=len(m), net=round(float(m.r_net.sum()), 1),
                win=round(float((m.r_net > 0).mean()) * 100, 1))


def blocks3(t):
    if len(t) == 0:
        return []
    t = t.sort_values("exit_dt")
    lo, hi = t.exit_dt.min(), t.exit_dt.max()
    edges = pd.date_range(lo, hi, periods=4)
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        m = t[(t.exit_dt >= a) & (t.exit_dt < b + pd.Timedelta(days=1))]
        out.append((str(a.date()), str(b.date()), round(float(m.r_net.sum()), 1), len(m)))
    return out


def run_instrument(name, df, spread, swapL_px, swapS_px, start="2000-01-01"):
    df = df[df.dt >= start].reset_index(drop=True)
    o, h, l, c = df.open.values, df.high.values, df.low.values, df.close.values
    atr, dt = df.atr14.values, df.dt.values
    configs = []
    sig_l55 = (df.close > df.don_hi55).values
    sig_s55 = (df.close < df.don_lo55).values
    sig_l20 = (df.close > df.don_hi20).values
    sig_s20 = (df.close < df.don_lo20).values
    for k in (2, 3):
        configs.append((f"R1_don55_L_k{k}", "fast", sig_l55, +1, k, 5.0, 120))
        configs.append((f"R1_don55_S_k{k}", "fast", sig_s55, -1, k, 5.0, 120))
    configs.append(("R2_don20_L_k2", "fast", sig_l20, +1, 2, 4.0, 60))
    configs.append(("R2_don20_S_k2", "fast", sig_s20, -1, 2, 4.0, 60))
    st_ema = pd.Series(np.where(df.ema20 > df.ema50, 1, np.where(df.ema20 < df.ema50, -1, 0)),
                       index=df.index).where(df.ema50.notna(), 0).astype(int)
    st_mom = pd.Series(np.sign(df.mom252).fillna(0), index=df.index).astype(int)
    results = {}
    for name_c, kind, sig, side, k, tr_, mh in configs:
        raw = fast_sim(o, h, l, c, atr, sig, dt, side, k, tr_, mh, name, name_c)
        results[name_c] = raw
    results["R3_ema2050_state_k3"] = state_sim(df, st_ema, 3, name, "R3_ema2050")
    results["R4_mom252_state_k3"] = state_sim(df, st_mom, 3, name, "R4_mom252")
    print(f"\n===== {name} (bars {len(df)}, {str(df.dt.iloc[0].date())} -> {str(df.dt.iloc[-1].date())}, spread {spread}) =====")
    rows = []
    for cn, raw in results.items():
        for mult, tag in ((1.0, "1x"), (2.0, "2x"), (3.0, "3x")):
            t = cost_trades(raw, spread, swapL_px, swapS_px, mult)
            if mult == 1.0:
                full = stats(t)
                dr = stats(t, *DROUGHT); ch = stats(t, *CHOP); mo = stats(t, *MODERN)
                bl = blocks3(t)
                rows.append((cn, tag, full, dr, ch, mo, bl, t))
            else:
                rows.append((cn, tag, stats(t), stats(t, *DROUGHT), None, None, None, None))
    for cn, tag, full, dr, ch, mo, bl, t in rows:
        if tag == "1x":
            print(f"{cn:22s} 1x: full n={full['n']:4d} net={full['net']:8.1f} win={full['win']:4.1f}% | "
                  f"drought {dr['net']:7.1f} (n={dr['n']}) | chop11-12 {ch['net']:6.1f} | modern {mo['net']:7.1f}")
            print(f"{'':22s}     blocks: " + " | ".join(f"{a}..{b}: {r} (n={n})" for a, b, r, n in bl))
        else:
            print(f"{cn:22s} {tag}: full net={full['net']:8.1f} | drought {dr['net']:7.1f}")
    return {cn: t for cn, tag, full, dr, ch, mo, bl, t in rows if tag == "1x"}, results


if __name__ == "__main__":
    # USDX deep = yahoo DXY (web-validated); real BB spread 0.044 index pts (median 44 pts, point .001)
    dxy = load_yf(HERE / "web_dxy_yf.csv")
    usdx_tr, _ = run_instrument("USDX", dxy, spread=0.044,
                                swapL_px=1.54 * 0.001, swapS_px=6.97 * 0.001)
    # ZN: 1-tick spread + $7 commission (~0.007 pts) = 0.0226 pts; no swap (futures)
    zn = load_yf(HERE / "web_zn_yf.csv")
    zn_tr, _ = run_instrument("ZN", zn, spread=0.015625 + 0.007, swapL_px=0.0, swapS_px=0.0)
    # save 1x trade frames for corr/impact work
    for nm, d in [("USDX", usdx_tr), ("ZN", zn_tr)]:
        for cn, t in d.items():
            if t is not None and len(t):
                t.to_csv(HERE / f"raw_{nm}_{cn}.csv", index=False)
    print("\nsaved raw per-config trade files.")
