"""
edge-research test of the two NEW candidates from the GitHub hunt, in OUR engine:
  1) US-session Opening-Range Breakout (ORB) on indices+gold  (M15)
  2) London Breakout = break of the Asian range during London (FX+gold)  (H1)

Built on our data, our sim() (next-bar open, SL-wins), our apply_costs(), judged on the
3-block forward holdout (train<=2022 / test 23-24 / forward >=2025). No-lookahead: OR/Asian
range is computed from bars that fully PRECEDE the breakout window same day; signal on the
CLOSE of a bar, entry next bar open. Sessions anchored to the empirical server-time windows
(US open ~16:00-17:00, London ~09:00, Asian 02:00-09:00).
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import pandas as pd
import portfolio_backtest_full as pbf
from src.data.indicators import atr
from config import CANDLE_2018


def load(sym, tf):
    h = pbf._read_csv(CANDLE_2018 / f"{sym}_{tf}.csv")
    h["atr14"] = atr(h, 14)
    h["date_"] = h["dt"].dt.date
    h["tod"] = h["dt"].dt.hour * 60 + h["dt"].dt.minute   # minutes from midnight
    return h


def range_breakout_signals(h, or_lo, or_hi, bo_lo, bo_hi):
    """OR = [or_lo,or_hi) minutes; breakout window = [bo_lo,bo_hi). Returns (long_sig, short_sig)."""
    in_or = (h["tod"] >= or_lo) & (h["tod"] < or_hi)
    in_bo = (h["tod"] >= bo_lo) & (h["tod"] < bo_hi)
    orh = h[in_or].groupby("date_")["high"].max()
    orl = h[in_or].groupby("date_")["low"].min()
    h["_orh"] = h["date_"].map(orh); h["_orl"] = h["date_"].map(orl)
    long_sig = in_bo & h["_orh"].notna() & (h["close"] > h["_orh"])     # closed-bar break up
    short_sig = in_bo & h["_orl"].notna() & (h["close"] < h["_orl"])    # closed-bar break down
    return long_sig, short_sig


def judge(h, sig, side, rr, max_hold, sym, label):
    t = pbf.sim(h, sig, side, lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                rr, max_hold, sym, label, one_per_day=True, allow_overlap=False)
    if len(t) < 40:
        return dict(label=label, n=len(t), thin=True)
    df = pd.DataFrame(pbf.apply_costs([dict(x) for x in t]))
    df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["y"] = df["entry_dt"].dt.year
    r = df["r_net"]
    tr = df[df.y <= 2022]["r_net"]; te = df[(df.y >= 2023) & (df.y <= 2024)]["r_net"]; fw = df[df.y >= 2025]["r_net"]
    surv = (len(tr) >= 30 and len(te) >= 15 and len(fw) >= 8
            and tr.mean() > 0 and te.mean() > 0 and fw.mean() > 0)
    return dict(label=label, n=len(r), thin=False, wr=(r > 0).mean() * 100, avgR=r.mean(),
                tr=tr.mean(), te=te.mean(), fw=fw.mean(), ntr=len(tr), nte=len(te), nfw=len(fw), surv=surv)


def show(rows, title):
    print("\n" + "=" * 96)
    print(f"  {title}")
    print("=" * 96)
    print(f"  {'strategy':<34}{'N':>6}{'win%':>7}{'avgR':>8}{'train':>8}{'test':>8}{'fwd':>8}{'surv':>6}")
    print("  " + "-" * 92)
    for s in rows:
        if s.get("thin"):
            print(f"  {s['label']:<34}{s['n']:>6}   (too few trades)"); continue
        print(f"  {s['label']:<34}{s['n']:>6}{s['wr']:>6.1f}%{s['avgR']:>8.3f}"
              f"{s['tr']:>+8.2f}{s['te']:>+8.2f}{s['fw']:>+8.2f}{('Y' if s['surv'] else '.'):>6}")
    print("  " + "-" * 92)
    print("  surv = avgR>0 in train(<=22) AND test(23-24) AND forward(>=25). Read TRAIN as all-weather truth.")


# ── 1) US-session ORB (M15): OR 16:00-17:00, breakout 17:00-21:00, flat ~5h ──
H, B = 16 * 60, 21 * 60
orb_rows = []
for sym in ["USTEC.a", "US500.a", "XAUUSD.a"]:
    print(f"building ORB {sym} ...", flush=True)
    h = load(sym, "M15")
    lo, sh = range_breakout_signals(h, 16 * 60, 17 * 60, 17 * 60, 21 * 60)
    for rr in [3.0, 5.0]:
        orb_rows.append(judge(h, lo, +1, rr, 20, sym, f"{sym[:5]} ORB long RR{int(rr)}"))
        orb_rows.append(judge(h, sh, -1, rr, 20, sym, f"{sym[:5]} ORB short RR{int(rr)}"))
show(orb_rows, "US-SESSION OPENING-RANGE BREAKOUT (M15)  — new candidate #1")

# ── 2) London Breakout (H1): Asian range 02:00-09:00, break during London 09:00-14:00 ──
lon_rows = []
for sym in ["EURUSD.a", "USDJPY.a", "XAUUSD.a"]:
    print(f"building London {sym} ...", flush=True)
    h = load(sym, "H1")
    lo, sh = range_breakout_signals(h, 2 * 60, 9 * 60, 9 * 60, 14 * 60)
    for rr in [2.0, 3.0]:
        lon_rows.append(judge(h, lo, +1, rr, 10, sym, f"{sym[:6]} London long RR{int(rr)}"))
        lon_rows.append(judge(h, sh, -1, rr, 10, sym, f"{sym[:6]} London short RR{int(rr)}"))
show(lon_rows, "LONDON BREAKOUT = break of Asian range during London (H1)  — new candidate #2")
