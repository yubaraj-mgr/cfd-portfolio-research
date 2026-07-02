#!/usr/bin/env python
"""ADVERSARIAL REVIEW round 1 -- money accounting + management path.

Independent replay of every trade in trades_XAUUSD_A_CM2_0.25pct.csv from the RAW
H1 csv, implementing the rules from SPEC.md + ASSUMPTIONS.md (written from the
documents, not copied from engine.py). Verifies, per trade:
  - entry px = next H1 open after signal candle
  - stop distance = 1.8 x ATR14(SMA) at signal close
  - full management path: gap fills at open, entry-bar exits, pessimistic
    stop-first ordering, BE at +1.5R, 50% partial at +3R, trail, emergency
    fakeout exit, 8-bar time stop, stop-never-loosens invariant
  - exit price / reason / bars_held / r_gross (position R, 0.5+0.5 legs)
  - all cost models incl. per-leg calendar-night swap
  - lot sizing (nearest step, min-lot skip test), risk_usd, pnl_usd,
    compounded equity chain
  - re-entry pause (3 gross losers -> 20 bars) and one-trade-at-a-time
Then prints 3 trades' cash P&L fully by hand.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DUKA = ROOT / "research" / "dukascopy" / "data"
OUT = ROOT / "research" / "breakout_runner" / "out"

EQ0 = 12000.0
RISK_PCT = 0.25
UPU = 100.0          # XAUUSD USD per unit per lot
VMIN = 0.01
SP_CM1 = 0.19
SP_SNAP = 0.20
SWAP_LS = (-1.572e-04, +6.074e-05)   # XAUUSD (long, short), signed as broker pays


def load_h1():
    df = pd.read_csv(DUKA / "XAUUSD.a_H1.csv")
    df.columns = [c.strip("<>").upper() for c in df.columns]
    df["dt"] = pd.to_datetime(df["DATE"] + " " + df["TIME"], format="%Y.%m.%d %H:%M:%S")
    df = df.rename(columns={"OPEN": "o", "HIGH": "h", "LOW": "l", "CLOSE": "c"})
    df = df[["dt", "o", "h", "l", "c"]].sort_values("dt").drop_duplicates("dt")
    df = df.reset_index(drop=True)
    # replicate the documented head trim (>=90% of next 200 gaps exactly 1h)
    gap = df["dt"].diff().dt.total_seconds().fillna(3600.0).values
    is_h = (gap == 3600.0).astype(float)
    frac = pd.Series(is_h[::-1]).rolling(min(200, len(df)), min_periods=1).mean().values[::-1]
    i0 = int(np.where(frac >= 0.9)[0][0])
    return df.iloc[i0:].reset_index(drop=True)


def replay(i, side, df, atr, verbose=False):
    """Independent management replay. i = signal candle index."""
    o = df["o"].values; h = df["h"].values; l = df["l"].values; c = df["c"].values
    dtv = df["dt"].values
    n = len(df)
    e = float(o[i + 1]); sd = 1.8 * float(atr[i])
    stop = e - side * sd
    rh = float(np.max(h[i - 20:i])); rl = float(np.min(l[i - 20:i]))
    bound = rh if side > 0 else rl
    be = part = t1r = pend = False
    ppx = None; pdt = None
    best = -np.inf
    stop_hist = [stop]
    log = []

    def tighten(s_, new):
        return max(s_, new) if side > 0 else min(s_, new)

    def r_of(px):
        return (px - e) * side / sd

    def result(px, dt_, reason, j):
        r_leg = r_of(px)
        rg = (0.5 * r_of(ppx) + 0.5 * r_leg) if part else r_leg
        return dict(exit_px=px, exit_dt=pd.Timestamp(dt_), reason=reason,
                    bars=j - (i + 1), rg=rg, part=part, ppx=ppx, pdt=pdt,
                    entry=e, sd=sd, stop_hist=stop_hist, log=log)

    def reason_stop():
        if part:
            return "runner_trail" if (stop - e) * side > 1e-9 else "partial+runner"
        if be and abs(stop - e) <= 1e-9:
            return "be_stop"
        return "stop"

    for j in range(i + 1, n):
        o_, h_, l_, c_ = float(o[j]), float(h[j]), float(l[j]), float(c[j])
        od = dtv[j]; cd = dtv[j] + np.timedelta64(1, "h")
        if pend:
            return result(o_, od, "time_stop", j)
        # open-gap block (order proven by the open being the first print)
        if (o_ - stop) * side <= 0:
            return result(o_, od, reason_stop(), j)
        if not part and (o_ - (e + side * 3 * sd)) * side >= 0:
            part, ppx, pdt = True, o_, pd.Timestamp(od)
            be = t1r = True
            stop = tighten(stop, e); stop_hist.append(stop)
            log.append((str(od), "gap partial at open %.4f" % o_))
        if not be and (o_ - (e + side * 1.5 * sd)) * side >= 0:
            be = t1r = True
            stop = tighten(stop, e); stop_hist.append(stop)
            log.append((str(od), "gap BE-arm at open"))
        adv = l_ if side > 0 else h_
        fav = h_ if side > 0 else l_
        # pessimistic: intra-bar stop first
        if (adv - stop) * side <= 0:
            return result(stop, cd, reason_stop(), j)
        if not part and (fav - (e + side * 3 * sd)) * side >= 0:
            part, ppx, pdt = True, e + side * 3 * sd, pd.Timestamp(cd)
            be = t1r = True
            stop = tighten(stop, e); stop_hist.append(stop)
            log.append((str(od), "partial 50%% at +3R = %.4f" % ppx))
        elif not be and (fav - (e + side * 1.5 * sd)) * side >= 0:
            be = t1r = True
            stop = tighten(stop, e); stop_hist.append(stop)
            log.append((str(od), "BE armed (+1.5R touch)"))
        if (fav - (e + side * 1.0 * sd)) * side >= 0:
            t1r = True
        if not be and (c_ - bound) * side < 0:
            return result(c_, cd, "fakeout_exit", j)
        if side * c_ > best:
            best = side * c_
        if part and np.isfinite(atr[j]):
            stop = tighten(stop, best * side - side * 2.5 * float(atr[j]))
            stop = tighten(stop, e)
            stop_hist.append(stop)
        if (j - (i + 1) + 1) >= 8 and not t1r:
            pend = True
            log.append((str(od), "time-stop armed"))
    # end of data
    j = n - 1
    return result(float(c[j]), dtv[j] + np.timedelta64(1, "h"), "end_of_data", j)


def costs(res, entry_dt):
    sd = res["sd"]; e = res["entry"]
    fr = SWAP_LS[0]  # replays below select by side
    return sd, e, fr


def main():
    df = load_h1()
    o = df["o"].values; c = df["c"].values; h = df["h"].values; l = df["l"].values
    pc = np.concatenate([[np.nan], c[:-1]])
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    atr = pd.Series(tr).rolling(14, min_periods=14).mean().values
    idx_of = {pd.Timestamp(t): k for k, t in enumerate(df["dt"].values)}

    tdf = pd.read_csv(OUT / "trades_XAUUSD_A_CM2_0.25pct.csv",
                      parse_dates=["dt_signal", "dt_entry", "dt_exit"])
    print("-> trades in csv:", len(tdf))

    bad = 0
    eq = EQ0
    prev_exit = None
    loser_run = 0
    pause_from = None   # (exit_bar_index)
    detail_picks = []
    for t in tdf.itertuples():
        i = idx_of[t.dt_signal]
        side = 1 if t.side == "long" else -1
        # entry timing
        assert df["dt"].iloc[i + 1] == t.dt_entry, f"entry bar mismatch {t.dt_signal}"
        res = replay(i, side, df, atr)
        sd = res["sd"]; e = res["entry"]
        ok = True
        def chk(name, a, b, tol=1e-6):
            nonlocal ok
            if isinstance(a, float) and isinstance(b, float):
                if not (abs(a - b) <= tol * max(1.0, abs(b))):
                    print(f"  MISMATCH {t.dt_signal} {name}: mine {a!r} vs csv {b!r}")
                    ok = False
            elif a != b:
                print(f"  MISMATCH {t.dt_signal} {name}: mine {a!r} vs csv {b!r}")
                ok = False
        chk("entry", e, float(t.entry))
        chk("stop_dist", sd, float(t.stop_dist))
        chk("initial_stop", e - side * sd, float(t.initial_stop))
        chk("exit_px", float(res["exit_px"]), float(t.exit_price))
        chk("reason", res["reason"], t.exit_reason)
        chk("bars", int(res["bars"]), int(t.bars_held))
        chk("r_gross", float(res["rg"]), float(t.r_gross))
        chk("partial", bool(res["part"]), bool(t.partial_fired))
        if res["part"]:
            chk("partial_px", float(res["ppx"]), float(t.partial_px))
        chk("exit_dt", res["exit_dt"], t.dt_exit)
        # stop never loosens
        sh = res["stop_hist"]
        mono = all((sh[k + 1] - sh[k]) * side >= -1e-12 for k in range(len(sh) - 1))
        if not mono:
            print(f"  STOP LOOSENED on {t.dt_signal}: {sh}")
            ok = False
        # costs
        fr = SWAP_LS[0 if side > 0 else 1]
        legs = [(res["pdt"], 0.5), (res["exit_dt"], 0.5)] if res["part"] else \
               [(res["exit_dt"], 1.0)]
        ent0 = pd.Timestamp(t.dt_entry).normalize()
        swap_r = 0.0
        for dt_, w in legs:
            nights = (pd.Timestamp(dt_).normalize() - ent0).days
            if nights > 0:
                swap_r += w * (-(nights * fr * e)) / sd
        rg = res["rg"]
        chk("r_cm1", rg - SP_CM1 / sd - swap_r, float(t.r_cm1))
        chk("r_cm1_noswap", rg - SP_CM1 / sd, float(t.r_cm1_noswap))
        chk("r_cm2", rg - 1.5 * SP_SNAP / sd - swap_r, float(t.r_cm2))
        chk("r_cm3", rg - 3.0 * SP_SNAP / sd - swap_r, float(t.r_cm3))
        # sizing + equity chain (CM2 is the run's cost model)
        lot_ideal = eq * RISK_PCT / 100.0 / (sd * UPU)
        if lot_ideal < VMIN - 1e-12:
            print(f"  SHOULD HAVE BEEN SKIPPED (min lot): {t.dt_signal}")
            ok = False
        lot = round(round(lot_ideal / VMIN) * VMIN, 8)
        risk = lot * sd * UPU
        chk("lot", lot, float(t.lot))
        chk("risk_usd", risk, float(t.risk_usd))
        chk("eq_at_entry", eq, float(t.equity_at_entry))
        pnl = (rg - 1.5 * SP_SNAP / sd - swap_r) * risk
        chk("pnl_usd", pnl, float(t.pnl_usd), tol=1e-9)
        eq += pnl
        chk("equity_after", eq, float(t.equity_after), tol=1e-9)
        # one-trade-at-a-time: signal must not predate previous exit's bar
        if prev_exit is not None and t.dt_signal < prev_exit - pd.Timedelta(hours=1):
            print(f"  OVERLAP: signal {t.dt_signal} before prev exit {prev_exit}")
            ok = False
        prev_exit = t.dt_exit
        # re-entry pause: after 3 consecutive gross losers, next signal > exit_bar+20
        if pause_from is not None:
            sig_bar = i
            if sig_bar <= pause_from + 20:
                print(f"  PAUSE VIOLATION: signal bar {sig_bar} <= {pause_from}+20")
                ok = False
            pause_from = None
        loser_run = loser_run + 1 if t.r_gross < 0 else 0
        if loser_run >= 3:
            # exit bar index of this trade
            exit_bar = i + 1 + int(t.bars_held)
            pause_from = exit_bar
        if not ok:
            bad += 1
        if len(detail_picks) < 12:
            detail_picks.append((t, res, swap_r))
    print(f"-> mismatched trades: {bad} / {len(tdf)}")

    # ---- 3 hand-audited trades printed in full cash detail
    tdf2 = tdf.reset_index()
    picks = []
    p1 = tdf2[(tdf2.partial_fired) & (tdf2.exit_reason == "runner_trail")].iloc[0]
    p2 = tdf2[tdf2.exit_reason == "time_stop"].iloc[0]
    p3 = tdf2[(tdf2.exit_reason == "stop") & (tdf2.r_gross < -1.0 - 1e-6)]
    p3 = p3.iloc[0] if len(p3) else tdf2[tdf2.exit_reason == "stop"].iloc[0]
    for tag, row in (("PARTIAL+RUNNER", p1), ("TIME_STOP", p2),
                     ("STOP (gap check: r < -1?)", p3)):
        i = idx_of[row.dt_signal]
        side = 1 if row.side == "long" else -1
        res = replay(i, side, df, atr)
        print("=" * 76)
        print(f"[{tag}] signal {row.dt_signal} side {row.side}")
        print(f"  signal candle OHLC {df.o.iloc[i]} {df.h.iloc[i]} {df.l.iloc[i]} "
              f"{df.c.iloc[i]}  ATR14(sig) {atr[i]:.4f}")
        print(f"  entry next open {df.dt.iloc[i+1]} @ {res['entry']}  "
              f"sdist {res['sd']:.4f}  init stop {res['entry']-side*res['sd']:.4f}")
        for d, msg in res["log"]:
            print("   ", d, msg)
        print(f"  exit {res['exit_dt']} @ {res['exit_px']} ({res['reason']})  "
              f"bars {res['bars']}  partial_px {res['ppx']}")
        # cash from first principles
        lot = float(row.lot); e = res["entry"]; sd = res["sd"]
        if res["part"]:
            cash_gross = 0.5 * lot * (res["ppx"] - e) * side * UPU \
                       + 0.5 * lot * (res["exit_px"] - e) * side * UPU
        else:
            cash_gross = lot * (res["exit_px"] - e) * side * UPU
        spread_usd = 1.5 * SP_SNAP * lot * UPU
        fr = SWAP_LS[0 if side > 0 else 1]
        ent0 = pd.Timestamp(row.dt_entry).normalize()
        legs = [(res["pdt"], 0.5), (res["exit_dt"], 0.5)] if res["part"] else \
               [(res["exit_dt"], 1.0)]
        swap_usd = 0.0
        for dt_, w in legs:
            nights = (pd.Timestamp(dt_).normalize() - ent0).days
            if nights > 0:
                swap_usd += w * nights * fr * e * lot * UPU  # signed as broker pays
        cash_net = cash_gross - spread_usd + swap_usd
        print(f"  CASH: gross {cash_gross:+.4f}  spread(CM2) -{spread_usd:.4f}  "
              f"swap {swap_usd:+.4f}  => net {cash_net:+.4f}")
        print(f"  CSV pnl_usd {row.pnl_usd:+.4f}   diff "
              f"{cash_net - row.pnl_usd:+.2e}")
        print(f"  R check: csv r_gross {row.r_gross:+.5f} mine {res['rg']:+.5f}  "
              f"csv r_cm2 {row.r_cm2:+.5f}")

    print("-> done")


if __name__ == "__main__":
    main()
