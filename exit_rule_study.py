#!/usr/bin/env python3
"""
Exit-rule study — is it worth adding break-even / trailing stops?

Replays EVERY portfolio trade bar-by-bar (same entries / stops / targets as the
real engine) and re-prices it under exit rules ARMED AT EVERY LEVEL 1R..6R:
  baseline   : current fixed SL + TP + timeout
  BE@KR      : move SL to entry once +K R reached            (K = 1..6)
  Trail1@KR  : trail SL 1R behind the peak, armed once +K R  (K = 2..6)

Costs applied identically across rules (same entry/stop). Tracks MFE so we can
see why a rule helps or hurts. The point of the high arming levels (3-6R) is to
protect the big 1:7 runners only AFTER they are deep in profit, instead of
choking them early.
"""
import numpy as np
import pandas as pd

import portfolio_backtest_full as pbf

# (name, type, arm-level R, give-back R for trail)
RULES_DEF = [
    ("BE@1R", "BE", 1.0, None), ("BE@2R", "BE", 2.0, None),
    ("BE@3R", "BE", 3.0, None), ("BE@4R", "BE", 4.0, None),
    ("BE@5R", "BE", 5.0, None), ("BE@6R", "BE", 6.0, None),
    ("Tr1@2R", "TRAIL", 2.0, 1.0), ("Tr1@3R", "TRAIL", 3.0, 1.0),
    ("Tr1@4R", "TRAIL", 4.0, 1.0), ("Tr1@5R", "TRAIL", 5.0, 1.0),
    ("Tr1@6R", "TRAIL", 6.0, 1.0),
]
RULES = [r[0] for r in RULES_DEF]


def _update_rule_stops(p, side):
    e, sd, mfe, bf = p["entry_px"], p["stop_dist"], p["mfe"], p["bestfav"]
    for name, typ, arm, gb in RULES_DEF:
        if mfe < arm:
            continue
        newsl = e if typ == "BE" else (bf - side * gb * sd)
        p["rsl"][name] = max(p["rsl"][name], newsl) if side == 1 else min(p["rsl"][name], newsl)


def instrumented_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                     one_per_day=False, allow_overlap=False):
    high = h["high"].to_numpy(float); low = h["low"].to_numpy(float)
    close = h["close"].to_numpy(float); openp = h["open"].to_numpy(float)
    dts = h["dt"].to_numpy()
    days = pd.to_datetime(h["dt"]).dt.date.to_numpy()
    sig = signal.fillna(False).to_numpy()
    n = len(h)
    trades = []; open_pos = []; last_day = None

    def finalize(p, rval, reason, exit_px, i):
        for rk in RULES:
            if not p["rdone"][rk]:
                p["rr"][rk] = rval; p["rdone"][rk] = True
        p["base_r"] = rval; p["reason"] = reason; p["hold_h"] = i - p["entry_i"]
        p["exit_i"] = i; p["exit_px"] = exit_px
        p["entry_dt"] = dts[p["entry_i"]]; p["exit_dt"] = dts[i]
        trades.append(p)

    for i in range(1, n):
        hi, lo, cl = high[i], low[i], close[i]
        still = []
        for p in open_pos:
            e, sd, tp = p["entry_px"], p["stop_dist"], p["tp"]
            bars = i - p["entry_i"]
            timeout = (max_hold > 0) and (bars >= max_hold)
            for rk in RULES:
                if p["rdone"][rk]:
                    continue
                rsl = p["rsl"][rk]
                if side == 1:
                    h_sl, h_tp = lo <= rsl, hi >= tp
                else:
                    h_sl, h_tp = hi >= rsl, lo <= tp
                if h_sl:
                    p["rr"][rk] = (rsl - e) / sd * side; p["rdone"][rk] = True
                elif h_tp:
                    p["rr"][rk] = float(target_r); p["rdone"][rk] = True
                elif timeout:
                    p["rr"][rk] = (cl - e) / sd * side; p["rdone"][rk] = True
            if side == 1:
                b_sl, b_tp = lo <= p["sl"], hi >= tp
            else:
                b_sl, b_tp = hi >= p["sl"], lo <= tp
            if b_sl:
                finalize(p, -1.0, "SL", p["sl"], i)
            elif b_tp:
                finalize(p, float(target_r), "TP", tp, i)
            elif timeout:
                finalize(p, (cl - e) / sd * side, "TIMEOUT", cl, i)
            else:
                fav = hi if side == 1 else lo
                fr = (fav - e) / sd * side
                if fr > p["mfe"]:
                    p["mfe"] = fr
                p["bestfav"] = max(p["bestfav"], fav) if side == 1 else min(p["bestfav"], fav)
                _update_rule_stops(p, side)
                still.append(p)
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
        sl = epx - side * stop_d
        tp = epx + side * stop_d * target_r
        open_pos.append(dict(
            symbol=symbol, module=module, side=("long" if side == 1 else "short"),
            entry_px=epx, stop_dist=stop_d, entry_i=i, tp=tp, sl=sl,
            mfe=0.0, bestfav=epx,
            rsl={rk: sl for rk in RULES}, rdone={rk: False for rk in RULES},
            rr={rk: None for rk in RULES},
        ))
        if one_per_day:
            last_day = days[i]

    for p in open_pos:
        finalize(p, (close[-1] - p["entry_px"]) / p["stop_dist"] * side, "END", close[-1], n - 1)
    return trades


def collect_all():
    pbf.sim = instrumented_sim
    fns = [
        lambda: pbf.audjpy_long(True, False), lambda: pbf.audjpy_short(True, False),
        lambda: pbf.gbpjpy_long(True, False),
        lambda: pbf.usdjpy_long(True, False), lambda: pbf.usdjpy_short(True, False),
        lambda: pbf.build_btc_trades(allow_overlap=True),
        pbf.build_ustec_trades, pbf.build_us500_trades, pbf.build_xauusd_trades,
        pbf.eurusd_failed_nr7_short,
        pbf.eurusd_mr_dipfade_long, pbf.usdjpy_mr_dipfade_long, pbf.usdchf_mr_stretch_short,
    ]
    all_t = []
    for fn in fns:
        all_t.extend(fn())
    return all_t


def metrics(rnet):
    r = np.asarray(rnet, float)
    eq = np.cumsum(r); dd = (eq - np.maximum.accumulate(eq)).min()
    gw = r[r > 0].sum(); gl = -r[r < 0].sum()
    return dict(n=len(r), win=(r > 0).mean() * 100, avg=r.mean(), sum=r.sum(),
                pf=(gw / gl) if gl > 0 else float("inf"), dd=dd)


def main():
    print("Replaying every trade with BE/Trail armed at 1R..6R ...", flush=True)
    trades = collect_all()
    df = pd.DataFrame(trades)
    for rk in RULES:
        df[rk] = df["rr"].apply(lambda d, k=rk: float(d[k]))
    df["cost_r"] = df.apply(lambda t: pbf.cost_in_r(t["symbol"], t["stop_dist"]), axis=1)
    df = df.sort_values("exit_dt").reset_index(drop=True)

    cols = {"baseline": df["base_r"] - df["cost_r"]}
    for rk in RULES:
        cols[rk] = df[rk] - df["cost_r"]

    base_sum = cols["baseline"].sum()
    print(f"\nTrades replayed: {len(df)}  (baseline check ~+5,707R)")
    print("\n==== PORTFOLIO-WIDE: every exit rule (after costs) ====")
    print(f"{'rule':>10} {'SumR':>9} {'avgR':>8} {'win%':>7} {'PF':>6} {'maxDD_R':>9} {'vs base':>9}")
    for key in ["baseline"] + RULES:
        m = metrics(cols[key])
        print(f"{key:>10} {m['sum']:>+9.0f} {m['avg']:>+8.3f} {m['win']:>6.1f}% "
              f"{m['pf']:>6.2f} {m['dd']:>9.1f} {m['sum']-base_sum:>+9.0f}")

    print("\n==== MFE diagnostics ====")
    sl_mask = df["reason"] == "SL"
    for lv in [1, 2, 3, 4, 5, 6]:
        print(f"  of stopped-out losers, % that first reached +{lv}R: "
              f"{(df.loc[sl_mask, 'mfe'] >= lv).mean()*100:5.1f}%")

    print("\n==== PER-MODULE: baseline vs its BEST rule ====")
    print(f"{'module':<28}{'RR':>3}{'baseSumR':>10}   best-rule (delta)")
    for mod, g in df.groupby("module"):
        idx = g.index
        rr = int(round((g['tp'] - g['entry_px']).abs().div(g['stop_dist']).median()))
        sums = {k: cols[k][idx].sum() for k in ["baseline"] + RULES}
        best = max(sums, key=sums.get)
        tag = "baseline (none beats it)" if best == "baseline" else \
              f"{best}  ({sums[best]-sums['baseline']:+.0f}R)"
        print(f"{mod:<28}{rr:>3}{sums['baseline']:>+10.0f}   {tag}")

    df.drop(columns=["rsl", "rdone", "rr"], errors="ignore").to_csv(
        "exit_rule_study_trades.csv", index=False)
    print("\nSaved exit_rule_study_trades.csv")


if __name__ == "__main__":
    main()
