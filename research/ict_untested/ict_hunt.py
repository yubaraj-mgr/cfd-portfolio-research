"""ICT untested-remainder hunt — 2026-07-03 (user order: "run this untested one, every pair").

PRE-REGISTERED. The ICT concepts NOT previously tested by name in this repo:
  1. FVG (fair value gap / imbalance): 3-candle gap with a displacement middle candle;
     enter on the first closed-bar retrace INTO the gap while holding above/below it.
  2. Order block (OB): last opposite candle before a displacement move that breaks its
     extreme; enter on the first closed-bar retrace into the OB zone.
Both directions, displacement k in {1.0, 1.5} x ATR14 body, RR {3, 5, 7}, zone expiry
48 bars, one entry per zone, allow_overlap=False, stop = zone far edge floored 1xATR14.
Already-settled ICT pieces (do NOT re-run): structure/BOS/CHoCH (survivor, longs),
sweeps/turtle-soup (rejected), premium/discount + OTE pullbacks (5x null), kill-zone
time filters (null), PDL/PDH sweeps (cut/flagged).
PRIOR (on record before running): these are pullback-into-zone entries; that family is
0-for-6 in this repo. Silver Bullet / AMD deliberately NOT added: time-windowed
sub-variants of FVG would multiply trials; only justified if base FVG shows life.

GATES (identical to research/structure_edge_all/): root screen = both halves
(2018-2022-06 / 2022-07-2026) positive + PF > 1.05 + N >= 30; deep gate = Dukascopy,
PF > 1.05 + both midpoint halves positive; drought = 2013-2018 sum; 2x cost stress =
sum(r_gross - 2*cost_r) > 0. Signals on CLOSED bars only; pbf.sim enters next open;
costs = pbf.apply_costs (baseline 9).

WARNING: module-level code — importing this file re-runs the whole hunt.
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

SYMBOLS = ["XAUUSD.a", "US500.a", "USTEC.a", "BTCUSD.a", "EURUSD.a", "USDJPY.a",
           "AUDJPY.a", "GBPJPY.a", "USDCHF.a"]
RRS = (3.0, 5.0, 7.0)
DISPS = (1.0, 1.5)
EXPIRY = 48
SPLIT = pd.Timestamp("2022-07-01")
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")


def build_zone_signal(h, family, direction, k):
    """Return (sig bool array, stop-dist float array) for retrace-into-zone entries.
    family: 'fvg' | 'ob'; direction: +1 long / -1 short; k: displacement x ATR14.
    All decisions on CLOSED bars; a zone born on bar j is tradeable from bar j+1."""
    op = h["open"].values
    hi = h["high"].values
    lo = h["low"].values
    cl = h["close"].values
    atr = h["atr14"].values
    n = len(h)
    sig = np.zeros(n, bool)
    stopd = np.full(n, np.nan)
    zones = []  # dicts: top, bottom, born
    for j in range(2, n):
        a = atr[j - 1]
        # 1) act on existing zones (born strictly before j) — first touch wins
        alive = []
        for z in zones:
            if j - z["born"] > EXPIRY:
                continue
            if direction == 1:
                invalid = cl[j] < z["bottom"]
                touch = lo[j] <= z["top"] and cl[j] > z["bottom"]
            else:
                invalid = cl[j] > z["top"]
                touch = hi[j] >= z["bottom"] and cl[j] < z["top"]
            if invalid:
                continue
            if touch and not sig[j]:
                if direction == 1:
                    d = max(cl[j] - z["bottom"], atr[j])
                else:
                    d = max(z["top"] - cl[j], atr[j])
                if np.isfinite(d) and d > 0:
                    sig[j] = True
                    stopd[j] = d
                continue          # zone consumed on first touch
            alive.append(z)
        zones = alive
        # 2) new zones born on closed bar j
        if not np.isfinite(a) or a <= 0:
            continue
        if family == "fvg":
            body = cl[j - 1] - op[j - 1]
            if direction == 1 and body >= k * a and lo[j] > hi[j - 2]:
                zones.append({"top": lo[j], "bottom": hi[j - 2], "born": j})
            elif direction == -1 and -body >= k * a and hi[j] < lo[j - 2]:
                zones.append({"top": lo[j - 2], "bottom": hi[j], "born": j})
        else:  # order block: opposite candle at j-1, displacement candle at j breaks it
            body = cl[j] - op[j]
            if direction == 1 and cl[j - 1] < op[j - 1] and body >= k * a and cl[j] > hi[j - 1]:
                zones.append({"top": hi[j - 1], "bottom": lo[j - 1], "born": j})
            elif direction == -1 and cl[j - 1] > op[j - 1] and -body >= k * a and cl[j] < lo[j - 1]:
                zones.append({"top": hi[j - 1], "bottom": lo[j - 1], "born": j})
    return sig, stopd


def run_variant(h, sym, family, direction, k, rr):
    sig, stopd = build_zone_signal(h, family, direction, k)
    hh = h.copy()
    hh["zstop_"] = stopd
    s = pd.Series(sig, index=hh.index)

    def stop_fn(r):
        return float(r["zstop_"])

    name = f"{sym.split('.')[0]}_{family}_{'long' if direction == 1 else 'short'}_k{k}_rr{int(rr)}"
    t = pbf.apply_costs(pbf.sim(hh, s, direction, stop_fn, rr, 0, sym, name,
                                allow_overlap=False))
    d = pd.DataFrame(t)
    if not len(d):
        return d
    return d[pd.notna(d["r_net"])]


def stats(d, split):
    r = d["r_net"]
    wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
    pf = wins / losses if losses else float("inf")
    h1 = r[d.exit_dt < split].sum()
    h2 = r[d.exit_dt >= split].sum()
    dr = r[(d.exit_dt >= D0) & (d.exit_dt < D1)].sum()
    s2x = float((d["r_gross"] - 2.0 * d["cost_r"]).sum())
    return dict(N=len(d), win=float((r > 0).mean() * 100), pf=pf, sumR=float(r.sum()),
                h1=float(h1), h2=float(h2), drought=float(dr), sum2x=s2x)


def phase(tag, deep):
    print("=" * 118, flush=True)
    print(f"PHASE: {tag}", flush=True)
    passers = []
    for sym in SYMBOLS:
        try:
            h = pbf.prep_h1(sym).reset_index(drop=True)
        except FileNotFoundError:
            print(f"  {sym}: NO DATA — skipped", flush=True)
            continue
        for c in ("dt",):
            h[c] = pd.to_datetime(h[c])
        for family in ("fvg", "ob"):
            for direction in (1, -1):
                for k in DISPS:
                    # build zones once per (family, dir, k); reuse across RR
                    for rr in RRS:
                        d = run_variant(h, sym, family, direction, k, rr)
                        if not len(d):
                            continue
                        d["exit_dt"] = pd.to_datetime(d["exit_dt"])
                        if deep:
                            mid = d["exit_dt"].min() + (d["exit_dt"].max() - d["exit_dt"].min()) / 2
                            st = stats(d, mid)
                            ok = st["N"] >= 30 and st["pf"] > 1.05 and st["h1"] > 0 and st["h2"] > 0
                            flag = "DEEP-PASS" if ok else ""
                        else:
                            st = stats(d, SPLIT)
                            ok = st["N"] >= 30 and st["pf"] > 1.05 and st["h1"] > 0 and st["h2"] > 0
                            flag = "PASS" if ok else ""
                        nm = f"{sym.split('.')[0]:7s} {family:3s} {'L' if direction==1 else 'S'} k{k} rr{int(rr)}"
                        print(f"  {nm}: N={st['N']:5d} win={st['win']:4.1f}% PF={st['pf']:.2f} "
                              f"sumR={st['sumR']:+8.1f} h1={st['h1']:+7.1f} h2={st['h2']:+7.1f} "
                              f"drought={st['drought']:+7.1f} 2x={st['sum2x']:+8.1f} {flag}", flush=True)
                        if ok:
                            passers.append(nm.replace(" ", "_"))
    print(f"PASSERS ({tag}): {len(passers)}", flush=True)
    for p in passers:
        print(f"  {p}", flush=True)
    return passers


root_pass = phase("ROOT 2018-2026 (screen: halves +, PF>1.05, N>=30)", deep=False)
pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"
deep_pass = phase("DEEP Dukascopy 2000/11-2026 (gate: midpoint halves +, PF>1.05)", deep=True)
print("=" * 118, flush=True)
print("ROOT passers :", len(root_pass), flush=True)
print("DEEP passers :", len(deep_pass), flush=True)
print("INTERSECTION (root PASS + deep DEEP-PASS on same variant):", flush=True)
inter = sorted(set(root_pass) & set(deep_pass))
for v in inter:
    print(f"  {v}", flush=True)
if not inter:
    print("  (none)", flush=True)
