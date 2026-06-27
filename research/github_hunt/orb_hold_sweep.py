"""
TIME-STOP (max_hold) sweep for ORB-long indices. The 20-bar hold was inherited, never swept,
and it's what turns the RR5 TARGET into the ~2:1 REALIZED ratio. This sweeps max_hold (M15
bars) at fixed RR5 / 1.25xATR / 16:00 window, costs in, 3-block holdout. For each hold it shows
the REALIZED reward/risk (avg win / avg loss) and win% so we can see the true tradeoff:
longer hold = let winners run (fewer wins, bigger) vs shorter = tighter. 0 = NO time exit (pure
TP/SL -> a clean 1:5 realized, lowest win rate). Looking for the best avgR, not the prettiest ratio.
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import pandas as pd
import portfolio_backtest_full as pbf
from src.data.indicators import atr
from config import CANDLE_2018

HOLDS = [8, 12, 16, 20, 30, 48, 0]   # 0 = no time exit (pure TP/SL)


def load(sym):
    h = pbf._read_csv(CANDLE_2018 / f"{sym}_M15.csv")
    h["atr14"] = atr(h, 14); h["date_"] = h["dt"].dt.date
    h["tod"] = h["dt"].dt.hour * 60 + h["dt"].dt.minute
    in_or = (h["tod"] >= 16 * 60) & (h["tod"] < 17 * 60)
    in_bo = (h["tod"] >= 17 * 60) & (h["tod"] < 21 * 60)
    orh = h[in_or].groupby("date_")["high"].max(); h["_orh"] = h["date_"].map(orh)
    h["_sig"] = in_bo & h["_orh"].notna() & (h["close"] > h["_orh"])
    return h


def judge(h, hold, sym):
    t = pbf.sim(h, h["_sig"], +1, lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                5.0, hold, sym, "ORB", one_per_day=True, allow_overlap=False)
    df = pd.DataFrame(pbf.apply_costs([dict(x) for x in t]))
    df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["y"] = df["entry_dt"].dt.year
    r = df["r_net"]; w = r[r > 0]; l = r[r < 0]
    realized_rr = (w.mean() / abs(l.mean())) if len(l) and l.mean() != 0 else float("nan")
    tr = df[df.y <= 2022]["r_net"]; te = df[(df.y >= 2023) & (df.y <= 2024)]["r_net"]; fw = df[df.y >= 2025]["r_net"]
    surv = (len(tr) >= 30 and len(te) >= 15 and len(fw) >= 8 and tr.mean() > 0 and te.mean() > 0 and fw.mean() > 0)
    return dict(hold=hold, n=len(r), wr=(r > 0).mean() * 100, rr=realized_rr, avgR=r.mean(),
                tr=tr.mean(), te=te.mean(), fw=fw.mean(), surv=surv)


for sym in ["USTEC.a", "US500.a"]:
    print(f"building {sym} ...", flush=True)
    h = load(sym)
    print("\n" + "=" * 90)
    print(f"  {sym}  ORB-long TIME-STOP sweep  (RR5, 1.25xATR, 16:00 window, 3-block holdout)")
    print("=" * 90)
    print(f"  {'hold':>6}{'N':>7}{'win%':>7}{'realRR':>8}{'avgR':>8}{'train':>8}{'test':>8}{'fwd':>8}{'surv':>6}")
    print("  " + "-" * 86)
    rows = [judge(h, hd, sym) for hd in HOLDS]
    peak = max(rows, key=lambda x: x["avgR"])
    for x in rows:
        hd = "none" if x["hold"] == 0 else str(x["hold"])
        star = "  <- best avgR" if x is peak else ("   (current)" if x["hold"] == 20 else "")
        print(f"  {hd:>6}{x['n']:>7}{x['wr']:>6.1f}%{x['rr']:>8.2f}{x['avgR']:>8.3f}"
              f"{x['tr']:>+8.2f}{x['te']:>+8.2f}{x['fw']:>+8.2f}{('Y' if x['surv'] else '.'):>6}{star}", flush=True)
    print("  " + "-" * 86)
    print("  realRR = avg win / avg loss (the REALIZED reward:risk). 'none' = pure 1:5 TP/SL.")
    print("  Judge by avgR (the actual edge), not by the prettiest win%/RR.")
