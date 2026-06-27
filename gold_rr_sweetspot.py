"""
GOLD EMA20-reclaim — side-by-side RR 7 / 8 / 9 / 10 to find the sweet spot.
Reports profit, quality, drawdown, worst losing streak, all-weather 3-block check,
AND the near-miss heartbreak (reached RR-1 then lost / completion rate once near target).
"""
import pandas as pd
import numpy as np
from pathlib import Path

CANDLES = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal"
               r"\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018")
SPREAD = 0.09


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
h1["atr"] = atr(h1); h1["ema20"] = ema(h1["close"], 20)
h1["date_"] = h1.index.date
d1["ema200"] = ema(d1["close"], 200); d1["date_"] = d1.index.date
lk = d1.set_index("date_")["ema200"].shift(1)
lk.index = pd.to_datetime(lk.index.astype(str))
lk = lk.reindex(pd.date_range(lk.index.min(), lk.index.max(), freq="D")).ffill()
lk.index = lk.index.date
h1["d1_ema200"] = h1["date_"].map(lk)
sig = (h1["close"] > h1["d1_ema200"]) & (h1["low"] <= h1["ema20"]) & \
      (h1["close"] > h1["ema20"]) & (h1["close"] > h1["open"])
hi_arr = h1["high"].values; lo_arr = h1["low"].values
close_arr = h1["close"].values; atr_arr = h1["atr"].values; yr_arr = h1.index.year.values
sig_idx = [i for i, b in enumerate(sig.fillna(False).values) if b]


def run(rr):
    R = []; Y = []; MFE = []; OUT = []
    for i in sig_idx:
        sd = max(1.25 * float(atr_arr[i]), 1e-6)
        if not np.isfinite(sd) or sd <= 0:
            continue
        E = float(close_arr[i]); SL = E - sd; TP = E + sd * rr
        maxhi = -1e18; res = None
        end = min(i + 301, len(h1))
        for j in range(i + 1, end):
            if hi_arr[j] > maxhi:
                maxhi = hi_arr[j]
            if lo_arr[j] <= SL:
                res = -1.0; break
            if hi_arr[j] >= TP:
                res = rr; break
        mfe = (maxhi - E) / sd
        if res is None:        # timeout: excluded from R-stats (matches prior scans), but tracked
            OUT.append(0); MFE.append(mfe); continue
        R.append(res - SPREAD / sd); Y.append(yr_arr[i]); MFE.append(mfe)
        OUT.append(1 if res > 0 else -1)
    return np.array(R), np.array(Y), np.array(MFE), np.array(OUT)


def pf(r):
    gp = float(r[r > 0].sum()); gl = float(abs(r[r < 0].sum())) or 1e-9
    return gp / gl


def maxdd(r):
    cum = np.cumsum(r); peak = np.maximum.accumulate(np.concatenate([[0], cum]))
    return float((cum - peak[1:]).min())


def streak(r):
    w = c = 0
    for v in r:
        c = c + 1 if v < 0 else 0
        w = max(w, c)
    return w


print("=" * 122)
print("  GOLD EMA20-reclaim — RR sweet-spot comparison (2018-2026, stop 1.25xATR, cost 0.09px)")
print("=" * 122)
print(f"{'RR':>4}{'Win%':>6}{'PF':>6}{'SumR':>7}{'AvgR':>7}{'MaxDD_R':>9}{'WorstStreak':>13}"
      f"   {'train':>7}{'test':>7}{'fwd':>7}   {'+(RR-1)→loss':>13}{'  once near, finish%':>20}")
print("-" * 122)
for rr in [7.0, 8.0, 8.8, 9.0, 10.0]:
    R, Y, MFE, OUT = run(rr)
    tr = R[Y <= 2022]; te = R[(Y >= 2023) & (Y <= 2024)]; fw = R[Y >= 2025]
    losemfe = MFE[:len([o for o in OUT if o != 0])]  # align not needed; recompute below
    # recompute near-miss cleanly over resolved trades
    near = rr - 1
    reached = MFE >= near
    finished = (OUT[reached] == 1).mean() * 100 if reached.sum() else 0
    lose_near = int(((OUT == -1) & (MFE >= near)).sum())
    print(f"{rr:>4.0f}{(R>0).mean()*100:>6.1f}{pf(R):>6.2f}{R.sum():>7.0f}{R.mean():>7.3f}"
          f"{maxdd(R):>9.0f}{streak(R):>13.0f}   {tr.mean():>+7.3f}{te.mean():>+7.3f}{fw.mean():>+7.3f}"
          f"   {lose_near:>6} ({lose_near/len(R)*100:>4.2f}%){finished:>17.1f}%")
print("\n'+(RR-1)→loss' = trades that reached one R below target then reversed to a full -1R loss.")
print("'once near, finish%' = of all trades that reached RR-1, the share that went on to hit the target.")
