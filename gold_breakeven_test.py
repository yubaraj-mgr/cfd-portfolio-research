"""
Break-even stop test on GOLD buy-the-dip EMA20-reclaim.
Question: after the trade reaches +X R, move the stop to entry (break-even).
Does it improve the strategy, swept across ALL trigger levels?

Outcomes become: WIN (+RR, hit TP) / SCRATCH (0R, pulled back to break-even) / LOSS (-1R).
Convention (no lookahead): a bar that reaches the BE trigger ARMS break-even; the BE stop
applies from the NEXT bar onward. Same-bar SL is checked before TP (conservative).

Tested at RR7 (current live) and RR10 (the candidate). Baseline = no break-even.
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

# pre-extract numpy arrays of the future window for speed
hi_arr = h1["high"].values; lo_arr = h1["low"].values
pos = {dt: i for i, dt in enumerate(h1.index)}
sig_idx = [pos[dt] for dt in h1.index[sig.fillna(False)]]
close_arr = h1["close"].values; atr_arr = h1["atr"].values


def run(rr, be_r):
    """be_r = None -> baseline (no break-even)."""
    rows = []
    for i in sig_idx:
        sd = max(1.25 * float(atr_arr[i]), 1e-6)
        if not np.isfinite(sd) or sd <= 0:
            continue
        E = float(close_arr[i]); SL = E - sd; TP = E + sd * rr
        BE = (E + sd * be_r) if be_r is not None else None
        armed = False; res = None
        end = min(i + 301, len(h1))
        for j in range(i + 1, end):
            hi = hi_arr[j]; lo = lo_arr[j]
            if armed:
                if lo <= E:   res = 0.0; break       # scratched at break-even
                if hi >= TP:  res = rr;  break
            else:
                if lo <= SL:  res = -1.0; break
                if hi >= TP:  res = rr;  break
                if BE is not None and hi >= BE:
                    armed = True                      # BE applies from next bar
        if res is None:
            continue
        rows.append(res - SPREAD / sd)
    return np.array(rows)


def maxdd(r):
    cum = np.cumsum(r); peak = np.maximum.accumulate(np.concatenate([[0], cum]))
    return float((cum - peak[1:]).min())


def pf(r):
    gp = float(r[r > 0].sum()); gl = float(abs(r[r < 0].sum())) or 1e-9
    return gp / gl


def stats(r):
    return dict(N=len(r), win=round((r > rr_eps).mean()*100, 1),
                scratch=round((np.abs(r) < 0.05).mean()*100, 1),
                loss=round((r < -0.5).mean()*100, 1),
                PF=round(pf(r), 2), SumR=round(r.sum(), 0),
                AvgR=round(r.mean(), 3), MaxDD_R=round(maxdd(r), 0))


for RR in [7.0, 10.0]:
    rr_eps = 0.5  # "win" = clearly positive (hit TP)
    print("\n" + "=" * 100)
    print(f"  GOLD EMA20-reclaim  @ RR{RR:.0f}  —  break-even stop swept across all triggers")
    print("=" * 100)
    print(f"{'BE trigger':>12}{'N':>6}{'Win%':>7}{'Scr%':>7}{'Loss%':>7}{'PF':>6}"
          f"{'SumR':>8}{'AvgR':>8}{'MaxDD_R':>9}")
    print("-" * 100)
    base = run(RR, None); bs = stats(base)
    print(f"{'NONE (base)':>12}{bs['N']:>6}{bs['win']:>7}{bs['scratch']:>7}{bs['loss']:>7}"
          f"{bs['PF']:>6.2f}{bs['SumR']:>8.0f}{bs['AvgR']:>8.3f}{bs['MaxDD_R']:>9.0f}")
    for be in [1, 2, 3, 4, 5, 6, 8]:
        if be >= RR:
            continue
        s = stats(run(RR, float(be)))
        dsr = s['SumR'] - bs['SumR']
        print(f"{'BE@+'+str(be)+'R':>12}{s['N']:>6}{s['win']:>7}{s['scratch']:>7}{s['loss']:>7}"
              f"{s['PF']:>6.2f}{s['SumR']:>8.0f}{s['AvgR']:>8.3f}{s['MaxDD_R']:>9.0f}"
              f"   ({dsr:+.0f}R vs base)")
print("\nWin% = hit full target (+RR).  Scr% = scratched at break-even (~0R).  Loss% = stopped -1R.")
