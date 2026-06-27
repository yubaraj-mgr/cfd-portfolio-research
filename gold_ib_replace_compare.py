"""
REPLACE? — H1 InsideBreakout (LIVE)  vs  M15-scaled InsideBreakout, bit by bit.

Same edge, same RR7, same structure stop. The question is NOT "add M15" (we proved
that's 98% redundant) but "SWAP the live H1 module for the M15 version."

The deciding factor for a swap isn't total R — M15 has more R only because it takes
~2x the trades on the SAME days. The deciding factor is RISK: more same-day trades =
more positions stacked at once = deeper DOLLAR drawdown when a breakout fails. So we
compare per-trade quality AND concurrency AND real-dollar equity at the live 0.52% risk.
"""
import numpy as np
import pandas as pd
import portfolio_backtest_full as pbf
from src.data.indicators import ema, atr, hh, ll
from config import CANDLE_2018

SYM = "XAUUSD.a"
RISK = 0.52          # live XAUUSD_InsideBreakout risk % per trade
CAP  = 3000.0        # BASE_CAP


def build_ib(suffix, atr_p, rng_p, rr=7.0):
    h = pbf._read_csv(CANDLE_2018 / f"{SYM}_{suffix}.csv")
    h["atr14"] = atr(h, atr_p); h["hh12"] = hh(h, rng_p); h["ll12"] = ll(h, rng_p)
    h["date_"] = h["dt"].dt.date
    d = pbf.prep_d1(SYM); h = pbf.merge_d1_to_h1(h, d)
    bull     = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    inside   = h["d1_is_inside"].fillna(False).astype(bool)
    breakout = (h["high"] > h["hh12"]) & (h["close"] > h["hh12"])
    stop = lambda r: max(float(r["close"]) - float(r["ll12"]), float(r["atr14"]))
    t = pbf.sim(h, bull & inside & breakout, +1, stop, rr, 0, SYM, "XAUUSD_InsideBreakout", allow_overlap=True)
    for x in t:
        x["risk_pct"] = RISK
    return t


def max_concurrent(df):
    ev = [(t, 1) for t in df["entry_dt"]] + [(t, -1) for t in df["exit_dt"]]
    ev.sort(key=lambda x: (x[0], x[1]))   # exits (-1) before entries (+1) at same tick
    cur = peak = 0; tot = 0; n = 0
    for _, dlt in ev:
        cur += dlt
        if cur > peak:
            peak = cur
        if dlt == 1:
            tot += cur; n += 1
    return peak, (tot / n if n else 0)


def longest_loss_streak(df):
    s = df.sort_values("entry_dt")["r_net"].values
    cur = best = 0
    for x in s:
        cur = cur + 1 if x < 0 else 0
        best = max(best, cur)
    return best


def dollar_curve(df):
    eq = pbf.portfolio_equity(df, CAP, RISK)
    e = eq["equity"].values
    peak = np.maximum.accumulate(e)
    dd = (e - peak) / peak
    return e[-1], (e[-1] / CAP - 1) * 100, dd.min() * 100


def analyze(trades, label):
    df = pd.DataFrame(pbf.apply_costs([dict(x) for x in trades]))
    df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["exit_dt"] = pd.to_datetime(df["exit_dt"])
    df["y"] = df["entry_dt"].dt.year
    r = df["r_net"]; w = r[r > 0]; l = r[r < 0]
    peak_c, avg_c = max_concurrent(df)
    final, ret, dd_usd = dollar_curve(df)
    tr = df[df.y <= 2022]["r_net"]; te = df[(df.y >= 2023) & (df.y <= 2024)]["r_net"]; fw = df[df.y >= 2025]["r_net"]
    return dict(label=label, n=len(r), wr=(r > 0).mean() * 100, avgR=r.mean(), sumR=r.sum(),
                pf=w.sum() / abs(l.sum()), ddR=pbf._max_dd_r(r.values), cost=df["cost_r"].mean(),
                peak_c=peak_c, avg_c=avg_c, streak=longest_loss_streak(df),
                final=final, ret=ret, dd_usd=dd_usd,
                tr=tr.mean(), te=te.mean(), fw=fw.mean())


print("building H1 (live) + M15 (scaled)...", flush=True)
H = analyze(build_ib("H1", 14, 12), "H1 LIVE  (rng12/atr14)")
M = analyze(build_ib("M15", 56, 48), "M15      (rng48/atr56)")

rows = [
    ("Trades taken",              f"{H['n']}",              f"{M['n']}",              "M15 takes ~2x — but SAME days (98% overlap, proven)"),
    ("Win rate",                  f"{H['wr']:.1f}%",        f"{M['wr']:.1f}%",        "tie"),
    ("Avg R / trade",             f"{H['avgR']:.3f}",       f"{M['avgR']:.3f}",       "H1 better per trade"),
    ("Profit factor",             f"{H['pf']:.2f}",         f"{M['pf']:.2f}",         "H1 better"),
    ("Total R (8yr)",             f"{H['sumR']:.0f}",       f"{M['sumR']:.0f}",       "M15 'wins' — but only via 2x trades on same days"),
    ("Max drawdown (in R)",       f"{H['ddR']:.0f}",        f"{M['ddR']:.0f}",        "H1 shallower"),
    ("Cost per trade (R)",        f"{H['cost']:.3f}",       f"{M['cost']:.3f}",       "both tiny"),
    ("PEAK positions at once",    f"{H['peak_c']}",         f"{M['peak_c']}",         "<-- the stacking risk"),
    ("Avg positions when in mkt", f"{H['avg_c']:.1f}",      f"{M['avg_c']:.1f}",      "M15 piles more on same move"),
    ("Longest losing streak",     f"{H['streak']}",         f"{M['streak']}",         "consecutive losers"),
    ("--- DOLLARS @0.52%/trade, $3k start ---", "", "", ""),
    ("Final equity",              f"${H['final']:,.0f}",    f"${M['final']:,.0f}",    ""),
    ("Total return",              f"{H['ret']:,.0f}%",      f"{M['ret']:,.0f}%",      "M15 higher $ — from leverage-on-same-days"),
    ("Max $ drawdown",            f"{H['dd_usd']:.1f}%",    f"{M['dd_usd']:.1f}%",    "<-- does the stacking actually hurt $?"),
    ("--- holdout avg R ---",     "", "", ""),
    ("Train (<=2022)",            f"{H['tr']:+.2f}",        f"{M['tr']:+.2f}",        ""),
    ("Test (23-24)",              f"{H['te']:+.2f}",        f"{M['te']:+.2f}",        ""),
    ("Forward (>=2025)",          f"{H['fw']:+.2f}",        f"{M['fw']:+.2f}",        ""),
]

print("\n" + "=" * 104)
print("  REPLACE H1 -> M15 ?   InsideBreakout head-to-head (same edge, RR7, 0.52% risk)")
print("=" * 104)
print(f"  {'metric':<30}{'H1 (LIVE)':>16}{'M15 (scaled)':>16}   {'read':<40}")
print("  " + "-" * 100)
for name, h, m, note in rows:
    if name.startswith("---"):
        print(f"  {name}")
        continue
    print(f"  {name:<30}{h:>16}{m:>16}   {note:<40}")
print("  " + "-" * 100)
print("  NOTE: $ drawdown is marked at trade CLOSES only (understates intrabar), but identically")
print("  for both, so the H1-vs-M15 comparison is fair.")
