"""
Two decision checks for the US-session ORB-long edge (USTEC + US500), the only genuine
survivor from the GitHub-hunt test:

  PART A — SESSION-WINDOW ROBUSTNESS: sweep the opening-range anchor hour. A real edge is a
           smooth PLATEAU across nearby windows; an overfit one is pinned to one window.
  PART B — REDUNDANCY: does ORB trade the SAME DAYS as our existing modules, and is its
           monthly R correlated with the book? (the M15-gold lesson: 98% same-day overlap = no
           new alpha). Low overlap + low corr = genuinely additive.

Built on our engine (sim/apply_costs), 3-block holdout. RR5, OR-width 60min, breakout to 21:00.
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import pandas as pd
import portfolio_backtest_full as pbf
from src.data.indicators import atr
from config import CANDLE_2018, PROJECT_ROOT


def load(sym, tf="M15"):
    h = pbf._read_csv(CANDLE_2018 / f"{sym}_{tf}.csv")
    h["atr14"] = atr(h, 14)
    h["date_"] = h["dt"].dt.date
    h["tod"] = h["dt"].dt.hour * 60 + h["dt"].dt.minute
    return h


def orb_long_trades(h, or_start_min, sym, or_width=60, bo_end_min=21 * 60):
    or_end = or_start_min + or_width
    in_or = (h["tod"] >= or_start_min) & (h["tod"] < or_end)
    in_bo = (h["tod"] >= or_end) & (h["tod"] < bo_end_min)
    orh = h[in_or].groupby("date_")["high"].max()
    h["_orh"] = h["date_"].map(orh)
    sig = in_bo & h["_orh"].notna() & (h["close"] > h["_orh"])
    t = pbf.sim(h, sig, +1, lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                5.0, 20, sym, "ORB_long", one_per_day=True, allow_overlap=False)
    df = pd.DataFrame(pbf.apply_costs([dict(x) for x in t]))
    if not df.empty:
        df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["y"] = df["entry_dt"].dt.year
        df["day"] = df["entry_dt"].dt.date
    return df


def blocks(df):
    tr = df[df.y <= 2022]["r_net"]; te = df[(df.y >= 2023) & (df.y <= 2024)]["r_net"]; fw = df[df.y >= 2025]["r_net"]
    surv = (len(tr) >= 30 and len(te) >= 15 and len(fw) >= 8 and tr.mean() > 0 and te.mean() > 0 and fw.mean() > 0)
    return tr.mean(), te.mean(), fw.mean(), surv


# ── PART A: session-window robustness ──
print("=" * 90)
print("  PART A — SESSION-WINDOW ROBUSTNESS (ORB long RR5; OR-anchor swept; plateau = real)")
print("=" * 90)
print(f"  {'asset':<8}{'OR window':<16}{'N':>6}{'avgR':>8}{'train':>8}{'test':>8}{'fwd':>8}{'surv':>6}")
print("  " + "-" * 86)
data = {}
for sym in ["USTEC.a", "US500.a"]:
    h = load(sym)
    data[sym] = h
    for start in [15 * 60, 15 * 60 + 30, 16 * 60, 16 * 60 + 30, 17 * 60]:
        df = orb_long_trades(h, start, sym)
        lbl = f"{start//60:02d}:{start % 60:02d}-{(start+60)//60:02d}:{(start+60)%60:02d}"
        if len(df) < 40:
            print(f"  {sym[:5]:<8}{lbl:<16}{len(df):>6}   (thin)"); continue
        tr, te, fw, surv = blocks(df)
        print(f"  {sym[:5]:<8}{lbl:<16}{len(df):>6}{df['r_net'].mean():>8.3f}"
              f"{tr:>+8.2f}{te:>+8.2f}{fw:>+8.2f}{('Y' if surv else '.'):>6}", flush=True)

# ── PART B: redundancy vs existing book ──
print("\n" + "=" * 90)
print("  PART B — REDUNDANCY vs EXISTING MODULES (low overlap + low corr = additive)")
print("=" * 90)
book = pd.read_csv(PROJECT_ROOT / "portfolio_trades.csv")
book["entry_dt"] = pd.to_datetime(book["entry_dt"]); book["day"] = book["entry_dt"].dt.date
book_days_all = set(book["day"])
book_monthly = book.set_index("entry_dt")["r_net"].resample("ME").sum()

for sym, mods in [("USTEC.a", ["USTEC_D1EMA50_Reclaim", "USTEC_NR7_Short"]),
                  ("US500.a", ["US500_NR7_Short", "US500_PDL_Sweep"])]:
    orb = orb_long_trades(data[sym], 16 * 60, sym)
    orb_days = set(orb["day"])
    same_all = len(orb_days & book_days_all) / len(orb_days) * 100
    print(f"\n  {sym} ORB-long: {len(orb)} trades on {len(orb_days)} days")
    print(f"    overlap with ANY existing module's trade-day: {same_all:.0f}%")
    for m in mods:
        md = set(book[book.module == m]["day"])
        ov = len(orb_days & md) / len(orb_days) * 100 if orb_days else 0
        mm = book[book.module == m].set_index("entry_dt")["r_net"].resample("ME").sum()
        orb_m = orb.set_index("entry_dt")["r_net"].resample("ME").sum()
        both = pd.concat([orb_m, mm], axis=1, keys=["orb", "m"]).fillna(0)
        corr = both["orb"].corr(both["m"])
        print(f"    vs {m:<26} day-overlap {ov:>4.0f}%   monthly-R corr {corr:+.2f}")
    orb_m = orb.set_index("entry_dt")["r_net"].resample("ME").sum()
    both = pd.concat([orb_m, book_monthly], axis=1, keys=["orb", "book"]).fillna(0)
    print(f"    vs WHOLE BOOK monthly-R corr: {both['orb'].corr(both['book']):+.2f}")
print("\n  Read: overlap <~40% AND |corr|<~0.3 => genuinely diversifying (a real ADD).")
print("        overlap >~70% OR corr >~0.7 => redundant (same edge, like gold-M15).")
