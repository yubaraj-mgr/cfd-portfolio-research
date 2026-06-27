#!/usr/bin/env python3
"""
Failed-Continuation Reversal — does the OPPOSITE side of a *profitable* continuation
entry have a separate, diversifying edge once failure is objectively visible?

NO HINDSIGHT: original trades are pure event-anchors (entry time/price/stop only —
never their result). Failure triggers use only closed candles up to the trigger bar;
counter entry is the NEXT M15 open. Costs + slippage + IS/OOS. Research-only; the live
strategy is never modified or filtered.

Anchors  : USTEC_EMA20_Reclaim (long), USTEC_NR7_Short, US500_PDL_Sweep (long),
           US500_NR7_Short  — from portfolio_trades.csv (source-of-truth ledger).
Triggers : A no-follow-through · B level rejection · C structure-break · E exhaustion.
Counter  : opposite direction; stop {peak,atr1.5}; target {1R,2R,orig_SL}; tstop {16,32} M15.

    python run_failed_continuation_reversal_research.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LSR = HERE.parent / "liquidity_sweep_research"
sys.path.insert(0, str(LSR))
import config                                   # noqa: E402  (cost model, OOS split)
from lsr.indicators import atr, ema, adx, active_reference_levels  # noqa: E402

LEDGER = HERE.parent / "portfolio_trades.csv"
DATA = HERE / "data"
OOS = pd.Timestamp(config.OOS_START)
ASSETS = ["USTEC.a", "US500.a"]
MODULES = ["USTEC_EMA20_Reclaim", "USTEC_NR7_Short", "US500_PDL_Sweep", "US500_NR7_Short"]

# counter-strategy grid
STOPS = ["peak", "atr1.5"]
TARGETS = ["1.0", "2.0", "orig_sl"]
TSTOPS = [16, 32]
N_WIN = {"A": 12, "B": 12, "C": 16, "E": 16}     # M15 bars to look for each trigger
EXH_X = 1.5                                       # exhaustion: entry > X*ATR from H1 EMA20

SESS = {"asia": (1, 9), "london": (9, 14), "overlap": (14, 18), "ny_pm": (18, 22)}


def session_label(hours):
    out = np.full(len(hours), "off", dtype=object)
    for nm, (s, e) in SESS.items():
        out[(hours >= s) & (hours < e)] = nm
    return out


def load(sym, tf):
    p = DATA / f"{sym}_{tf}.parquet"
    return pd.read_parquet(p) if p.exists() else None


def cost_r(sym, stop_dist):
    if stop_dist <= 0:
        return 0.0
    spread = config.SPREAD_PRICE.get(sym, 0.0)
    comm = config.COMMISSION_PER_LOT.get(sym, 0.0)
    tick = config.TICK_SIZE.get(sym, 1.0)
    tv = config.TICK_VALUE_USD.get(sym, 1.0)
    return (spread + (comm * tick / tv if tv else 0.0)) / stop_dist


def d1_adx_map(m15, d1):
    """Yesterday's D1 ADX(14) per M15 bar (no lookahead) -> regime."""
    if d1 is None:
        return np.full(len(m15), np.nan)
    d = d1.copy()
    d["adx"] = adx(d, 14)
    d["key"] = [(pd.Timestamp(x) + pd.Timedelta(days=1)).date() for x in d["dt"].dt.date]
    f = d.drop_duplicates("key", keep="last").set_index("key")["adx"]
    full = pd.date_range(pd.Timestamp(min(f.index)), pd.Timestamp(max(f.index)), freq="D")
    f = f.reindex([x.date() for x in full]).ffill()
    return m15["dt"].dt.date.map(f).values.astype(float)


def simulate_counter(o, h, l, c, j0, cside, stop_price, tp, hold, sym, atrj):
    """Counter trade from bar j0 (entry=open[j0]). cside=-1 short, +1 long."""
    n = len(o)
    if j0 >= n:
        return None
    entry = o[j0]
    stop_dist = (stop_price - entry) if cside < 0 else (entry - stop_price)
    if not np.isfinite(stop_dist) or stop_dist <= 0:
        return None
    end = min(j0 + hold, n - 1)
    mfe = mae = 0.0
    rg = exitpx = reason = None
    for k in range(j0, end + 1):
        # favorable = move in counter direction
        fav = (entry - l[k]) if cside < 0 else (h[k] - entry)
        adv = (h[k] - entry) if cside < 0 else (entry - l[k])
        mfe = max(mfe, fav / stop_dist)
        mae = max(mae, adv / stop_dist)
        hit_sl = (h[k] >= stop_price) if cside < 0 else (l[k] <= stop_price)
        hit_tp = (l[k] <= tp) if cside < 0 else (h[k] >= tp)
        if hit_sl:                       # SL wins ties (conservative)
            rg, exitpx, reason = -1.0, stop_price, "SL"
        elif hit_tp:
            rg, exitpx, reason = abs(tp - entry) / stop_dist, tp, "TP"
        elif k == end:
            exitpx = c[k]
            rg = (entry - exitpx) / stop_dist if cside < 0 else (exitpx - entry) / stop_dist
            reason = "TIME"
        else:
            continue
        cr = cost_r(sym, stop_dist)
        return dict(entry=entry, exit_px=exitpx, reason=reason, hold=k - j0,
                    stop_dist=stop_dist, r_gross=rg, cost_r=cr, r_net=rg - cr,
                    mfe_r=round(mfe, 3), mae_r=round(mae, 3))
    return None


def main():
    led = pd.read_csv(LEDGER, parse_dates=["entry_dt"])
    led = led[led["module"].isin(MODULES)].copy()
    print("==== anchor modules (source-of-truth ledger; ORIGINAL results, FYI only) ====")
    print(led.groupby("module").agg(n=("module", "size"), orig_exp=("r_net", "mean"),
                                     orig_sum=("r_net", "sum")).round(3).to_string())

    rows = []
    anchor_link = []     # (orig r_net, counter r_net) for correlation, best-config only later
    for sym in ASSETS:
        m = load(sym, "M15"); h1 = load(sym, "H1"); d1 = load(sym, "D1")
        if m is None:
            print(f"[skip] {sym} no M15"); continue
        o = m["open"].values; hi = m["high"].values; lo = m["low"].values; c = m["close"].values
        m_dt = m["dt"].values.astype("datetime64[ns]")
        atr_m = atr(m, 14); ema20_m = ema(c, 20)
        refh, refl = active_reference_levels(hi, lo, 2)
        sess = session_label(m["dt"].dt.hour.values)
        adx_d = d1_adx_map(m, d1)
        # H1 features for exhaustion + sig-low
        h1_dt = h1["dt"].values.astype("datetime64[ns]")
        ema20_h1 = ema(h1["close"].values, 20); atr_h1 = atr(h1, 14)

        anc = led[led["symbol"] == sym]
        for a in anc.itertuples(index=False):
            P = float(a.entry_px); S = float(a.stop_dist)
            long_anchor = (a.side == "long"); cside = -1 if long_anchor else 1
            e = int(np.searchsorted(m_dt, np.datetime64(a.entry_dt), "left"))
            if e <= 0 or e + 4 >= len(m):
                continue
            ih = int(np.searchsorted(h1_dt, np.datetime64(a.entry_dt), "left"))
            if ih <= 0 or ih >= len(h1):
                continue
            # exhaustion distance at entry (use last COMPLETED H1 bar -> no lookahead)
            de = atr_h1[ih - 1]
            dist = (P - ema20_h1[ih - 1]) / de if (np.isfinite(de) and de > 0) else np.nan
            sig_lo = lo[e]; sig_hi = hi[e]              # entry M15 bar, used only at j>e
            regime = ("range" if adx_d[e] < 20 else "trend" if adx_d[e] > 25 else "mid") \
                if np.isfinite(adx_d[e]) else "na"

            # ---- find each trigger's M15 index (first occurrence) ----
            # peakat[X] = the failed move's extreme AS OF the trigger bar only (NO lookahead:
            # run_max/run_min are captured at the bar the trigger fires, before counter entry).
            trig = {}; peakat = {}
            run_max = -np.inf; run_min = np.inf
            for j in range(e + 1, min(e + max(N_WIN.values()) + 1, len(m) - 1)):
                run_max = max(run_max, hi[j]); run_min = min(run_min, lo[j])
                d = j - e
                if long_anchor:
                    if "A" not in trig and d <= N_WIN["A"] and run_max < P + 0.25 * S and c[j] < sig_lo:
                        trig["A"] = j; peakat["A"] = run_max
                    if "B" not in trig and d <= N_WIN["B"] and c[j] < P:
                        trig["B"] = j; peakat["B"] = run_max
                    if "C" not in trig and d <= N_WIN["C"] and d >= 2 and np.isfinite(refl[j]) \
                            and c[j] < refl[j] and hi[j] < run_max:
                        trig["C"] = j; peakat["C"] = run_max
                    if "E" not in trig and d <= N_WIN["E"] and np.isfinite(dist) and dist > EXH_X \
                            and np.isfinite(ema20_m[j]) and c[j] < ema20_m[j]:
                        trig["E"] = j; peakat["E"] = run_max
                else:  # short anchor -> counter long (mirror)
                    if "A" not in trig and d <= N_WIN["A"] and run_min > P - 0.25 * S and c[j] > sig_hi:
                        trig["A"] = j; peakat["A"] = run_min
                    if "B" not in trig and d <= N_WIN["B"] and c[j] > P:
                        trig["B"] = j; peakat["B"] = run_min
                    if "C" not in trig and d <= N_WIN["C"] and d >= 2 and np.isfinite(refh[j]) \
                            and c[j] > refh[j] and lo[j] > run_min:
                        trig["C"] = j; peakat["C"] = run_min
                    if "E" not in trig and d <= N_WIN["E"] and np.isfinite(dist) and dist < -EXH_X \
                            and np.isfinite(ema20_m[j]) and c[j] > ema20_m[j]:
                        trig["E"] = j; peakat["E"] = run_min

            # ---- simulate counter for each fired trigger across the grid ----
            for tg, j in trig.items():
                j0 = j + 1
                if j0 >= len(m):
                    continue
                peak = peakat[tg]      # extreme as-of the trigger bar (no lookahead)
                buf = max(0.10 * atr_m[j], 2 * config.SPREAD_PRICE.get(sym, 0.0))
                entry_px = o[j0]
                for stop in STOPS:
                    if stop == "peak":
                        # stop beyond the failed move's extreme (counter-short: above peak)
                        sp = (peak + buf) if long_anchor else (peak - buf)
                    else:  # atr1.5 — counter-short stops above entry, counter-long below
                        # use the COMPLETED trigger bar's ATR (atr_m[j]); atr_m[j0] would peek
                        sp = (entry_px + 1.5 * atr_m[j]) if long_anchor else (entry_px - 1.5 * atr_m[j])
                    sd = (sp - entry_px) if long_anchor else (entry_px - sp)
                    if not np.isfinite(sd) or sd <= 0:
                        continue
                    for tgt in TARGETS:
                        if tgt == "orig_sl":
                            tp = (P - S) if long_anchor else (P + S)
                        else:
                            rr = float(tgt)
                            tp = (entry_px - rr * sd) if long_anchor else (entry_px + rr * sd)
                        for ts in TSTOPS:
                            r = simulate_counter(o, hi, lo, c, j0, cside, sp, tp, ts, sym, atr_m[j0])
                            if r is None:
                                continue
                            r.update(asset=sym, module=a.module, anchor_side=a.side,
                                     trigger=tg, stop=stop, target=tgt, tstop=ts,
                                     dt=pd.Timestamp(a.entry_dt), session=sess[j0],
                                     regime=regime, orig_r=float(a.r_net),
                                     cfg=f"{tg}|{stop}|{tgt}|t{ts}")
                            rows.append(r)

    if not rows:
        print("No counter trades."); sys.exit(1)
    T = pd.DataFrame(rows)
    T.to_csv(HERE / "counter_trades.csv", index=False)
    pd.set_option("display.width", 240, "display.max_columns", 40)

    def blk(g):
        r = g["r_net"].values
        isr = g.loc[g.dt < OOS, "r_net"]; oosr = g.loc[g.dt >= OOS, "r_net"]
        ow = oosr[oosr > 0].sum(); ol = abs(oosr[oosr < 0].sum())
        return dict(n=len(r), win=round(float((r > 0).mean() * 100), 1),
                    exp=round(float(r.mean()), 4), med=round(float(np.median(r)), 4),
                    pf=round(float(r[r > 0].sum() / abs(r[r < 0].sum())), 2) if (r < 0).any() else np.inf,
                    sum_r=round(float(r.sum()), 1), is_sum=round(float(isr.sum()), 1),
                    oos_n=len(oosr), oos_sum=round(float(oosr.sum()), 1),
                    oos_pf=round(float(ow / ol), 2) if ol > 0 else np.inf)

    print(f"\nTotal counter trades: {len(T)} across {T['cfg'].nunique()} configs")

    print("\n==== RESULTS BY TRIGGER (best config per trigger by OOS sum, n>=80) ====")
    best_cfgs = {}
    for tg in ["A", "B", "C", "E"]:
        sub = T[T.trigger == tg]
        cand = []
        for cfg, g in sub.groupby("cfg"):
            b = blk(g)
            if b["n"] >= 80:
                b["cfg"] = cfg; cand.append(b)
        if not cand:
            print(f"  trigger {tg}: no config with >=80 trades"); continue
        cdf = pd.DataFrame(cand).sort_values("oos_sum", ascending=False)
        top = cdf.iloc[0]; best_cfgs[tg] = top["cfg"]
        print(f"\n-- trigger {tg}: best cfg {top['cfg']} --")
        print(cdf.head(3)[["cfg", "n", "win", "exp", "pf", "sum_r", "is_sum", "oos_sum", "oos_pf"]].to_string(index=False))

    print("\n==== POOLED expectancy by trigger (all configs) ====")
    print(T.groupby("trigger")["r_net"].agg(["count", "mean"]).round(4).to_string())

    # session / regime on the single best (trigger,cfg) overall
    allcfg = []
    for (tg, cfg), g in T.groupby(["trigger", "cfg"]):
        b = blk(g)
        if b["n"] >= 80:
            b.update(trigger=tg, cfg=cfg); allcfg.append(b)
    A = pd.DataFrame(allcfg).sort_values("oos_sum", ascending=False)
    print("\n==== TOP 10 configs overall (n>=80, by OOS sum) ====")
    print(A.head(10)[["trigger", "cfg", "n", "win", "exp", "pf", "is_sum", "oos_sum", "oos_pf"]].to_string(index=False))

    bestrow = A.iloc[0]; bt, bc = bestrow["trigger"], bestrow["cfg"]
    B = T[(T.trigger == bt) & (T.cfg == bc)]
    print(f"\n==== BEST OVERALL: {bc}  (n={len(B)}) — by SESSION ====")
    print(pd.DataFrame([{**blk(g), "session": s} for s, g in B.groupby("session")])
          [["session", "n", "win", "exp", "pf", "oos_sum"]].to_string(index=False))
    print(f"\n==== BEST OVERALL by REGIME ====")
    print(pd.DataFrame([{**blk(g), "regime": s} for s, g in B.groupby("regime")])
          [["regime", "n", "win", "exp", "pf", "oos_sum"]].to_string(index=False))
    print(f"\n==== BEST OVERALL by ASSET / anchor module ====")
    print(pd.DataFrame([{**blk(g), "module": s} for s, g in B.groupby("module")])
          [["module", "n", "win", "exp", "pf", "oos_sum"]].to_string(index=False))

    # ---- diversification vs original (on best config) ----
    print(f"\n==== DIVERSIFICATION vs ORIGINAL (best cfg {bc}) ====")
    corr = np.corrcoef(B["orig_r"], B["r_net"])[0, 1]
    ol = B["orig_r"] < 0
    print(f"corr(original R, counter R)           : {corr:+.3f}")
    print(f"counter exp when ORIGINAL LOST (n={int(ol.sum())}) : {B.loc[ol,'r_net'].mean():+.4f}")
    print(f"counter exp when ORIGINAL WON  (n={int((~ol).sum())}) : {B.loc[~ol,'r_net'].mean():+.4f}")
    print(f"P(counter wins | original lost)       : {(B.loc[ol,'r_net']>0).mean():.3f}")

    print(f"\n==== slippage stress (best cfg {bc}) ====")
    for frac in [0.0, 0.25, 0.5, 1.0]:
        radj = B["r_net"] - frac * np.array([config.SPREAD_PRICE.get(s, 0.0) for s in B["asset"]]) / B["stop_dist"]
        print(f"  slip {frac:.2f}xspread: exp={radj.mean():+.4f}  oos_sum={radj[B.dt>=OOS].sum():+.1f}")

    print(f"\nCounter DB: {HERE / 'counter_trades.csv'} ({len(T)} rows)")


if __name__ == "__main__":
    main()
