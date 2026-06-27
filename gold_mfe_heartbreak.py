"""
"Heartbreak" analysis for GOLD EMA20-reclaim at RR10 (and RR7 for contrast).

The fear: a trade climbs almost to the +10R target, then reverses all the way back
and stops out at -1R. How often does that actually happen?

For every trade we record its Maximum Favorable Excursion (MFE) = the highest R it
reached (by bar highs) before it closed. Then among the LOSERS (-1R), we see how far
up they got first. And we answer the flip side: once a trade reaches +9R, how often
does it finish the job vs reverse?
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
close_arr = h1["close"].values; atr_arr = h1["atr"].values
sig_idx = [i for i, b in enumerate(sig.fillna(False).values) if b]


def analyze(rr):
    recs = []  # (outcome, mfe_r)  outcome: 1 win, -1 loss, 0 timeout
    for i in sig_idx:
        sd = max(1.25 * float(atr_arr[i]), 1e-6)
        if not np.isfinite(sd) or sd <= 0:
            continue
        E = float(close_arr[i]); SL = E - sd; TP = E + sd * rr
        maxhi = -1e18; res = None
        end = min(i + 301, len(h1))
        for j in range(i + 1, end):
            hi = hi_arr[j]; lo = lo_arr[j]
            if hi > maxhi:
                maxhi = hi
            if lo <= SL:
                res = -1; break
            if hi >= TP:
                res = 1; break
        if res is None:
            res = 0
        mfe = (maxhi - E) / sd
        recs.append((res, mfe))
    return recs


for RR in [10.0, 7.0]:
    recs = analyze(RR)
    out = np.array([r[0] for r in recs]); mfe = np.array([r[1] for r in recs])
    n = len(out); wins = int((out == 1).sum()); losses = int((out == -1).sum()); tos = int((out == 0).sum())
    losemfe = mfe[out == -1]

    print("\n" + "=" * 92)
    print(f"  GOLD EMA20-reclaim @ RR{RR:.0f}  —  near-miss / give-it-all-back analysis")
    print("=" * 92)
    print(f"  Total trades: {n}   Wins(+{RR:.0f}R): {wins}   Losses(-1R): {losses}   Timeouts: {tos}")
    print(f"\n  Of the {losses} LOSERS, how high did they climb before reversing to -1R?")
    print(f"  {'reached >= ':>14}{'count':>8}{'% of losers':>13}{'% of ALL trades':>18}")
    for thr in [1, 2, 3, 5, 7, 8, 9, 9.5, 9.9]:
        if thr >= RR:
            continue
        c = int((losemfe >= thr).sum())
        print(f"  {('+'+str(thr)+'R'):>14}{c:>8}{c/max(losses,1)*100:>12.1f}%{c/n*100:>17.2f}%")

    # the specific fears
    miss1 = int((losemfe >= RR - 1).sum())      # missed target by <= 1R then full loss
    misspips = int((losemfe >= RR - 0.1).sum())  # missed by ~a few pips then full loss
    print(f"\n  >>> 'Missed by <=1R (reached +{RR-1:.0f}R) then stopped -1R': {miss1} trades "
          f"= {miss1/n*100:.2f}% of all trades ({miss1/max(losses,1)*100:.1f}% of losers)")
    print(f"  >>> 'Missed by only a few pips (reached +{RR-0.1:.1f}R) then -1R': {misspips} trades "
          f"= {misspips/n*100:.3f}% of all trades")

    # flip side: once a trade reaches +9R, how often does it finish?
    reach9 = mfe >= (RR - 1)
    if reach9.sum():
        finish = (out[reach9] == 1).mean() * 100
        print(f"\n  Flip side: of the {int(reach9.sum())} trades that EVER reached +{RR-1:.0f}R, "
              f"{finish:.1f}% went on to hit the full +{RR:.0f}R target "
              f"(only {100-finish:.1f}% reversed).")
