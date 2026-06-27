"""
GOLD buy-the-dip EMA20-reclaim — full per-RR breakdown (RR 1.5 .. 10).
Standalone strategy stats so the RR10 decision can be made with full DD + WR info.

Signal (identical to the live module + the scan): D1 EMA200 bull + H1 dips to/through
EMA20 and closes back above it + bullish close. Stop = 1.25*ATR14. Cost = 0.09px/stop.

Reports per RR: N, win%, PF, SumR, AvgR, MaxDD(R, peak-to-trough on the R curve),
worst losing streak, plus IS/OOS (2018-22 / 2023-26) and the 3-block train/test/forward.
"""
import pandas as pd
import numpy as np
from pathlib import Path

CANDLES = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal"
               r"\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018")
SPREAD = 0.09
RRS = [1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 10.0]


def read_csv(p):
    df = pd.read_csv(p, sep=None, engine="python")
    df.columns = [c.strip("<>").lower().strip() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"]) if "time" in df.columns \
        else pd.to_datetime(df["date"])
    return df.set_index("dt").sort_index()


def ema(s, n): return s.ewm(span=n, adjust=False, min_periods=n).mean()


def atr(df, n=14):
    pc = df["close"].shift(1)
    tr = pd.concat([(df["high"]-df["low"]).abs(), (df["high"]-pc).abs(), (df["low"]-pc).abs()],
                   axis=1).max(axis=1)
    return tr.rolling(n, min_periods=n).mean()


h1 = read_csv(CANDLES / "XAUUSD.a_H1.csv")
d1 = read_csv(CANDLES / "XAUUSD.a_Daily.csv")
h1["atr"] = atr(h1)
h1["ema20"] = ema(h1["close"], 20)
h1["year"] = h1.index.year
h1["date_"] = h1.index.date
d1["ema200"] = ema(d1["close"], 200)
d1["date_"] = d1.index.date
lk = d1.set_index("date_")["ema200"].shift(1)
lk.index = pd.to_datetime(lk.index.astype(str))
lk = lk.reindex(pd.date_range(lk.index.min(), lk.index.max(), freq="D")).ffill()
lk.index = lk.index.date
h1["d1_ema200"] = h1["date_"].map(lk)

sig = (h1["close"] > h1["d1_ema200"]) & (h1["low"] <= h1["ema20"]) & \
      (h1["close"] > h1["ema20"]) & (h1["close"] > h1["open"])
idx = list(h1.index[sig.fillna(False)])
print(f"Gold EMA20-reclaim signals: {len(idx)}  ({h1.index[0].date()} -> {h1.index[-1].date()})")


def run(rr):
    rows = []
    for dt in idx:
        r = h1.loc[dt]
        sd = max(1.25 * float(r["atr"]), 1e-6)
        if not np.isfinite(sd) or sd <= 0:
            continue
        entry = float(r["close"]); sl = entry - sd; tp = entry + sd * rr
        res = None
        for _, fr in h1.loc[dt:].iloc[1:301].iterrows():
            if float(fr["low"]) <= sl: res = -1.0; break
            if float(fr["high"]) >= tp: res = rr; break
        if res is None:
            continue
        rows.append({"r": res - SPREAD / sd, "year": dt.year})
    return pd.DataFrame(rows)


def maxdd_r(r):
    cum = np.cumsum(r.values); peak = np.maximum.accumulate(np.concatenate([[0], cum]))
    return float((cum - peak[1:]).min())


def worst_streak(r):
    worst = cur = 0
    for v in r.values:
        cur = cur + 1 if v < 0 else 0
        worst = max(worst, cur)
    return worst


def pf(s):
    gp = float(s[s > 0].sum()); gl = float(abs(s[s < 0].sum())) or 1e-9
    return gp / gl


out = []
for rr in RRS:
    t = run(rr)
    r = t["r"]
    is_r = t[t.year <= 2022]["r"]; oos_r = t[t.year >= 2023]["r"]
    tr = t[t.year <= 2022]["r"]; te = t[(t.year >= 2023) & (t.year <= 2024)]["r"]; fw = t[t.year >= 2025]["r"]
    out.append({
        "RR": rr, "N": len(r), "Win%": round((r > 0).mean()*100, 1),
        "PF": round(pf(r), 2), "SumR": round(r.sum(), 0), "AvgR": round(r.mean(), 3),
        "MaxDD_R": round(maxdd_r(r), 0), "WorstStreak": worst_streak(r),
        "IS_PF": round(pf(is_r), 2), "OOS_PF": round(pf(oos_r), 2),
        "tr_avgR": round(tr.mean(), 3), "te_avgR": round(te.mean(), 3), "fw_avgR": round(fw.mean(), 3),
    })

df = pd.DataFrame(out)
print("\n" + "=" * 118)
print("  GOLD  buy-the-dip EMA20-reclaim  —  every RR  (stop 1.25xATR, cost 0.09px, 2018-2026)")
print("=" * 118)
print(f"{'RR':>4}{'N':>6}{'Win%':>6}{'PF':>6}{'SumR':>7}{'AvgR':>7}{'MaxDD_R':>9}{'WorstLossStreak':>17}"
      f"{'IS_PF':>7}{'OOS_PF':>8}   {'train':>7}{'test':>7}{'fwd':>7}")
print("-" * 118)
for _, x in df.iterrows():
    print(f"{x['RR']:>4.0f}{x['N']:>6}{x['Win%']:>6.1f}{x['PF']:>6.2f}{x['SumR']:>7.0f}{x['AvgR']:>7.3f}"
          f"{x['MaxDD_R']:>9.0f}{x['WorstStreak']:>17.0f}{x['IS_PF']:>7.2f}{x['OOS_PF']:>8.2f}   "
          f"{x['tr_avgR']:>+7.3f}{x['te_avgR']:>+7.3f}{x['fw_avgR']:>+7.3f}")
print("\nMaxDD_R = worst peak-to-trough on the cumulative-R curve (1 unit = 1R risked).")
print("WorstLossStreak = longest run of consecutive losers (drives the psychological pain).")
df.to_csv("gold_reclaim_rr_detail.csv", index=False)
print("Saved: gold_reclaim_rr_detail.csv")
