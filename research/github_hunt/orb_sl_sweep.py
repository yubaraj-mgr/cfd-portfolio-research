"""
STOP-LOSS robustness sweep for ORB-long indices. 1.25xATR was inherited as the book default,
never tested for ORB. This sweeps stop = mult*ATR14 at fixed RR5, 16:00 window, costs in,
3-block holdout. Per the gold stop-sweep lesson: trust a SMOOTH interior plateau; distrust a
boundary-pinned best (0.75x/3.0x) or a jagged peak (changing the stop at fixed RR also changes
the absolute target, so wide stops = different geometry, not necessarily a 'better stop').
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import pandas as pd
import portfolio_backtest_full as pbf
from src.data.indicators import atr
from config import CANDLE_2018

MULTS = [0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0]


def load(sym):
    h = pbf._read_csv(CANDLE_2018 / f"{sym}_M15.csv")
    h["atr14"] = atr(h, 14); h["date_"] = h["dt"].dt.date
    h["tod"] = h["dt"].dt.hour * 60 + h["dt"].dt.minute
    in_or = (h["tod"] >= 16 * 60) & (h["tod"] < 17 * 60)
    in_bo = (h["tod"] >= 17 * 60) & (h["tod"] < 21 * 60)
    orh = h[in_or].groupby("date_")["high"].max(); h["_orh"] = h["date_"].map(orh)
    h["_sig"] = in_bo & h["_orh"].notna() & (h["close"] > h["_orh"])
    return h


def judge(h, mult, sym):
    t = pbf.sim(h, h["_sig"], +1, (lambda r, m=mult: max(m * float(r["atr14"]), 1e-6)),
                5.0, 20, sym, "ORB", one_per_day=True, allow_overlap=False)
    df = pd.DataFrame(pbf.apply_costs([dict(x) for x in t]))
    df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["y"] = df["entry_dt"].dt.year
    r = df["r_net"]
    tr = df[df.y <= 2022]["r_net"]; te = df[(df.y >= 2023) & (df.y <= 2024)]["r_net"]; fw = df[df.y >= 2025]["r_net"]
    surv = (len(tr) >= 30 and len(te) >= 15 and len(fw) >= 8 and tr.mean() > 0 and te.mean() > 0 and fw.mean() > 0)
    return dict(m=mult, n=len(r), wr=(r > 0).mean() * 100, avgR=r.mean(), cost=df["cost_r"].mean(),
                tr=tr.mean(), te=te.mean(), fw=fw.mean(), surv=surv)


for sym in ["USTEC.a", "US500.a"]:
    print(f"building {sym} ...", flush=True)
    h = load(sym)
    print("\n" + "=" * 86)
    print(f"  {sym}  ORB-long STOP sweep  (RR5, 16:00 window, costs in, 3-block holdout)")
    print("=" * 86)
    print(f"  {'stop':>6}{'N':>7}{'win%':>7}{'avgR':>8}{'cost/R':>8}{'train':>8}{'test':>8}{'fwd':>8}{'surv':>6}")
    print("  " + "-" * 82)
    rows = [judge(h, m, sym) for m in MULTS]
    peak = max(rows, key=lambda x: x["avgR"])
    for x in rows:
        star = "  <- peak" if x is peak else ("   (current)" if x["m"] == 1.25 else "")
        print(f"  {x['m']:>5.2f}x{x['n']:>7}{x['wr']:>6.1f}%{x['avgR']:>8.3f}{x['cost']:>8.3f}"
              f"{x['tr']:>+8.2f}{x['te']:>+8.2f}{x['fw']:>+8.2f}{('Y' if x['surv'] else '.'):>6}{star}", flush=True)
    print("  " + "-" * 82)
    print("  Smooth interior plateau around current 1.25x = robust. Boundary-pinned (0.75x/3.0x) = suspect.")
