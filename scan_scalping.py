"""
EURUSD Day Trading / Scalping Scan — M15 + H1 timeframes
Tests intraday mean-reversion and momentum strategies.
Lower RR (0.5 to 2.0), shorter holds (max 20 bars = 5 hours on M15).

Strategies:
1. London open momentum (8:00-9:00 GMT breakout)
2. US open fade (14:30-15:30 GMT reversal)
3. Asian range breakout (London open breaks Asia range)
4. RSI oversold/overbought M15 scalp
5. Failed M15 breakout (fake break of round number / prior session high-low)
6. Session high-low retest
7. BB mean reversion on M15

IS: 2018-2022  |  OOS: 2023-2026
"""
import pandas as pd
import numpy as np
from pathlib import Path

CANDLES = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal"
               r"\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018")

RR_VALUES  = [0.5, 1.0, 1.5, 2.0, 3.0]
ATR_PERIOD = 14
SPLIT_YEAR = 2023
SPREAD_PTS = 0.00003   # 0.3 pip in price units
COMM       = 7.0       # $7/lot round trip
TICK_SIZE  = 0.00001
TICK_VALUE = 1.0
MAX_BARS   = 20        # max hold = 20 x M15 = 5 hours


def read_csv(path):
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [c.strip("<>").lower().strip() for c in df.columns]
    if "time" in df.columns:
        df["dt"] = pd.to_datetime(df["date"] + " " + df["time"])
    else:
        df["dt"] = pd.to_datetime(df["date"])
    return df.set_index("dt").sort_index()


def rsi_series(close, period=14):
    delta = close.diff()
    gain  = delta.clip(lower=0).ewm(span=period, adjust=False).mean()
    loss  = (-delta.clip(upper=0)).ewm(span=period, adjust=False).mean()
    return 100 - 100 / (1 + gain / loss.replace(0, np.nan))


def build_m15(m15_raw, h1_raw):
    m = m15_raw.copy()

    # ATR
    pc = m["close"].shift(1)
    tr = pd.concat([(m["high"]-m["low"]).abs(),
                    (m["high"]-pc).abs(),
                    (m["low"]-pc).abs()], axis=1).max(axis=1)
    m["atr"] = tr.ewm(span=ATR_PERIOD, adjust=False).mean()

    # EMAs
    for p in [8, 20, 50]:
        m[f"ema{p}"] = m["close"].ewm(span=p, adjust=False).mean()

    # RSI
    m["rsi"] = rsi_series(m["close"], 14)

    # Bollinger Bands
    m["bb_mid"]   = m["close"].rolling(20).mean()
    m["bb_std"]   = m["close"].rolling(20).std()
    m["bb_upper"] = m["bb_mid"] + 2 * m["bb_std"]
    m["bb_lower"] = m["bb_mid"] - 2 * m["bb_std"]

    # Time features
    m["hour"]    = m.index.hour
    m["minute"]  = m.index.minute
    m["dow"]     = m.index.dayofweek  # 0=Mon, 4=Fri
    m["date_"]   = m.index.date

    # Session labels (GMT times)
    m["is_asia"]   = m["hour"].between(0, 7)
    m["is_london"] = m["hour"].between(7, 12)
    m["is_us"]     = m["hour"].between(13, 20)
    m["is_london_open"] = (m["hour"] == 7) | (m["hour"] == 8)
    m["is_us_open"]     = (m["hour"] == 13) | (m["hour"] == 14)

    # Prior session range (Asia range = 0:00-7:00)
    def session_range(df, start_h, end_h):
        mask = df["hour"].between(start_h, end_h - 1)
        grp  = df.groupby("date_")
        highs = grp.apply(lambda x: x.loc[x["hour"].between(start_h, end_h-1), "high"].max() if mask.loc[x.index].any() else np.nan)
        lows  = grp.apply(lambda x: x.loc[x["hour"].between(start_h, end_h-1), "low"].min()  if mask.loc[x.index].any() else np.nan)
        return highs, lows

    # Asia session high/low (0-7 GMT) — available during London session
    asia_h = m.groupby("date_").apply(lambda x: x.loc[x["hour"].between(0, 6), "high"].max())
    asia_l = m.groupby("date_").apply(lambda x: x.loc[x["hour"].between(0, 6), "low"].min())
    asia_h.index = pd.to_datetime(asia_h.index.astype(str))
    asia_l.index = pd.to_datetime(asia_l.index.astype(str))

    m["date_ts"]   = pd.to_datetime(m["date_"].astype(str))
    m["asia_high"] = m["date_ts"].map(asia_h)
    m["asia_low"]  = m["date_ts"].map(asia_l)

    # Prior day high/low (from H1 daily data)
    h1 = h1_raw.copy()
    d_high = h1.groupby(h1.index.date)["high"].max()
    d_low  = h1.groupby(h1.index.date)["low"].min()
    d_high.index = pd.to_datetime(d_high.index.astype(str)) + pd.Timedelta(days=1)
    d_low.index  = pd.to_datetime(d_low.index.astype(str))  + pd.Timedelta(days=1)
    m["prev_day_high"] = m["date_ts"].map(d_high)
    m["prev_day_low"]  = m["date_ts"].map(d_low)

    return m


def sim_m15(m, signals, direction, stop_fn, rr, label):
    trades = []
    for dt in m.index[signals]:
        row = m.loc[dt]
        sd  = stop_fn(row)
        if sd <= 0 or np.isnan(sd) or np.isinf(sd):
            continue
        entry = row["close"]
        sl = entry - sd if direction == 1 else entry + sd
        tp = entry + sd * rr if direction == 1 else entry - sd * rr

        future  = m.loc[dt:].iloc[1:MAX_BARS+1]
        r_gross = None; reason = "timeout"
        for fdt, fr in future.iterrows():
            if direction == 1:
                if fr["low"]  <= sl: r_gross=-1.0; reason="SL"; break
                if fr["high"] >= tp: r_gross=rr;   reason="TP"; break
            else:
                if fr["high"] >= sl: r_gross=-1.0; reason="SL"; break
                if fr["low"]  <= tp: r_gross=rr;   reason="TP"; break
        if r_gross is None:
            continue
        cost_r = (SPREAD_PTS / sd) + (COMM * TICK_SIZE / TICK_VALUE / sd)
        trades.append({
            "strategy": label, "rr": rr,
            "entry_dt": dt, "r_gross": r_gross,
            "cost_r": cost_r, "r_net": r_gross - cost_r,
            "reason": reason, "year": dt.year,
        })
    return trades


def stats(trades, label, rr):
    if len(trades) < 20:
        return None
    df = pd.DataFrame(trades)
    r  = df["r_net"]
    wins = r[r>0]; loss = r[r<0]
    gp = float(wins.sum()) if len(wins) else 0
    gl = float(abs(loss.sum())) if len(loss) else 0.001
    cum = r.cumsum(); dd = float((cum - cum.cummax()).min())
    is_r  = r[df["year"] <  SPLIT_YEAR]
    oos_r = r[df["year"] >= SPLIT_YEAR]
    is_gp  = float(is_r[is_r>0].sum())      if len(is_r)  else 0
    is_gl  = float(abs(is_r[is_r<0].sum())) if len(is_r)  else 0.001
    oos_gp = float(oos_r[oos_r>0].sum())    if len(oos_r) else 0
    oos_gl = float(abs(oos_r[oos_r<0].sum())) if len(oos_r) else 0.001
    return {
        "strategy": label, "rr": rr,
        "n": len(r), "wr": round((r>0).mean()*100,1),
        "avg_r": round(r.mean(),3), "sum_r": round(r.sum(),1),
        "pf": round(gp/gl,2), "max_dd_r": round(dd,1),
        "is_n": len(is_r), "is_sumr": round(is_r.sum(),1), "is_pf": round(is_gp/is_gl,2),
        "oos_n": len(oos_r), "oos_sumr": round(oos_r.sum(),1), "oos_pf": round(oos_gp/oos_gl,2),
    }


# ── load data ─────────────────────────────────────────────────────────────────
print("Loading EURUSD M15 + H1...")
m15_raw = read_csv(CANDLES / "EURUSD.a_M15.csv")
h1_raw  = read_csv(CANDLES / "EURUSD.a_H1.csv")
m = build_m15(m15_raw, h1_raw)
print(f"M15 bars: {len(m)}  ({m.index[0].date()} → {m.index[-1].date()})")

all_results = []

for RR in RR_VALUES:
    print(f"\n  RR={RR} ...", end=" ", flush=True)

    def atr_stop(row):  return max(1.0 * row["atr"], 1e-9)
    def half_atr(row):  return max(0.5 * row["atr"], 1e-9)

    strategies = []

    # ── 1. LONDON OPEN MOMENTUM ────────────────────────────────────────────
    # First 2 hours of London (7-9 GMT): price breaks above Asian high → long
    sig = m["is_london_open"] & \
          (m["high"] > m["asia_high"]) & \
          (m["close"] > m["asia_high"]) & \
          (m["close"] > m["open"]) & \
          m["asia_high"].notna()
    strategies.append((sig, +1, atr_stop, "London_Open_Breakout_Long"))

    # London open breaks below Asia low → short
    sig = m["is_london_open"] & \
          (m["low"]  < m["asia_low"]) & \
          (m["close"] < m["asia_low"]) & \
          (m["close"] < m["open"]) & \
          m["asia_low"].notna()
    strategies.append((sig, -1, atr_stop, "London_Open_Breakout_Short"))

    # ── 2. FAILED LONDON OPEN BREAKOUT (fade) ─────────────────────────────
    # London breaks Asia high but closes back below = trap → short
    sig = m["is_london_open"] & \
          (m["high"]  > m["asia_high"]) & \
          (m["close"] < m["asia_high"]) & \
          (m["close"] < m["open"]) & \
          m["asia_high"].notna()
    strategies.append((sig, -1, atr_stop, "Failed_London_Breakout_Short"))

    # London breaks Asia low but closes back above = trap → long
    sig = m["is_london_open"] & \
          (m["low"]  < m["asia_low"]) & \
          (m["close"] > m["asia_low"]) & \
          (m["close"] > m["open"]) & \
          m["asia_low"].notna()
    strategies.append((sig, +1, atr_stop, "Failed_London_Breakdown_Long"))

    # ── 3. US OPEN FADE (mean reversion after initial US spike) ───────────
    # US open 13:00-15:00 GMT: price spikes up but closes bearish → short
    sig = m["is_us_open"] & \
          (m["rsi"] > 65) & \
          (m["close"] < m["open"]) & \
          (m["close"] < m["ema20"])
    strategies.append((sig, -1, atr_stop, "US_Open_Fade_Short"))

    # US open price dumps but closes bullish → long
    sig = m["is_us_open"] & \
          (m["rsi"] < 35) & \
          (m["close"] > m["open"]) & \
          (m["close"] > m["ema20"])
    strategies.append((sig, +1, atr_stop, "US_Open_Fade_Long"))

    # ── 4. BB MEAN REVERSION ──────────────────────────────────────────────
    # Price touches lower BB → long (any session)
    sig = (m["close"] < m["bb_lower"]) & \
          (m["close"] > m["open"]) & \
          ~m["is_asia"]   # avoid thin Asian session
    strategies.append((sig, +1, half_atr, "BB_Lower_Bounce"))

    # Price touches upper BB → short
    sig = (m["close"] > m["bb_upper"]) & \
          (m["close"] < m["open"]) & \
          ~m["is_asia"]
    strategies.append((sig, -1, half_atr, "BB_Upper_Fade"))

    # ── 5. RSI SCALP (M15) ────────────────────────────────────────────────
    sig = (m["rsi"] < 25) & (m["close"] > m["open"]) & m["is_london"]
    strategies.append((sig, +1, atr_stop, "RSI_Oversold_London"))

    sig = (m["rsi"] > 75) & (m["close"] < m["open"]) & m["is_london"]
    strategies.append((sig, -1, atr_stop, "RSI_Overbought_London"))

    sig = (m["rsi"] < 25) & (m["close"] > m["open"]) & m["is_us"]
    strategies.append((sig, +1, atr_stop, "RSI_Oversold_US"))

    sig = (m["rsi"] > 75) & (m["close"] < m["open"]) & m["is_us"]
    strategies.append((sig, -1, atr_stop, "RSI_Overbought_US"))

    # ── 6. EMA8 RECLAIM (fast scalp EMA) ─────────────────────────────────
    # Price dips below EMA8 and reclaims during active session
    sig = (m["low"]  <= m["ema8"]) & \
          (m["close"] > m["ema8"]) & \
          (m["close"] > m["open"]) & \
          (m["close"] > m["ema20"]) & \
          m["is_london"]
    strategies.append((sig, +1, half_atr, "EMA8_Reclaim_London"))

    sig = (m["high"] >= m["ema8"]) & \
          (m["close"] < m["ema8"]) & \
          (m["close"] < m["open"]) & \
          (m["close"] < m["ema20"]) & \
          m["is_london"]
    strategies.append((sig, -1, half_atr, "EMA8_Reject_London"))

    # ── 7. PREV DAY HIGH/LOW FALSE BREAK ─────────────────────────────────
    # Classic day trading: breaks prev day high but closes back inside → short
    sig = (m["high"]  > m["prev_day_high"]) & \
          (m["close"] < m["prev_day_high"]) & \
          (m["close"] < m["open"]) & \
          m["is_london"] & \
          m["prev_day_high"].notna()
    strategies.append((sig, -1, atr_stop, "PDH_False_Break_Short"))

    sig = (m["low"]   < m["prev_day_low"]) & \
          (m["close"] > m["prev_day_low"]) & \
          (m["close"] > m["open"]) & \
          m["is_london"] & \
          m["prev_day_low"].notna()
    strategies.append((sig, +1, atr_stop, "PDL_False_Break_Long"))

    count = 0
    for sig_s, direction, stop_fn, label in strategies:
        t = sim_m15(m, sig_s, direction, stop_fn, RR, label)
        s = stats(t, label, RR)
        if s:
            all_results.append(s)
            count += 1
    print(f"{count} tested")


# ── print results ─────────────────────────────────────────────────────────────
df = pd.DataFrame(all_results).sort_values("oos_sumr", ascending=False)

print("\n\n" + "="*120)
print("  EURUSD SCALPING / DAY TRADING — M15 — ALL RR — ranked by OOS SumR")
print("="*120)
print(f"\n{'Strategy':<33} {'RR':>5} {'N':>6} {'WR%':>6} {'SumR':>8} {'PF':>5} "
      f"{'IS_R':>8} {'IS_PF':>6} {'OOS_N':>6} {'OOS_R':>8} {'OOS_PF':>7}  OK")
print("-"*120)
for _, row in df.head(30).iterrows():
    ok = "✓✓" if row["oos_sumr"]>0 and row["oos_pf"]>=1.20 and row["is_pf"]>=1.10 and row["oos_n"]>=30 else \
         "✓"  if row["oos_sumr"]>0 and row["oos_pf"]>=1.10 and row["oos_n"]>=20 else ""
    print(f"{row['strategy']:<33} {row['rr']:>5.1f} {row['n']:>6} {row['wr']:>6.1f} "
          f"{row['sum_r']:>8.1f} {row['pf']:>5.2f} "
          f"{row['is_sumr']:>8.1f} {row['is_pf']:>6.2f} "
          f"{row['oos_n']:>6} {row['oos_sumr']:>8.1f} {row['oos_pf']:>7.2f}  {ok}")

print("\n── BEST RR PER STRATEGY ──────────────────────────────────────────────")
best = df.loc[df.groupby("strategy")["oos_sumr"].idxmax()].sort_values("oos_sumr", ascending=False)
for _, row in best.iterrows():
    ok = " ✓✓" if row["oos_pf"]>=1.20 and row["is_pf"]>=1.10 else \
         " ✓"  if row["oos_pf"]>=1.10 else ""
    print(f"  {row['strategy']:<33} RR={row['rr']:.1f}  OOS={row['oos_sumr']:+.1f}R  OOS_PF={row['oos_pf']:.2f}  IS={row['is_sumr']:+.1f}R  IS_PF={row['is_pf']:.2f}{ok}")

out = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\eurusd_scalping_scan.csv")
df.to_csv(out, index=False)
print(f"\nSaved: {out}")
