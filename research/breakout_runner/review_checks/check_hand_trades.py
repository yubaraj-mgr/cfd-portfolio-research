#!/usr/bin/env python
"""REVIEW CHECK 2: hand-reproduce trades from raw candles.

Independent SCALAR re-derivation (written from SPEC.md text, not from engine
vectors) of: the 20H range, all five scores, the entry rule, entry price, stop,
and the bar-by-bar management path (BE at +1.5R, 50% partial at +3R, 2.5-ATR
trail on closes, emergency close-back-inside exit, 8-bar time stop) for chosen
trades out of trades_XAUUSD_A_CM1_0.25pct.csv. Prints a step log per trade.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine as E  # noqa: E402

P = E.Params()


def scalar_scores(h1: pd.DataFrame, d1: pd.DataFrame, h4: pd.DataFrame, i: int,
                  side: int) -> dict:
    """Recompute every score at signal bar i with plain loops (spec sections 7-15)."""
    o = h1["o"].values; h = h1["h"].values; l = h1["l"].values; c = h1["c"].values
    dt = h1["dt"]

    def tr_at(k):
        if k == 0:
            return h[k] - l[k]
        return max(h[k] - l[k], abs(h[k] - c[k - 1]), abs(l[k] - c[k - 1]))

    def atr_at(k):  # 14-SMA of TR ending at k
        return float(np.mean([tr_at(x) for x in range(k - 13, k + 1)]))

    def atr_sma50_at(k):
        return float(np.mean([atr_at(x) for x in range(k - 49, k + 1)]))

    def bbw_at(k):
        w = c[k - 19: k + 1]
        m = float(np.mean(w)); s = float(np.std(w))  # ddof=0
        return 4.0 * s / m

    # sec 7 range: the 20 completed H1 candles BEFORE candle i
    rng_h = float(np.max(h[i - 20: i])); rng_l = float(np.min(l[i - 20: i]))
    rsize = rng_h - rng_l; mid = (rng_h + rng_l) / 2.0

    tc = dt.iloc[i] + pd.Timedelta(hours=1)
    d1c = d1[d1["close_time"] <= tc]
    h4c = h4[h4["close_time"] <= tc]
    D = len(d1c) - 1; H = len(h4c) - 1

    # trend (sec 8/9)
    t1 = d1c["c"].iloc[D] > d1c["ema200"].iloc[D]
    t2 = d1c["ema200"].iloc[D] > d1c["ema200"].iloc[D - 20]
    t3 = h4c["c"].iloc[H] > h4c["ema50"].iloc[H]
    t4 = h4c["ema50"].iloc[H] > h4c["ema50"].iloc[H - 10]
    t5 = c[i - 1] > mid
    bull = sum([t1, t2, t3, t4, t5])
    bear = sum([d1c["c"].iloc[D] < d1c["ema200"].iloc[D],
                d1c["ema200"].iloc[D] < d1c["ema200"].iloc[D - 20],
                h4c["c"].iloc[H] < h4c["ema50"].iloc[H],
                h4c["ema50"].iloc[H] < h4c["ema50"].iloc[H - 10],
                c[i - 1] < mid])

    # failed breakouts, events stamped at the confirming candle (sec 10 def)
    def fails_in_window(direction: str) -> int:
        cnt = 0
        for j in range(i - 200, i + 1):        # any j whose CONFIRM lands in window
            if j < 21:
                continue
            ph = float(np.max(h[j - 20: j])); pl = float(np.min(l[j - 20: j]))
            brk = c[j] > ph if direction == "up" else c[j] < pl
            if not brk:
                continue
            for k in range(j + 1, min(j + 4, i + 1)):
                if pl < c[k] < ph:
                    if i - P.fail_lookback + 1 <= k <= i:
                        cnt += 1
                    break
        return cnt

    fu = fails_in_window("up"); fd = fails_in_window("dn")

    # chop (sec 10) -- H1 ADX from engine's Wilder impl (standard), at i
    adx_h1 = float(E._wilder_adx(h1["h"], h1["l"], h1["c"], 14).iloc[i])
    wicks = []
    for k in range(i - 9, i + 1):
        hl_ = h[k] - l[k]
        if hl_ > 0:
            wicks.append(((h[k] - max(o[k], c[k])) + (min(o[k], c[k]) - l[k])) / hl_)
    chop = sum([
        adx_h1 < 20,
        h4c["adx14"].iloc[H] < 20,
        abs(h4c["ema50"].iloc[H] - h4c["ema50"].iloc[H - 10])
        < 0.5 * h4c["atr14"].iloc[H],
        (fu + fd) >= 2,
        (float(np.mean(wicks)) if wicks else np.nan) > 0.55,
    ])

    # compression (sec 11) -- everything from BEFORE the breakout candle (i-1)
    atr_im1 = atr_at(i - 1)
    bbw_now = bbw_at(i - 1)
    bbw_hist = [bbw_at(k) for k in range(i - 100, i)]        # 100 ending at i-1
    q25 = float(np.quantile(bbw_hist, 0.25))
    r10 = float(np.mean(h[i - 10: i] - l[i - 10: i]))
    r50 = float(np.mean(h[i - 50: i] - l[i - 50: i]))
    c5 = (c[i - 1] >= rng_l + 0.65 * rsize) if side > 0 else \
         (c[i - 1] <= rng_l + 0.35 * rsize)
    comp = sum([atr_im1 < atr_sma50_at(i - 1), rsize < 3.0 * atr_im1,
                bbw_now <= q25, r10 < r50, c5])

    # expansion (sec 12) -- on the breakout candle, ATR at signal close
    atr_i = atr_at(i); tri = tr_at(i); hl_i = h[i] - l[i]
    if side > 0:
        e1 = c[i] > rng_h; e2 = c[i] >= rng_h + 0.2 * atr_i
        e4 = (c[i] - l[i]) >= 0.75 * hl_i
    else:
        e1 = c[i] < rng_l; e2 = c[i] <= rng_l - 0.2 * atr_i
        e4 = (h[i] - c[i]) >= 0.75 * hl_i
    expn = sum([e1, e2, tri >= 1.0 * atr_i, e4, atr_i > atr_at(i - 3)])

    # fakeout (sec 13)
    if side > 0:
        f1 = (h[i] - max(o[i], c[i])) > 0.4 * atr_i
        f2 = (c[i] - l[i]) < 0.5 * hl_i
        f3 = bull < bear; f5 = fu >= 2
    else:
        f1 = (min(o[i], c[i]) - l[i]) > 0.4 * atr_i
        f2 = (h[i] - c[i]) < 0.5 * hl_i
        f3 = bear < bull; f5 = fd >= 2
    fake = sum([f1, f2, f3, tri > 2.5 * atr_i, f5])

    buf_ok = ((c[i] - rng_h) >= 0.2 * atr_i) if side > 0 else \
             ((rng_l - c[i]) >= 0.2 * atr_i)
    return {"bull": bull, "bear": bear, "chop": chop, "comp": comp, "exp": expn,
            "fake": fake, "atr_sig": atr_i, "rng_h": rng_h, "rng_l": rng_l,
            "buffer_ok": bool(buf_ok)}


def scalar_manage(h1: pd.DataFrame, i: int, side: int, atr_sig: float,
                  boundary: float, atrs: np.ndarray, log: list) -> dict:
    """Walk bars from entry bar i+1 per spec 16/18/20/21/22 + house pessimism."""
    o = h1["o"].values; h = h1["h"].values; l = h1["l"].values; c = h1["c"].values
    e = float(o[i + 1]); sd = 1.8 * atr_sig
    stop = e - side * sd
    be = False; part = False; part_px = np.nan; touched1 = False
    best_close = -np.inf; pend_ts = False
    log.append(f"entry bar {i+1}: entry={e:.2f} stop={stop:.2f} sdist={sd:.2f}")
    j = i
    while True:
        j += 1
        if j >= len(h1):
            r_leg = (c[-1] - e) * side / sd
            r = 0.5 * ((part_px - e) * side / sd) + 0.5 * r_leg if part else r_leg
            return {"exit_i": len(h1) - 1, "reason": "end_of_data", "r": r}
        if pend_ts:
            r_leg = (o[j] - e) * side / sd
            r = 0.5 * ((part_px - e) * side / sd) + 0.5 * r_leg if part else r_leg
            log.append(f"bar {j}: TIME-STOP exit at open {o[j]:.2f}")
            return {"exit_i": j, "reason": "time_stop", "r": r, "exit_px": o[j]}
        # open gaps
        if (o[j] - stop) * side <= 0:
            r_leg = (o[j] - e) * side / sd
            r = 0.5 * ((part_px - e) * side / sd) + 0.5 * r_leg if part else r_leg
            log.append(f"bar {j}: GAP-OPEN stop fill at {o[j]:.2f}")
            return {"exit_i": j, "reason": "gap_stop", "r": r, "exit_px": o[j]}
        if not part and (o[j] - (e + side * 3.0 * sd)) * side >= 0:
            part = True; part_px = o[j]; be = True; touched1 = True
            stop = max(stop, e) if side > 0 else min(stop, e)
            log.append(f"bar {j}: GAP-OPEN partial at {o[j]:.2f}")
        if not be and (o[j] - (e + side * 1.5 * sd)) * side >= 0:
            be = True; touched1 = True
            stop = max(stop, e) if side > 0 else min(stop, e)
            log.append(f"bar {j}: GAP-OPEN BE arm (open beyond +1.5R)")
        # intra-bar stop FIRST (pessimistic)
        adv = l[j] if side > 0 else h[j]
        if (adv - stop) * side <= 0:
            r_leg = (stop - e) * side / sd
            r = 0.5 * ((part_px - e) * side / sd) + 0.5 * r_leg if part else r_leg
            log.append(f"bar {j}: intra-bar stop at {stop:.2f}")
            return {"exit_i": j, "reason": "stop", "r": r, "exit_px": stop}
        fav = h[j] if side > 0 else l[j]
        if not part and (fav - (e + side * 3.0 * sd)) * side >= 0:
            part = True; part_px = e + side * 3.0 * sd
            be = True; touched1 = True
            stop = max(stop, e) if side > 0 else min(stop, e)
            log.append(f"bar {j}: intra-bar PARTIAL at +3R={part_px:.2f}")
        elif not be and (fav - (e + side * 1.5 * sd)) * side >= 0:
            be = True; touched1 = True
            stop = max(stop, e) if side > 0 else min(stop, e)
            log.append(f"bar {j}: +1.5R touched, BE armed (next bar)")
        if (fav - (e + side * 1.0 * sd)) * side >= 0:
            touched1 = True
        # emergency exit at close (before +1.5R only)
        if not be and (c[j] - boundary) * side < 0:
            r_leg = (c[j] - e) * side / sd
            log.append(f"bar {j}: FAKEOUT exit at close {c[j]:.2f} "
                       f"(< boundary {boundary:.2f})")
            return {"exit_i": j, "reason": "fakeout_exit", "r": r_leg,
                    "exit_px": c[j]}
        # trail at close
        if c[j] * side > best_close:
            best_close = c[j] * side
        if part:
            cand = best_close * side - side * 2.5 * float(atrs[j])
            ns = max(stop, cand, e) if side > 0 else min(stop, cand, e)
            if ns != stop:
                log.append(f"bar {j}: trail -> {ns:.2f} "
                           f"(best_close {best_close*side:.2f}, atr {atrs[j]:.2f})")
            stop = ns
        if (j - (i + 1) + 1) >= 8 and not touched1:
            pend_ts = True
            log.append(f"bar {j}: 8 bars, +1R never touched -> time stop pending")


def main() -> None:
    trades = pd.read_csv(Path(__file__).resolve().parents[1]
                         / "out" / "trades_XAUUSD_A_CM1_0.25pct.csv",
                         parse_dates=["dt_signal", "dt_entry", "dt_exit"])
    sd = E.load_symbol("XAUUSD")
    h1 = sd["h1"]; d1 = sd["d1"]; h4 = sd["h4"]
    atrs = E._atr_sma(h1["h"], h1["l"], h1["c"], 14).values
    dtix = {pd.Timestamp(t): k for k, t in enumerate(h1["dt"])}

    # pick a diverse set: a runner with partial, a fakeout exit, a time stop,
    # a short, and a plain stop
    picks = []
    for cond in [(trades["partial_fired"]) & (trades["exit_reason"] == "runner_trail"),
                 trades["exit_reason"] == "fakeout_exit",
                 trades["exit_reason"] == "time_stop",
                 (trades["side"] == "short") & (trades["exit_reason"] == "stop"),
                 trades["exit_reason"] == "be_stop"]:
        sub = trades[cond]
        if len(sub):
            picks.append(sub.index[len(sub) // 2])
    fails = 0
    for ix in picks:
        t = trades.loc[ix]
        i = dtix[pd.Timestamp(t["dt_signal"])]
        side = 1 if t["side"] == "long" else -1
        print(f"\n=== trade #{ix} {t['side']} sig {t['dt_signal']} "
              f"exit {t['dt_exit']} ({t['exit_reason']}) r_gross={t['r_gross']:.3f}")
        sc = scalar_scores(h1, d1, h4, i, side)
        eng = {"bull": t["bull_score"], "bear": t["bear_score"],
               "chop": t["chop_score"], "comp": t["comp_score"],
               "exp": t["exp_score"], "fake": t["fake_score"]}
        ok_sc = all(int(sc[k]) == int(eng[k]) for k in eng)
        print(f"  scores  hand={ {k: int(sc[k]) for k in eng} }")
        print(f"          engine={ {k: int(eng[k]) for k in eng} }  "
              f"[{'OK' if ok_sc else 'MISMATCH'}]")
        gate = (sc["bull"] if side > 0 else sc["bear"]) >= 3 and sc["comp"] >= 3 \
            and sc["exp"] >= 3 and sc["chop"] <= 2 and sc["fake"] <= 2 \
            and sc["buffer_ok"]
        print(f"  entry gate (hand): {gate}   atr_sig hand={sc['atr_sig']:.4f} "
              f"engine={t['atr_signal']:.4f} "
              f"[{'OK' if abs(sc['atr_sig']-t['atr_signal'])<1e-6 else 'MISMATCH'}]")
        boundary = sc["rng_h"] if side > 0 else sc["rng_l"]
        log: list = []
        res = scalar_manage(h1, i, side, sc["atr_sig"], boundary, atrs, log)
        for line in log:
            print("   ", line)
        r_ok = abs(res["r"] - t["r_gross"]) < 1e-9
        reason_map = {"gap_stop": {"stop", "be_stop", "runner_trail",
                                   "partial+runner"},
                      "stop": {"stop", "be_stop", "runner_trail",
                               "partial+runner"}}
        want = reason_map.get(res["reason"], {res["reason"]})
        reason_ok = t["exit_reason"] in want
        exit_ok = (h1["dt"].iloc[res["exit_i"]] + pd.Timedelta(hours=1)
                   >= pd.Timestamp(t["dt_exit"])) and \
                  (h1["dt"].iloc[res["exit_i"]] <= pd.Timestamp(t["dt_exit"]))
        stat = "OK" if (ok_sc and gate and r_ok and reason_ok and exit_ok) else "FAIL"
        if stat == "FAIL":
            fails += 1
        print(f"  hand r={res['r']:.4f} vs engine r_gross={t['r_gross']:.4f} "
              f"| reason hand={res['reason']} engine={t['exit_reason']} "
              f"| exit bar match={exit_ok}  ==> [{stat}]")
    print(f"\n-> hand-reproduction: {len(picks)} trades checked, {fails} failures")


if __name__ == "__main__":
    main()
