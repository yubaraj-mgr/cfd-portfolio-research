#!/usr/bin/env python3
"""
Loss-pattern brute force — is there a HIDDEN, ROBUST condition under which a
strategy's expectancy goes negative (i.e. a slice worth filtering out)?

Anti-curve-fit discipline:
  * We look for NEGATIVE EXPECTANCY (avg R) slices, not "where losses are"
    (losses are everywhere at 25% win rate).
  * A slice only counts if it is negative in BOTH in-sample (<2023) AND
    out-of-sample (>=2023), with n_IS>=25 and n_OOS>=15. Survive-OOS-or-die.
  * We report how many slices were tested vs flagged (multiple-testing context):
    ~5% of slices look bad by pure chance, so a real signal must beat that.

Brute-forces these dimensions per strategy AND pooled:
  session, day-of-week, month, turn-of-month, volatility rank, ATR%, D1 trend
  slope (50 & 200), distance-from-D1-EMA50, stop size (xATR), after-win/loss,
  consecutive-loss streak.
"""
import numpy as np
import pandas as pd

import portfolio_backtest_full as pbf

IS_END = pd.Timestamp("2023-01-01")
MIN_IS, MIN_OOS = 25, 15


def capture_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                one_per_day=False, allow_overlap=False):
    high = h["high"].to_numpy(float); low = h["low"].to_numpy(float)
    close = h["close"].to_numpy(float); openp = h["open"].to_numpy(float)
    dts = h["dt"].to_numpy()
    days = pd.to_datetime(h["dt"]).dt.date.to_numpy()
    sig = signal.fillna(False).to_numpy()
    n = len(h)
    trades = []; open_pos = []; last_day = None

    def feat(i):
        s = h.iloc[i - 1]                       # signal bar (causal)
        r = h.iloc[i]                           # entry bar
        atr = float(s.get("atr14", np.nan))
        d1e = float(s.get("d1_ema50", np.nan))
        return dict(
            hour=int(r["hour"]), dow=int(r["dow"]), month=int(r["month"]),
            dom=int(pd.Timestamp(r["dt"]).day),
            atrpct=float(s.get("atrpct", np.nan)),
            volrank=float(s.get("atr_rank200", np.nan)),
            slope50=float(s.get("d1_slope50", np.nan)),
            slope200=float(s.get("d1_slope200", np.nan)),
            dist_ema=(float(s["close"]) - d1e) / atr if atr > 0 else np.nan,
        )

    for i in range(1, n):
        hi, lo, cl = high[i], low[i], close[i]
        still = []
        for p in open_pos:
            e, sd, tp = p["entry_px"], p["stop_dist"], p["tp"]
            bars = i - p["entry_i"]
            timeout = (max_hold > 0) and (bars >= max_hold)
            if side == 1:
                b_sl, b_tp = lo <= p["sl"], hi >= tp
            else:
                b_sl, b_tp = hi >= p["sl"], lo <= tp
            if b_sl:
                rval = -1.0
            elif b_tp:
                rval = float(target_r)
            elif timeout:
                rval = (cl - e) / sd * side
            else:
                still.append(p); continue
            p["r"] = rval; p["entry_dt"] = dts[p["entry_i"]]
            trades.append(p)
        open_pos = still

        if not bool(sig[i - 1]):
            continue
        if (not allow_overlap) and open_pos:
            continue
        if one_per_day and days[i] == last_day:
            continue
        stop_d = float(stop_fn(h.iloc[i - 1]))
        if stop_d <= 0 or np.isnan(stop_d):
            continue
        epx = openp[i]
        f = feat(i)
        atr_sig = float(h.iloc[i - 1].get("atr14", np.nan))
        f["stop_ratio"] = stop_d / atr_sig if atr_sig > 0 else np.nan
        open_pos.append(dict(symbol=symbol, module=module, entry_px=epx, stop_dist=stop_d,
                             entry_i=i, sl=epx - side * stop_d, tp=epx + side * stop_d * target_r,
                             **f))
        if one_per_day:
            last_day = days[i]
    for p in open_pos:
        p["r"] = (close[-1] - p["entry_px"]) / p["stop_dist"] * side
        p["entry_dt"] = dts[p["entry_i"]]
        trades.append(p)
    return trades


def collect():
    pbf.sim = capture_sim
    fns = [lambda: pbf.audjpy_long(True, False), lambda: pbf.audjpy_short(True, False),
           lambda: pbf.gbpjpy_long(True, False),
           lambda: pbf.usdjpy_long(True, False), lambda: pbf.usdjpy_short(True, False),
           lambda: pbf.build_btc_trades(allow_overlap=True),
           pbf.build_ustec_trades, pbf.build_us500_trades, pbf.build_xauusd_trades,
           pbf.eurusd_failed_nr7_short,
           pbf.eurusd_mr_dipfade_long, pbf.usdjpy_mr_dipfade_long, pbf.usdchf_mr_stretch_short]
    t = []
    for fn in fns:
        t.extend(fn())
    return pd.DataFrame(t)


def binned(df):
    """Return dict feature_name -> Series of bin labels (categorical or terciles
    with edges learned from IS only to avoid lookahead)."""
    out = {}
    out["session"] = pd.cut(df["hour"], [-1, 7, 15, 23], labels=["asia", "london", "us"])
    out["dow"] = df["dow"].map({0: "Mon", 1: "Tue", 2: "Wed", 3: "Thu", 4: "Fri"}).fillna("wknd")
    out["month"] = df["month"]
    out["tom"] = pd.cut(df["dom"], [0, 5, 24, 31], labels=["start", "mid", "end"])
    out["after"] = pd.Series(np.where(df["prev_r"] < 0, "after_loss", "after_win"), index=df.index)
    out["streak"] = pd.Series(np.where(df["streak"] >= 2, "2+_losses",
                                       df["streak"].astype(str) + "_loss"), index=df.index)
    is_mask = df["entry_dt"] < IS_END.to_datetime64()
    for col in ["volrank", "atrpct", "slope50", "slope200", "dist_ema", "stop_ratio"]:
        x = df[col]
        edges = x[is_mask].quantile([0.0, 1 / 3, 2 / 3, 1.0]).values
        edges = np.unique(edges)
        if len(edges) < 3:
            out[col] = pd.Series(["all"] * len(df), index=df.index)
        else:
            out[col] = pd.cut(x, edges, labels=[f"{col}_lo", f"{col}_mid", f"{col}_hi"][:len(edges) - 1],
                              include_lowest=True)
    return out


def scan(df, label):
    df = df.sort_values("entry_dt").reset_index(drop=True)
    df["prev_r"] = df["r"].shift(1).fillna(0)
    sl = (df["r"] < 0).astype(int)
    streak = np.zeros(len(df), int)
    c = 0
    for k in range(len(df)):
        streak[k] = c
        c = c + 1 if sl.iloc[k] else 0
    df["streak"] = streak
    bins = binned(df)
    is_m = df["entry_dt"] < IS_END.to_datetime64()
    base_is, base_oos = df.loc[is_m, "r"].mean(), df.loc[~is_m, "r"].mean()
    tested = flagged = 0
    hits = []
    for fname, labels in bins.items():
        for b in pd.unique(labels.dropna()):
            m = labels == b
            ris, roos = df.loc[m & is_m, "r"], df.loc[m & ~is_m, "r"]
            if len(ris) < MIN_IS or len(roos) < MIN_OOS:
                continue
            tested += 1
            if ris.mean() < 0 and roos.mean() < 0:        # NEGATIVE in BOTH periods
                flagged += 1
                hits.append((fname, b, ris.mean(), len(ris), roos.mean(), len(roos)))
    print(f"\n### {label}  (base avgR  IS {base_is:+.3f} / OOS {base_oos:+.3f}, "
          f"n {len(df)})  tested {tested} slices, flagged {flagged}")
    if not hits:
        print("    no robust negative-expectancy slice (negative in BOTH IS and OOS).")
    for fname, b, mi, ni, mo, no in sorted(hits, key=lambda x: x[2] + x[4]):
        print(f"    [{fname}={b}]  IS {mi:+.3f}R (n{ni})  |  OOS {mo:+.3f}R (n{no})")
    return tested, flagged


def main():
    print("Collecting trades with entry-context features ...", flush=True)
    df = collect()
    print(f"trades: {len(df)}")
    print("\n" + "=" * 78)
    print("PORTFOLIO POOLED")
    print("=" * 78)
    T, F = scan(df.copy(), "ALL STRATEGIES POOLED")
    print("\n" + "=" * 78)
    print("PER-STRATEGY")
    print("=" * 78)
    for mod, g in df.groupby("module"):
        t, f = scan(g.copy(), mod)
        T += t; F += f
    print("\n" + "=" * 78)
    print(f"TOTAL slices tested: {T}  |  flagged (neg in BOTH IS+OOS): {F}  "
          f"({F/T*100:.1f}%)  — chance alone ~ a few %")
    print("If flagged% is near chance and hits are scattered/incoherent -> NO real edge in the losses.")
    df.to_csv("loss_pattern_trades.csv", index=False)
    print("Saved loss_pattern_trades.csv")


if __name__ == "__main__":
    main()
