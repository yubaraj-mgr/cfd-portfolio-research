#!/usr/bin/env python3
"""
Regime-pause end-to-end test — does pausing a strategy when it's bleeding and
resuming when it recovers actually improve the equity, OUT OF SAMPLE?

Mechanism (causal, overlap-aware, event-driven):
  * Process each strategy's trades as a time-ordered stream of ENTRY/EXIT events.
  * State updates only on EXIT (closed info). consec losses -> pause at K.
  * While paused, SKIP entries (shadow-track them). Resume once `resume_wins`
    shadow/observed trades WIN (regime recovered). Then reset.
  * Equity = sum r_net of TAKEN trades only.

Anti-overfit gauntlet:
  * K in {2,3,4,5}, resume in {1 win, 2 wins}  (not one cherry-picked setting)
  * IS (<2023) AND OOS (>=2023) reported separately — must help on unseen data
  * RANDOM-PAUSE PLACEBO: skip the SAME number of trades at random positions
    (avg of 25 seeds). If streak-pause is not clearly better than random, FAKE.
  * Per-strategy consistency + the portfolio bottom line.
"""
import numpy as np
import pandas as pd

import portfolio_backtest_full as pbf

IS_END = np.datetime64("2023-01-01")


def msim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
         one_per_day=False, allow_overlap=False):
    high = h["high"].to_numpy(float); low = h["low"].to_numpy(float)
    close = h["close"].to_numpy(float); openp = h["open"].to_numpy(float)
    dts = h["dt"].to_numpy()
    days = pd.to_datetime(h["dt"]).dt.date.to_numpy()
    sig = signal.fillna(False).to_numpy()
    n = len(h)
    trades = []; op = []; last_day = None
    for i in range(1, n):
        hi, lo, cl = high[i], low[i], close[i]
        still = []
        for p in op:
            e, sd, tp = p["entry_px"], p["stop_dist"], p["tp"]
            bars = i - p["entry_i"]
            timeout = (max_hold > 0) and (bars >= max_hold)
            if side == 1:
                b_sl, b_tp = lo <= p["sl"], hi >= tp
            else:
                b_sl, b_tp = hi >= p["sl"], lo <= tp
            if b_sl:
                rv, expx, rsn = -1.0, p["sl"], "SL"
            elif b_tp:
                rv, expx, rsn = float(target_r), tp, "TP"
            elif timeout:
                rv, expx, rsn = (cl - e) / sd * side, cl, "TIMEOUT"
            else:
                still.append(p); continue
            trades.append(dict(symbol=symbol, module=module,
                               side=("long" if side == 1 else "short"),
                               entry_dt=dts[p["entry_i"]], entry_px=e, sl=p["sl"], tp=tp,
                               stop_dist=sd, entry_i=p["entry_i"], exit_dt=dts[i],
                               exit_px=expx, r=rv, reason=rsn, hold_h=i - p["entry_i"]))
        op = still
        if not bool(sig[i - 1]):
            continue
        if (not allow_overlap) and op:
            continue
        if one_per_day and days[i] == last_day:
            continue
        sd = float(stop_fn(h.iloc[i - 1]))
        if sd <= 0 or np.isnan(sd):
            continue
        epx = openp[i]
        op.append(dict(entry_px=epx, stop_dist=sd, entry_i=i,
                       sl=epx - side * sd, tp=epx + side * sd * target_r))
        if one_per_day:
            last_day = days[i]
    for p in op:
        rv = (close[-1] - p["entry_px"]) / p["stop_dist"] * side
        trades.append(dict(symbol=symbol, module=module,
                           side=("long" if side == 1 else "short"),
                           entry_dt=dts[p["entry_i"]], entry_px=p["entry_px"], sl=p["sl"],
                           tp=p["tp"], stop_dist=p["stop_dist"], entry_i=p["entry_i"],
                           exit_dt=dts[len(h) - 1], exit_px=close[-1], r=rv,
                           reason="END", hold_h=len(h) - 1 - p["entry_i"]))
    return trades


def collect():
    pbf.sim = msim
    fns = [lambda: pbf.audjpy_long(True, False), lambda: pbf.audjpy_short(True, False),
           lambda: pbf.gbpjpy_long(True, False),
           lambda: pbf.usdjpy_long(True, False), lambda: pbf.usdjpy_short(True, False),
           lambda: pbf.build_btc_trades(allow_overlap=True),
           pbf.build_ustec_trades, pbf.build_us500_trades, pbf.build_xauusd_trades,
           pbf.eurusd_failed_nr7_short,
           pbf.eurusd_mr_dipfade_long, pbf.usdjpy_mr_dipfade_long, pbf.usdchf_mr_stretch_short]
    rows = []
    for fn in fns:
        rows.extend(fn())
    df = pd.DataFrame(rows)
    df["cost"] = [pbf.cost_in_r(s, sd) for s, sd in zip(df["symbol"], df["stop_dist"])]
    df["r_net"] = df["r"] - df["cost"]
    return df


def pause_mask(g, K, resume_wins):
    ent = g["entry_dt"].values; ext = g["exit_dt"].values; rn = g["r_net"].values
    n = len(g)
    evs = [(ent[i], 1, i) for i in range(n)] + [(ext[i], 0, i) for i in range(n)]
    evs.sort(key=lambda e: (e[0], e[1]))          # exits (0) before entries (1) at same ts
    taken = np.zeros(n, bool)
    consec = 0; paused = False; pw = 0
    for _, typ, idx in evs:
        if typ == 1:
            if not paused:
                taken[idx] = True
        else:
            win = rn[idx] > 0
            if not paused:
                consec = 0 if win else consec + 1
                if consec >= K:
                    paused = True; pw = 0
            else:
                if win:
                    pw += 1
                    if pw >= resume_wins:
                        paused = False; consec = 0; pw = 0
    return taken


def pooled_metrics(sel):
    s = sel.sort_values("exit_dt")
    r = s["r_net"].values
    is_m = s["entry_dt"].values < IS_END
    eq = np.cumsum(r); dd = (eq - np.maximum.accumulate(eq)).min() if len(r) else 0
    return dict(n=len(r), is_sum=s.loc[is_m, "r_net"].sum(), oos_sum=s.loc[~is_m, "r_net"].sum(),
                oos_avg=s.loc[~is_m, "r_net"].mean() if (~is_m).any() else 0, dd=dd)


def apply_variant(df, fn_mask):
    keep = []
    for _, g in df.groupby("module"):
        g = g.reset_index(drop=True)
        keep.append(g[fn_mask(g)])
    return pd.concat(keep, ignore_index=True)


def main():
    print("Collecting trades (entry/exit/r) ...", flush=True)
    df = collect()
    print(f"trades: {len(df)}")
    base = pooled_metrics(df)
    print(f"\nBASELINE (take all): IS {base['is_sum']:+.0f}R | OOS {base['oos_sum']:+.0f}R "
          f"| OOS avg {base['oos_avg']:+.3f} | maxDD {base['dd']:.0f}R | n {base['n']}")

    print("\n==== STREAK-PAUSE variants (pooled, end-to-end) ====")
    print(f"{'variant':<16}{'IS_sum':>9}{'OOS_sum':>9}{'OOSavg':>8}{'maxDD':>8}{'n':>7}"
          f"{'ISΔ':>7}{'OOSΔ':>7}")
    print(f"{'baseline':<16}{base['is_sum']:>+9.0f}{base['oos_sum']:>+9.0f}{base['oos_avg']:>+8.3f}"
          f"{base['dd']:>8.0f}{base['n']:>7}{0:>7}{0:>7}")
    variants = [(K, rw) for rw in (1, 2) for K in (2, 3, 4, 5)]
    results = {}
    for K, rw in variants:
        sel = apply_variant(df, lambda g, K=K, rw=rw: pause_mask(g, K, rw))
        m = pooled_metrics(sel); results[(K, rw)] = (sel, m)
        name = f"K{K} resume{rw}"
        print(f"{name:<16}{m['is_sum']:>+9.0f}{m['oos_sum']:>+9.0f}{m['oos_avg']:>+8.3f}"
              f"{m['dd']:>8.0f}{m['n']:>7}{m['is_sum']-base['is_sum']:>+7.0f}"
              f"{m['oos_sum']-base['oos_sum']:>+7.0f}")

    # RANDOM-PAUSE PLACEBO matched to K2 resume1 skip-count, per module, avg 25 seeds
    print("\n==== PLACEBO: random pause of the SAME size as K2-resume1 (avg 25 seeds) ====")
    selK2 = results[(2, 1)][0]
    skip_per_mod = {}
    for mod, g in df.groupby("module"):
        kept = len(selK2[selK2["module"] == mod])
        skip_per_mod[mod] = len(g) - kept
    rand_is, rand_oos = [], []
    for seed in range(25):
        keep = []
        for mod, g in df.groupby("module"):
            g = g.reset_index(drop=True); n = len(g); ns = skip_per_mod[mod]
            rng = np.random.default_rng(seed * 1000 + hash(mod) % 997)
            taken = np.ones(n, bool)
            if 0 < ns <= n:
                taken[rng.choice(n, size=ns, replace=False)] = False
            keep.append(g[taken])
        m = pooled_metrics(pd.concat(keep, ignore_index=True))
        rand_is.append(m["is_sum"]); rand_oos.append(m["oos_sum"])
    mK2 = results[(2, 1)][1]
    print(f"  K2-resume1 (after losses): IS {mK2['is_sum']:+.0f}R | OOS {mK2['oos_sum']:+.0f}R")
    print(f"  RANDOM same-size skip     : IS {np.mean(rand_is):+.0f}R | OOS {np.mean(rand_oos):+.0f}R "
          f"(std {np.std(rand_oos):.0f})")
    edge_oos = mK2['oos_sum'] - np.mean(rand_oos)
    print(f"  => after-loss pausing beats random by OOS {edge_oos:+.0f}R "
          f"({edge_oos/max(np.std(rand_oos),1e-9):+.1f} sigma)")

    # Per-strategy consistency for the best OOS variant
    best = max(results, key=lambda k: results[k][1]["oos_sum"])
    print(f"\n==== PER-STRATEGY (best OOS variant: K{best[0]} resume{best[1]}) ====")
    print(f"{'module':<28}{'base OOS':>9}{'paused OOS':>11}{'Δ':>8}  skip%")
    improved = 0
    for mod, g in df.groupby("module"):
        g = g.reset_index(drop=True)
        bm = pooled_metrics(g)
        sm = pooled_metrics(g[pause_mask(g, best[0], best[1])])
        d = sm["oos_sum"] - bm["oos_sum"]
        improved += d > 0
        skip = (1 - sm["n"] / bm["n"]) * 100
        print(f"{mod:<28}{bm['oos_sum']:>+9.0f}{sm['oos_sum']:>+11.0f}{d:>+8.0f}  {skip:>4.0f}%")
    print(f"\n  strategies improved OOS: {improved}/{df['module'].nunique()}")
    df.to_csv("regime_pause_trades.csv", index=False)


if __name__ == "__main__":
    main()
