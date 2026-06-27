"""
DEEP DIVE — XAUUSD InsideBreakout on M15.

The shallow test said the D1-inside-day -> range-breakout edge travels down to M15
almost as well as H1 (PF 2.70 vs 2.80) when periods are scaled x4 to cover the same
REAL time. This script stress-tests whether that's trustworthy:

  1. RR robustness        : RR 4..10 — is RR7 a lucky peak or a plateau?
  2. Range-window robust  : breakout lookback 3..24h — sharp peak (overfit) or plateau?
  3. Per-year breakdown   : every year green, or 1-2 regimes carrying it?
  4. Cost stress          : 1x / 2x / 3x modeled gold spread — does the thin edge die?
  5. ADDITIVITY vs live H1 : are M15 trades NEW days, or the same days H1 already takes?
                            (redundant = no portfolio value; uncorrelated = real add)

NOT wired into the portfolio. Research only.
"""
import numpy as np
import pandas as pd
import portfolio_backtest_full as pbf
from src.data.indicators import ema, atr, hh, ll
from config import CANDLE_2018

SYM = "XAUUSD.a"
M15_BARS_PER_H1 = 4


def load_tf(suffix):
    return pbf._read_csv(CANDLE_2018 / f"{SYM}_{suffix}.csv")


def feats(h, atr_p, rng_p):
    h = h.copy()
    h["atr14"] = atr(h, atr_p)
    h["hh12"]  = hh(h, rng_p)
    h["ll12"]  = ll(h, rng_p)
    h["date_"] = h["dt"].dt.date
    return h


def build_ib(suffix, atr_p, rng_p, rr):
    """InsideBreakout only, given timeframe + indicator periods + RR."""
    h = feats(load_tf(suffix), atr_p, rng_p)
    d = pbf.prep_d1(SYM)
    h = pbf.merge_d1_to_h1(h, d)
    bull     = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    inside   = h["d1_is_inside"].fillna(False).astype(bool)
    breakout = (h["high"] > h["hh12"]) & (h["close"] > h["hh12"])
    def stop(r):
        return max(float(r["close"]) - float(r["ll12"]), float(r["atr14"]))
    return pbf.sim(h, bull & inside & breakout, +1, stop, rr, 0, SYM,
                   "XAUUSD_InsideBreakout", allow_overlap=True)


def frame(trades):
    df = pd.DataFrame(pbf.apply_costs([dict(x) for x in trades]))
    df["entry_dt"] = pd.to_datetime(df["entry_dt"])
    df["y"] = df["entry_dt"].dt.year
    df["day"] = df["entry_dt"].dt.date
    return df


def blocks(df):
    tr = df[df.y <= 2022]["r_net"]; te = df[(df.y >= 2023) & (df.y <= 2024)]["r_net"]; fw = df[df.y >= 2025]["r_net"]
    surv = (len(tr) > 5 and len(te) > 5 and len(fw) > 5
            and tr.mean() > 0 and te.mean() > 0 and fw.mean() > 0)
    return tr, te, fw, surv


def summ(df):
    r = df["r_net"]; w = r[r > 0]; l = r[r < 0]
    pf = (w.sum() / abs(l.sum())) if l.sum() != 0 else float("inf")
    tr, te, fw, surv = blocks(df)
    return dict(n=len(r), wr=(r > 0).mean() * 100, avgR=r.mean(), sumR=r.sum(), pf=pf,
                dd=pbf._max_dd_r(r.values), cost=df["cost_r"].mean(),
                tr=tr.mean(), te=te.mean(), fw=fw.mean(), surv=surv)


# ── BASE M15 config: x4-scaled (rng48 = 12h breakout window, atr56 = 14h ATR), RR7 ──
print("building H1 baseline + M15 base (this is the slow part)...", flush=True)
h1_tr   = build_ib("H1", 14, 12, 7.0)
m15_base = build_ib("M15", 56, 48, 7.0)
h1_df   = frame(h1_tr)
m15_df  = frame(m15_base)

print("\n" + "=" * 92)
print("  1) RR ROBUSTNESS  — M15 scaled (rng48/atr56), RR 4..10   [plateau = real edge]")
print("=" * 92)
print(f"  {'RR':>4}{'N':>7}{'win%':>7}{'avgR':>8}{'sumR':>8}{'PF':>7}{'maxDD_R':>9}"
      f"   {'train':>7}{'test':>7}{'fwd':>7}{'surv':>6}")
print("  " + "-" * 88)
for rr in [4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]:
    s = summ(frame(build_ib("M15", 56, 48, rr)))
    print(f"  {rr:>4.0f}{s['n']:>7}{s['wr']:>6.1f}%{s['avgR']:>8.3f}{s['sumR']:>8.0f}{s['pf']:>7.2f}"
          f"{s['dd']:>9.0f}   {s['tr']:>+7.2f}{s['te']:>+7.2f}{s['fw']:>+7.2f}{('Y' if s['surv'] else '.'):>6}", flush=True)

print("\n" + "=" * 92)
print("  2) RANGE-WINDOW ROBUSTNESS — M15, RR7, breakout lookback in HOURS  [plateau = real]")
print("=" * 92)
print(f"  {'hours':>6}{'rngbars':>8}{'N':>7}{'win%':>7}{'avgR':>8}{'sumR':>8}{'PF':>7}{'maxDD_R':>9}{'surv':>6}")
print("  " + "-" * 86)
for hrs in [3, 6, 9, 12, 15, 18, 24]:
    rb = hrs * M15_BARS_PER_H1
    s = summ(frame(build_ib("M15", 56, rb, 7.0)))
    print(f"  {hrs:>6}{rb:>8}{s['n']:>7}{s['wr']:>6.1f}%{s['avgR']:>8.3f}{s['sumR']:>8.0f}{s['pf']:>7.2f}"
          f"{s['dd']:>9.0f}{('Y' if s['surv'] else '.'):>6}", flush=True)

print("\n" + "=" * 92)
print("  3) PER-YEAR BREAKDOWN — H1 live  vs  M15 base (rng48/atr56/RR7)")
print("=" * 92)
print(f"  {'year':>6} | {'H1   n':>7}{'avgR':>8}{'sumR':>8}{'PF':>7}  | {'M15  n':>7}{'avgR':>8}{'sumR':>8}{'PF':>7}")
print("  " + "-" * 86)
def yr_pf(g):
    w = g[g > 0].sum(); l = abs(g[g < 0].sum())
    return (w / l) if l else float("inf")
for y in range(2018, 2027):
    a = h1_df[h1_df.y == y]["r_net"]; b = m15_df[m15_df.y == y]["r_net"]
    if len(a) == 0 and len(b) == 0:
        continue
    print(f"  {y:>6} | {len(a):>7}{(a.mean() if len(a) else 0):>8.2f}{a.sum():>8.0f}{yr_pf(a):>7.2f}  "
          f"| {len(b):>7}{(b.mean() if len(b) else 0):>8.2f}{b.sum():>8.0f}{yr_pf(b):>7.2f}")

print("\n" + "=" * 92)
print("  4) COST STRESS — M15 base, modeled gold spread x1 / x2 / x3   [edge should hold]")
print("=" * 92)
g = m15_df["r_gross"]; c = m15_df["cost_r"]
print(f"  {'spread':>8}{'avgR':>9}{'sumR':>9}{'PF':>8}")
for mult in [1, 2, 3]:
    rn = g - mult * c
    w = rn[rn > 0].sum(); l = abs(rn[rn < 0].sum())
    print(f"  {str(mult)+'x':>8}{rn.mean():>9.3f}{rn.sum():>9.0f}{(w/l if l else float('inf')):>8.2f}")

print("\n" + "=" * 92)
print("  5) ADDITIVITY vs LIVE H1 — is M15 finding NEW days or the SAME days?")
print("=" * 92)
h1_days  = set(h1_df["day"])
m15_df["shared"] = m15_df["day"].isin(h1_days)
shared = m15_df[m15_df["shared"]]; newd = m15_df[~m15_df["shared"]]
new_days  = set(newd["day"]) - h1_days
print(f"  H1 live trades : {len(h1_df):>5}   on {len(h1_days):>4} distinct days")
print(f"  M15 trades     : {len(m15_df):>5}   on {m15_df['day'].nunique():>4} distinct days")
print(f"    - on days H1 ALSO traded : {len(shared):>5} trades  avgR {shared['r_net'].mean():+.3f}  sumR {shared['r_net'].sum():>6.0f}")
print(f"    - on NEW days (H1 silent): {len(newd):>5} trades  avgR {newd['r_net'].mean():+.3f}  sumR {newd['r_net'].sum():>6.0f}   ({len(new_days)} new days)")

# monthly R correlation: ~1.0 = redundant, low = genuine diversification
h1_m  = h1_df.set_index("entry_dt")["r_net"].resample("ME").sum()
m15_m = m15_df.set_index("entry_dt")["r_net"].resample("ME").sum()
both  = pd.concat([h1_m, m15_m], axis=1, keys=["h1", "m15"]).fillna(0)
corr  = both["h1"].corr(both["m15"])
print(f"\n  Monthly-R correlation H1 vs M15 : {corr:+.2f}   "
      f"({'redundant' if corr > 0.7 else 'partly independent' if corr > 0.4 else 'largely independent'})")
print("  (high corr = M15 just re-samples the same edge; low corr = it adds something new)")
