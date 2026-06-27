"""
EURUSD Mean Reversion Scan — opposite logic to trend-following portfolio.
Instead of buying breakouts and EMA reclaims WITH the trend,
we FADE extended moves and bet on price returning to mean.

Strategies tested:
1. RSI oversold bounce / overbought fade
2. Bollinger Band mean reversion (touch lower/upper band)
3. Failed NR7 breakout (breakout fires but closes back inside = trap)
4. Failed inside day breakout (same — fade the false break)
5. Counter-trend EMA bounce (no trend filter — just bounce off EMA)
6. Extreme EMA extension (price too far from EMA → snap back)

RR tested: 1.0, 1.5, 2.0, 3.0, 4.0
(mean reversion targets are smaller — you're going to the mean, not past it)

Split: IS 2018-2022, OOS 2023-2026
"""
import pandas as pd
import numpy as np
from pathlib import Path

MT5_FILES = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files")
CANDLES   = MT5_FILES / "CandleExports_2018"

CFG = {
    "h1":          CANDLES / "EURUSD.a_H1.csv",
    "d1":          CANDLES / "EURUSD.a_Daily.csv",
    "spread_pts":  0.00003,
    "comm_per_lot": 7.0,
    "tick_size":   0.00001,
    "tick_value":  1.0,
}

RR_VALUES  = [1.0, 1.5, 2.0, 3.0, 4.0]
ATR_PERIOD = 14
RSI_PERIOD = 14
BB_PERIOD  = 20
SPLIT_YEAR = 2023


def read_csv(path):
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [c.strip("<>").lower().strip() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"]) if "time" in df.columns else pd.to_datetime(df["date"])
    return df.set_index("dt").sort_index()


def rsi(series, period=14):
    delta = series.diff()
    gain  = delta.clip(lower=0).ewm(span=period, adjust=False).mean()
    loss  = (-delta.clip(upper=0)).ewm(span=period, adjust=False).mean()
    rs    = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def build_h1(h1_raw, d1_raw):
    h1 = h1_raw.copy()

    # ATR
    tr = pd.concat([
        h1["high"] - h1["low"],
        (h1["high"] - h1["close"].shift(1)).abs(),
        (h1["low"]  - h1["close"].shift(1)).abs(),
    ], axis=1).max(axis=1)
    h1["atr"] = tr.ewm(span=ATR_PERIOD, adjust=False).mean()

    # EMAs
    for p in [20, 50, 100, 200]:
        h1[f"ema{p}"] = h1["close"].ewm(span=p, adjust=False).mean()

    # RSI
    h1["rsi"] = rsi(h1["close"], RSI_PERIOD)

    # Bollinger Bands
    h1["bb_mid"]   = h1["close"].rolling(BB_PERIOD).mean()
    h1["bb_std"]   = h1["close"].rolling(BB_PERIOD).std()
    h1["bb_upper"] = h1["bb_mid"] + 2 * h1["bb_std"]
    h1["bb_lower"] = h1["bb_mid"] - 2 * h1["bb_std"]
    h1["bb_width"] = (h1["bb_upper"] - h1["bb_lower"]) / h1["bb_mid"]

    # ATR rank
    h1["atr_pct"]  = h1["atr"] / h1["close"]
    h1["atr_rank"] = h1["atr_pct"].rolling(200).rank(pct=True)

    # D1 indicators
    d1 = d1_raw.copy()
    d1["d1_ema200"] = d1["close"].ewm(span=200, adjust=False).mean()
    d1["d1_ema50"]  = d1["close"].ewm(span=50,  adjust=False).mean()
    d1["d1_range"]  = d1["high"] - d1["low"]
    d1["nr7"]       = d1["d1_range"] == d1["d1_range"].rolling(7).min()
    d1["inside"]    = (d1["high"] < d1["high"].shift(1)) & (d1["low"] > d1["low"].shift(1))

    def map_d1(series, shift=1):
        s = series.shift(shift)
        s.index = s.index.date
        full = pd.date_range(pd.Timestamp(min(s.index)), pd.Timestamp(max(s.index)), freq="D")
        s = s.reindex(full).ffill()
        return pd.to_datetime(h1.index.date).map(s)

    h1["d1_ema200"]   = map_d1(d1["d1_ema200"])
    h1["d1_ema50"]    = map_d1(d1["d1_ema50"])
    h1["prev_nr7"]    = map_d1(d1["nr7"]).fillna(False).astype(bool)
    h1["prev_inside"] = map_d1(d1["inside"]).fillna(False).astype(bool)
    h1["prev1_high"]  = map_d1(d1["high"])
    h1["prev1_low"]   = map_d1(d1["low"])
    h1["prev2_high"]  = map_d1(d1["high"], shift=2)
    h1["prev2_low"]   = map_d1(d1["low"],  shift=2)

    # EMA distance % (how far price is from EMA200)
    h1["ema200_dist_pct"] = (h1["close"] - h1["ema200"]) / h1["ema200"] * 100

    return h1


def sim(h1, signals, direction, stop_fn, rr, label):
    sp  = CFG["spread_pts"]
    com = CFG["comm_per_lot"]
    ts  = CFG["tick_size"]
    tv  = CFG["tick_value"]
    trades = []
    for dt in h1.index[signals]:
        row = h1.loc[dt]
        sd  = stop_fn(row)
        if sd <= 0 or np.isnan(sd) or np.isinf(sd):
            continue
        entry = row["close"]
        sl = entry - sd if direction == 1 else entry + sd
        tp = entry + sd * rr if direction == 1 else entry - sd * rr

        future  = h1.loc[dt:].iloc[1:101]   # 100 bars max for mean reversion
        r_gross = None; exit_dt = None; reason = "timeout"
        for fdt, fr in future.iterrows():
            if direction == 1:
                if fr["low"]  <= sl: r_gross=-1.0; exit_dt=fdt; reason="SL"; break
                if fr["high"] >= tp: r_gross=rr;   exit_dt=fdt; reason="TP"; break
            else:
                if fr["high"] >= sl: r_gross=-1.0; exit_dt=fdt; reason="SL"; break
                if fr["low"]  <= tp: r_gross=rr;   exit_dt=fdt; reason="TP"; break
        if r_gross is None:
            continue
        cost_r = (sp / sd) + (com * ts / tv / sd)
        trades.append({
            "strategy": label, "rr": rr,
            "entry_dt": dt, "r_gross": r_gross,
            "cost_r": cost_r, "r_net": r_gross - cost_r,
            "reason": reason, "year": dt.year,
        })
    return trades


def stats(trades, label, rr):
    if len(trades) < 15:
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


# ── load ─────────────────────────────────────────────────────────────────────
print("Loading EURUSD...")
h1_raw = read_csv(CFG["h1"])
d1_raw = read_csv(CFG["d1"])
h1     = build_h1(h1_raw, d1_raw)
print(f"H1 bars: {len(h1)}  ({h1.index[0].date()} → {h1.index[-1].date()})")

all_results = []

for RR in RR_VALUES:
    print(f"\nRR={RR} ...", end=" ", flush=True)

    def atr_stop(row):     return max(1.25 * row["atr"], 1e-9)
    def half_atr(row):     return max(0.5  * row["atr"], 1e-9)
    def bb_stop_long(row): return max(row["close"] - row["bb_lower"], 0.5 * row["atr"])
    def bb_stop_short(row):return max(row["bb_upper"] - row["close"], 0.5 * row["atr"])

    strategies = []

    # ── 1. RSI OVERSOLD BOUNCE (with D1 uptrend) ──────────────────────────
    sig = (h1["close"] > h1["d1_ema200"]) & \
          (h1["rsi"] < 35) & \
          (h1["close"] > h1["open"])
    strategies.append((sig, +1, atr_stop, "RSI_Oversold_Bounce_Uptrend"))

    # RSI oversold ANY trend
    sig = (h1["rsi"] < 30) & (h1["close"] > h1["open"])
    strategies.append((sig, +1, atr_stop, "RSI_Oversold_Bounce_Any"))

    # ── 2. RSI OVERBOUGHT FADE (with D1 downtrend) ───────────────────────
    sig = (h1["close"] < h1["d1_ema200"]) & \
          (h1["rsi"] > 65) & \
          (h1["close"] < h1["open"])
    strategies.append((sig, -1, atr_stop, "RSI_Overbought_Fade_Downtrend"))

    # RSI overbought ANY trend
    sig = (h1["rsi"] > 70) & (h1["close"] < h1["open"])
    strategies.append((sig, -1, atr_stop, "RSI_Overbought_Fade_Any"))

    # ── 3. BOLLINGER BAND LOWER BOUNCE ────────────────────────────────────
    sig = (h1["close"] < h1["bb_lower"]) & \
          (h1["close"] > h1["open"])   # close below lower band but bullish bar
    strategies.append((sig, +1, bb_stop_long, "BB_Lower_Bounce"))

    # BB lower bounce in uptrend only
    sig = (h1["close"] > h1["d1_ema200"]) & \
          (h1["close"] < h1["bb_lower"]) & \
          (h1["close"] > h1["open"])
    strategies.append((sig, +1, bb_stop_long, "BB_Lower_Bounce_Uptrend"))

    # ── 4. BOLLINGER BAND UPPER FADE ──────────────────────────────────────
    sig = (h1["close"] > h1["bb_upper"]) & \
          (h1["close"] < h1["open"])   # close above upper band but bearish bar
    strategies.append((sig, -1, bb_stop_short, "BB_Upper_Fade"))

    # BB upper fade in downtrend only
    sig = (h1["close"] < h1["d1_ema200"]) & \
          (h1["close"] > h1["bb_upper"]) & \
          (h1["close"] < h1["open"])
    strategies.append((sig, -1, bb_stop_short, "BB_Upper_Fade_Downtrend"))

    # ── 5. FAILED NR7 BREAKOUT (fade the fake break) ─────────────────────
    # NR7 breaks high but CLOSES BACK below → trap, sell it
    sig = h1["prev_nr7"] & \
          (h1["high"] > h1["prev1_high"]) & \
          (h1["close"] < h1["prev1_high"]) & \
          (h1["close"] < h1["open"])
    strategies.append((sig, -1, atr_stop, "Failed_NR7_Breakout_Short"))

    # NR7 breaks low but CLOSES BACK above → trap, buy it
    sig = h1["prev_nr7"] & \
          (h1["low"] < h1["prev1_low"]) & \
          (h1["close"] > h1["prev1_low"]) & \
          (h1["close"] > h1["open"])
    strategies.append((sig, +1, atr_stop, "Failed_NR7_Breakdown_Long"))

    # ── 6. FAILED INSIDE DAY BREAKOUT ────────────────────────────────────
    # Inside day breaks high but closes back inside → sell
    sig = h1["prev_inside"] & \
          (h1["high"] > h1["prev2_high"]) & \
          (h1["close"] < h1["prev2_high"]) & \
          (h1["close"] < h1["open"])
    strategies.append((sig, -1, atr_stop, "Failed_InsideDay_Short"))

    # Inside day breaks low but closes back inside → buy
    sig = h1["prev_inside"] & \
          (h1["low"] < h1["prev2_low"]) & \
          (h1["close"] > h1["prev2_low"]) & \
          (h1["close"] > h1["open"])
    strategies.append((sig, +1, atr_stop, "Failed_InsideDay_Long"))

    # ── 7. COUNTER-TREND EMA BOUNCE (no trend filter) ────────────────────
    # Price dips below EMA50 and bounces in ANY market condition
    sig = (h1["low"]  <= h1["ema50"]) & \
          (h1["close"] > h1["ema50"]) & \
          (h1["close"] > h1["open"])
    strategies.append((sig, +1, half_atr, "EMA50_Bounce_AnyTrend"))

    # Price spikes above EMA50 and fades in ANY market condition
    sig = (h1["high"]  >= h1["ema50"]) & \
          (h1["close"]  < h1["ema50"]) & \
          (h1["close"]  < h1["open"])
    strategies.append((sig, -1, half_atr, "EMA50_Fade_AnyTrend"))

    # ── 8. EMA EXTENSION SNAP-BACK ───────────────────────────────────────
    # Price has moved >1% above EMA200 → bet on snap back down
    sig = (h1["ema200_dist_pct"] > 1.0) & \
          (h1["rsi"] > 65) & \
          (h1["close"] < h1["open"])
    strategies.append((sig, -1, atr_stop, "EMA_Extension_Fade_Short"))

    # Price has moved >1% below EMA200 → bet on snap back up
    sig = (h1["ema200_dist_pct"] < -1.0) & \
          (h1["rsi"] < 35) & \
          (h1["close"] > h1["open"])
    strategies.append((sig, +1, atr_stop, "EMA_Extension_Snap_Long"))

    # ── 9. RSI + BB COMBO (strongest mean reversion signal) ──────────────
    sig = (h1["rsi"] < 35) & \
          (h1["close"] < h1["bb_lower"]) & \
          (h1["close"] > h1["open"])
    strategies.append((sig, +1, bb_stop_long, "RSI_BB_Oversold_Combo"))

    sig = (h1["rsi"] > 65) & \
          (h1["close"] > h1["bb_upper"]) & \
          (h1["close"] < h1["open"])
    strategies.append((sig, -1, bb_stop_short, "RSI_BB_Overbought_Combo"))

    count = 0
    for sig_series, direction, stop_fn, label in strategies:
        t = sim(h1, sig_series, direction, stop_fn, RR, label)
        s = stats(t, label, RR)
        if s:
            all_results.append(s)
            count += 1
    print(f"{count} strategies")


# ── output ────────────────────────────────────────────────────────────────────
df = pd.DataFrame(all_results).sort_values("oos_sumr", ascending=False)

print("\n\n" + "="*115)
print("  EURUSD MEAN REVERSION — ALL RR — ranked by OOS SumR")
print("="*115)
print(f"\n{'Strategy':<35} {'RR':>5} {'N':>5} {'WR%':>6} {'SumR':>8} {'PF':>5} "
      f"{'IS_R':>8} {'IS_PF':>6} {'OOS_N':>6} {'OOS_R':>8} {'OOS_PF':>7} {'OK'}")
print("-"*115)
for _, row in df.head(30).iterrows():
    ok = "✓✓" if row["oos_sumr"]>0 and row["oos_pf"]>=1.20 and row["is_pf"]>=1.10 and row["oos_n"]>=20 else \
         "✓"  if row["oos_sumr"]>0 and row["oos_pf"]>=1.10 and row["oos_n"]>=20 else ""
    print(f"{row['strategy']:<35} {row['rr']:>5.1f} {row['n']:>5} {row['wr']:>6.1f} "
          f"{row['sum_r']:>8.1f} {row['pf']:>5.2f} "
          f"{row['is_sumr']:>8.1f} {row['is_pf']:>6.2f} "
          f"{row['oos_n']:>6} {row['oos_sumr']:>8.1f} {row['oos_pf']:>7.2f}  {ok}")

# best RR per strategy
print("\n\n" + "="*85)
print("  BEST RR PER STRATEGY")
print("="*85)
best = df.loc[df.groupby("strategy")["oos_sumr"].idxmax()].sort_values("oos_sumr", ascending=False)
print(f"\n{'Strategy':<35} {'RR':>5} {'OOS_R':>8} {'OOS_PF':>8} {'IS_R':>8} {'IS_PF':>8}")
print("-"*80)
for _, row in best.iterrows():
    ok = " ✓✓" if row["oos_pf"]>=1.20 and row["is_pf"]>=1.10 else \
         " ✓"  if row["oos_pf"]>=1.10 else ""
    print(f"{row['strategy']:<35} {row['rr']:>5.1f} {row['oos_sumr']:>8.1f} "
          f"{row['oos_pf']:>8.2f} {row['is_sumr']:>8.1f} {row['is_pf']:>8.2f}{ok}")

out = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\eurusd_meanrev_scan.csv")
df.to_csv(out, index=False)
print(f"\nSaved: {out}")
