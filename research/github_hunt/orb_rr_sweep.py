"""
RR robustness sweep for ORB-long indices (the keeper). I only tested RR 3 & 5 before and
carried RR5 — this confirms whether RR5 is on a smooth PLATEAU / where the real sweet spot is,
or whether RR5 was a lucky spike. Fixed: 16:00 OR window, 1.25xATR stop, one-per-day, costs in,
3-block holdout. A real edge = smooth avgR curve; suspect = jagged/boundary-pinned best.
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import pandas as pd
import portfolio_backtest_full as pbf
from src.data.indicators import atr
from config import CANDLE_2018

RRS = [2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0]


def load(sym):
    h = pbf._read_csv(CANDLE_2018 / f"{sym}_M15.csv")
    h["atr14"] = atr(h, 14); h["date_"] = h["dt"].dt.date
    h["tod"] = h["dt"].dt.hour * 60 + h["dt"].dt.minute
    in_or = (h["tod"] >= 16 * 60) & (h["tod"] < 17 * 60)
    in_bo = (h["tod"] >= 17 * 60) & (h["tod"] < 21 * 60)
    orh = h[in_or].groupby("date_")["high"].max(); h["_orh"] = h["date_"].map(orh)
    h["_sig"] = in_bo & h["_orh"].notna() & (h["close"] > h["_orh"])
    return h


def judge(h, rr, sym):
    t = pbf.sim(h, h["_sig"], +1, lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                rr, 20, sym, "ORB", one_per_day=True, allow_overlap=False)
    df = pd.DataFrame(pbf.apply_costs([dict(x) for x in t]))
    df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["y"] = df["entry_dt"].dt.year
    r = df["r_net"]
    tr = df[df.y <= 2022]["r_net"]; te = df[(df.y >= 2023) & (df.y <= 2024)]["r_net"]; fw = df[df.y >= 2025]["r_net"]
    surv = (len(tr) >= 30 and len(te) >= 15 and len(fw) >= 8 and tr.mean() > 0 and te.mean() > 0 and fw.mean() > 0)
    return dict(rr=rr, n=len(r), wr=(r > 0).mean() * 100, avgR=r.mean(), sumR=r.sum(),
                tr=tr.mean(), te=te.mean(), fw=fw.mean(), surv=surv)


for sym in ["USTEC.a", "US500.a"]:
    print(f"building {sym} ...", flush=True)
    h = load(sym)
    print("\n" + "=" * 84)
    print(f"  {sym}  ORB-long RR sweep  (16:00 window, 1.25xATR, costs in, 3-block holdout)")
    print("=" * 84)
    print(f"  {'RR':>4}{'N':>7}{'win%':>7}{'avgR':>8}{'sumR':>8}{'train':>8}{'test':>8}{'fwd':>8}{'surv':>6}")
    print("  " + "-" * 80)
    rows = [judge(h, rr, sym) for rr in RRS]
    peak = max(rows, key=lambda x: x["avgR"])
    for x in rows:
        star = "  <- peak avgR" if x is peak else ""
        print(f"  {x['rr']:>4.0f}{x['n']:>7}{x['wr']:>6.1f}%{x['avgR']:>8.3f}{x['sumR']:>8.0f}"
              f"{x['tr']:>+8.2f}{x['te']:>+8.2f}{x['fw']:>+8.2f}{('Y' if x['surv'] else '.'):>6}{star}", flush=True)
    print("  " + "-" * 80)
    print("  Smooth rise/plateau = real (pick a robust central RR). Jagged/edge-pinned peak = suspect.")
