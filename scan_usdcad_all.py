"""
USDCAD — Full Strategy Family Scan — All RR values 1.5 to 10
IS: 2018-2022  |  OOS: 2023-2026

Goal: find best 1 long + 1 short for USDCAD

Families:
  1. Trend following   — EMA reclaim/reject (20, 50, 100, 200), H4 filtered
  2. Breakout          — PDL/PDH sweep, inside day, NR7, low-vol range
  3. Mean reversion    — Failed NR7, failed inside day, RSI bounce/fade, BB
  4. Session           — London open, NY open, Asia range

Costs: USDCAD forex pair
  Spread  = 0.0002 (2 pips — from broker CSV, spread col shows ~20 points = 0.0002)
  Commission = $7/lot → 0.00007 price units (7 * 0.00001 / 1.0)
  Tick size  = 0.00001
"""
import pandas as pd
import numpy as np
from pathlib import Path

CANDLES    = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal"
                  r"\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018")

RR_VALUES  = [1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 10.0]
SPLIT_YEAR = 2023
SPREAD_PTS = 0.0002    # 2 pips in price units
COMM_PRICE = 0.00007   # $7/lot at tick_size=0.00001, tick_value~1.0
TOTAL_COST = SPREAD_PTS + COMM_PRICE   # ~0.00027 per trade


def read_csv(path):
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [c.strip("<>").lower().strip() for c in df.columns]
    if "time" in df.columns:
        df["dt"] = pd.to_datetime(df["date"] + " " + df["time"])
    else:
        df["dt"] = pd.to_datetime(df["date"])
    return df.set_index("dt").sort_index()


def ema_s(s, span):
    return s.ewm(span=span, adjust=False, min_periods=span).mean()


def calc_atr(df, period=14):
    pc = df["close"].shift(1)
    tr = pd.concat([(df["high"]-df["low"]).abs(),
                    (df["high"]-pc).abs(),
                    (df["low"]-pc).abs()], axis=1).max(axis=1)
    return tr.rolling(period, min_periods=period).mean()


def rsi(close, period=14):
    delta = close.diff()
    gain  = delta.clip(lower=0).ewm(span=period, adjust=False).mean()
    loss  = (-delta.clip(upper=0)).ewm(span=period, adjust=False).mean()
    return 100 - 100 / (1 + gain / loss.replace(0, np.nan))


# ── Load data ─────────────────────────────────────────────────────────────────
print("Loading USDCAD H1, H4, Daily...")
h1_raw = read_csv(CANDLES / "USDCAD.a_H1.csv")
h4_raw = read_csv(CANDLES / "USDCAD.a_H4.csv")
d1_raw = read_csv(CANDLES / "USDCAD.a_Daily.csv")

# ── H1 indicators ─────────────────────────────────────────────────────────────
h1 = h1_raw.copy()
h1["atr"]      = calc_atr(h1)
h1["atr_pct"]  = h1["atr"] / h1["close"].replace(0, np.nan)
h1["atr_rank"] = h1["atr_pct"].rolling(200).rank(pct=True)
for p in [20, 50, 100, 200]:
    h1[f"ema{p}"] = ema_s(h1["close"], p)
h1["hh12"]   = h1["high"].shift(1).rolling(12).max()
h1["ll12"]   = h1["low"].shift(1).rolling(12).min()
h1["rsi14"]  = rsi(h1["close"])
h1["bb_mid"]   = h1["close"].rolling(20).mean()
h1["bb_std"]   = h1["close"].rolling(20).std()
h1["bb_upper"] = h1["bb_mid"] + 2 * h1["bb_std"]
h1["bb_lower"] = h1["bb_mid"] - 2 * h1["bb_std"]
h1["hour"]   = h1.index.hour
h1["year"]   = h1.index.year
h1["date_"]  = h1.index.date

# ── D1 indicators → map to H1 ─────────────────────────────────────────────────
d1 = d1_raw.copy()
d1["d1_range"] = d1["high"] - d1["low"]
d1["nr7"]      = d1["d1_range"] == d1["d1_range"].rolling(7).min()
d1["inside"]   = (d1["high"] < d1["high"].shift(1)) & (d1["low"] > d1["low"].shift(1))
for p in [50, 200]:
    d1[f"ema{p}"] = ema_s(d1["close"], p)
d1["date_"] = d1.index.date

def map_d1_col(col, shift=1):
    tmp = d1.copy()
    tmp["val"] = d1[col].shift(shift)
    lk = tmp.set_index("date_")["val"]
    lk.index = pd.to_datetime(lk.index.astype(str))
    lk2 = lk.reindex(pd.date_range(lk.index.min(), lk.index.max(), freq="D")).ffill()
    lk2.index = lk2.index.date
    return pd.Series(h1["date_"].map(lk2).values, index=h1.index)

h1["prev_nr7"]    = map_d1_col("nr7").fillna(False).astype(bool)
h1["prev_inside"] = map_d1_col("inside").fillna(False).astype(bool)
h1["d1_high"]     = map_d1_col("high")
h1["d1_low"]      = map_d1_col("low")
h1["d1_high2"]    = map_d1_col("high", shift=2)
h1["d1_low2"]     = map_d1_col("low",  shift=2)
h1["d1_ema50"]    = map_d1_col("ema50")
h1["d1_ema200"]   = map_d1_col("ema200")
h1["d1_close"]    = map_d1_col("close")

# ── H4 → H1 ──────────────────────────────────────────────────────────────────
h4 = h4_raw.copy()
h4["ema50"]   = ema_s(h4["close"], 50)
h4["slope50"] = (h4["ema50"] - h4["ema50"].shift(10)) / h4["close"].replace(0, np.nan) * 100
h4_shifted = h4[["ema50", "slope50"]].copy()
h4_shifted.index = h4_shifted.index + pd.Timedelta(hours=4)
h4_merge = h4_shifted.reset_index()
h4_merge.columns = ["dt", "h4_ema50", "h4_slope50"]
merged = pd.merge_asof(
    h1.reset_index().sort_values("dt"),
    h4_merge.sort_values("dt"),
    on="dt", direction="backward"
).set_index("dt").sort_index()
h1 = merged

print(f"H1 bars: {len(h1)}  ({h1.index[0].date()} → {h1.index[-1].date()})")


# ── Simulator ─────────────────────────────────────────────────────────────────
def sim(signals, direction, stop_fn, rr, label):
    trades = []
    for dt in h1.index[signals]:
        row = h1.loc[dt]
        sd  = stop_fn(row)
        if sd <= 0 or np.isnan(sd) or np.isinf(sd):
            continue
        entry = float(row["close"])
        sl = entry - sd if direction == 1 else entry + sd
        tp = entry + sd * rr if direction == 1 else entry - sd * rr
        future = h1.loc[dt:].iloc[1:301]
        r_gross = None
        for fdt, fr in future.iterrows():
            hi = float(fr["high"]); lo = float(fr["low"])
            if direction == 1:
                if lo <= sl: r_gross = -1.0; break
                if hi >= tp: r_gross = rr;   break
            else:
                if hi >= sl: r_gross = -1.0; break
                if lo <= tp: r_gross = rr;   break
        if r_gross is None:
            continue
        cost_r = TOTAL_COST / sd
        trades.append({"strategy": label, "rr": rr,
                        "r_net": r_gross - cost_r, "year": dt.year})
    return trades


def stats(trades, label, rr):
    if len(trades) < 15:
        return None
    df  = pd.DataFrame(trades)
    r   = df["r_net"]
    is_r  = r[df["year"] <  SPLIT_YEAR]
    oos_r = r[df["year"] >= SPLIT_YEAR]
    def pf(s):
        gp = float(s[s>0].sum()) if len(s[s>0]) else 0
        gl = float(abs(s[s<0].sum())) if len(s[s<0]) else 0.001
        return round(gp/gl, 2)
    return {
        "strategy": label, "rr": rr,
        "n": len(r), "wr": round((r>0).mean()*100, 1),
        "sum_r": round(r.sum(), 1), "avg_r": round(r.mean(), 3), "pf": pf(r),
        "is_n": len(is_r),  "is_sumr": round(is_r.sum(), 1),  "is_pf": pf(is_r),
        "oos_n": len(oos_r),"oos_sumr": round(oos_r.sum(), 1),"oos_pf": pf(oos_r),
    }


# ── Run all strategies × all RR ───────────────────────────────────────────────
all_results = []

for RR in RR_VALUES:
    print(f"  RR={RR:.1f} ...", end=" ", flush=True)

    def atr_stop(r):   return max(1.25 * float(r["atr"]), 1e-9)
    def atr_1x(r):     return max(1.0  * float(r["atr"]), 1e-9)
    def rng_stop_l(r): return max(float(r["close"]) - float(r["ll12"]), float(r["atr"]))
    def rng_stop_s(r): return max(float(r["hh12"])  - float(r["close"]),float(r["atr"]))
    def nr7_stop_s(r): return max(float(r["high"])  - float(r["close"]),1.25*float(r["atr"]))
    def nr7_stop_l(r): return max(float(r["close"]) - float(r["low"]),  1.25*float(r["atr"]))
    def pdl_stop(r):   return max(float(r["close"]) - float(r["low"]),  0.50*float(r["atr"]))
    def pdh_stop(r):   return max(float(r["high"])  - float(r["close"]),0.50*float(r["atr"]))

    strats = []

    # ═══ FAMILY 1: TREND FOLLOWING ════════════════════════════════════════════
    for p in [20, 50, 100]:
        sig = (h1["d1_close"] > h1["d1_ema200"]) & \
              (h1["low"]   <= h1[f"ema{p}"]) & \
              (h1["close"]  > h1[f"ema{p}"]) & (h1["close"] > h1["open"])
        strats.append((sig, +1, atr_stop, f"EMA{p}_Reclaim_Long"))

        sig = (h1["d1_close"] < h1["d1_ema200"]) & \
              (h1["high"]  >= h1[f"ema{p}"]) & \
              (h1["close"]  < h1[f"ema{p}"]) & (h1["close"] < h1["open"])
        strats.append((sig, -1, atr_stop, f"EMA{p}_Reject_Short"))

    sig = (h1["low"] <= h1["ema200"]) & (h1["close"] > h1["ema200"]) & (h1["close"] > h1["open"])
    strats.append((sig, +1, atr_stop, "EMA200_Reclaim_Long"))
    sig = (h1["high"] >= h1["ema200"]) & (h1["close"] < h1["ema200"]) & (h1["close"] < h1["open"])
    strats.append((sig, -1, atr_stop, "EMA200_Reject_Short"))

    # H4 filtered
    sig = h1["h4_ema50"].notna() & (h1["close"] > h1["h4_ema50"]) & (h1["h4_slope50"] > 0) & \
          (h1["low"] <= h1["ema20"]) & (h1["close"] > h1["ema20"]) & (h1["close"] > h1["open"])
    strats.append((sig, +1, atr_stop, "H4Bull_EMA20_Reclaim"))

    sig = h1["h4_ema50"].notna() & (h1["close"] < h1["h4_ema50"]) & (h1["h4_slope50"] < 0) & \
          (h1["high"] >= h1["ema20"]) & (h1["close"] < h1["ema20"]) & (h1["close"] < h1["open"])
    strats.append((sig, -1, atr_stop, "H4Bear_EMA20_Reject"))

    # D1 EMA50 + EMA20 + London hours (8-12 for USDCAD, CAD-active session)
    sig = (h1["d1_close"] > h1["d1_ema50"]) & \
          (h1["low"]   <= h1["ema20"]) & (h1["close"] > h1["ema20"]) & \
          (h1["close"]  > h1["open"]) & h1["hour"].between(12, 17)
    strats.append((sig, +1, atr_stop, "D1EMA50_EMA20_Reclaim_NY"))

    sig = (h1["d1_close"] < h1["d1_ema50"]) & \
          (h1["high"]  >= h1["ema20"]) & (h1["close"] < h1["ema20"]) & \
          (h1["close"]  < h1["open"]) & h1["hour"].between(12, 17)
    strats.append((sig, -1, atr_stop, "D1EMA50_EMA20_Reject_NY"))

    # ═══ FAMILY 2: BREAKOUT ════════════════════════════════════════════════════
    # PDL sweep long
    sig = (h1["d1_close"] > h1["d1_ema50"]) & \
          (h1["low"] < h1["d1_low2"]) & (h1["close"] > h1["d1_low2"]) & \
          (h1["close"] > h1["open"]) & h1["hour"].between(12, 17)
    strats.append((sig, +1, pdl_stop, "PDL_Sweep_Long"))

    # PDH sweep short
    sig = (h1["d1_close"] < h1["d1_ema50"]) & \
          (h1["high"] > h1["d1_high2"]) & (h1["close"] < h1["d1_high2"]) & \
          (h1["close"] < h1["open"]) & h1["hour"].between(12, 17)
    strats.append((sig, -1, pdh_stop, "PDH_Sweep_Short"))

    # PDL/PDH no filter
    sig = (h1["low"] < h1["d1_low"]) & (h1["close"] > h1["d1_low"]) & (h1["close"] > h1["open"])
    strats.append((sig, +1, pdl_stop, "PDL_Sweep_NoFilter"))
    sig = (h1["high"] > h1["d1_high"]) & (h1["close"] < h1["d1_high"]) & (h1["close"] < h1["open"])
    strats.append((sig, -1, pdh_stop, "PDH_Sweep_NoFilter"))

    # Inside day breakout
    sig = h1["prev_inside"] & (h1["high"] > h1["d1_high2"]) & (h1["close"] > h1["open"])
    strats.append((sig, +1, atr_stop, "InsideDay_Long"))
    sig = h1["prev_inside"] & (h1["low"]  < h1["d1_low2"])  & (h1["close"] < h1["open"])
    strats.append((sig, -1, atr_stop, "InsideDay_Short"))

    # NR7 breakout
    sig = h1["prev_nr7"] & (h1["high"] > h1["d1_high"]) & (h1["close"] > h1["open"])
    strats.append((sig, +1, atr_stop, "NR7_Breakout_Long"))
    sig = h1["prev_nr7"] & (h1["low"]  < h1["d1_low"])  & (h1["close"] < h1["open"])
    strats.append((sig, -1, atr_stop, "NR7_Breakout_Short"))

    # Low vol range breakout
    sig = (h1["atr_rank"] < 0.20) & (h1["high"] > h1["hh12"]) & \
          (h1["close"] > h1["hh12"]) & (h1["close"] > h1["open"])
    strats.append((sig, +1, rng_stop_l, "LowVol_Range_Long"))
    sig = (h1["atr_rank"] < 0.20) & (h1["low"]  < h1["ll12"]) & \
          (h1["close"] < h1["ll12"]) & (h1["close"] < h1["open"])
    strats.append((sig, -1, rng_stop_s, "LowVol_Range_Short"))

    # ═══ FAMILY 3: MEAN REVERSION ══════════════════════════════════════════════
    sig = h1["prev_nr7"] & (h1["high"] > h1["d1_high"]) & \
          (h1["close"] < h1["d1_high"]) & (h1["close"] < h1["open"])
    strats.append((sig, -1, nr7_stop_s, "Failed_NR7_Short"))
    sig = h1["prev_nr7"] & (h1["low"]  < h1["d1_low"]) & \
          (h1["close"] > h1["d1_low"])  & (h1["close"] > h1["open"])
    strats.append((sig, +1, nr7_stop_l, "Failed_NR7_Long"))

    sig = h1["prev_inside"] & (h1["high"] > h1["d1_high2"]) & \
          (h1["close"] < h1["d1_high2"]) & (h1["close"] < h1["open"])
    strats.append((sig, -1, atr_stop, "Failed_InsideDay_Short"))
    sig = h1["prev_inside"] & (h1["low"]  < h1["d1_low2"]) & \
          (h1["close"] > h1["d1_low2"])  & (h1["close"] > h1["open"])
    strats.append((sig, +1, atr_stop, "Failed_InsideDay_Long"))

    # RSI bounce/fade
    sig = (h1["rsi14"] < 30) & (h1["d1_close"] > h1["d1_ema200"]) & (h1["close"] > h1["open"])
    strats.append((sig, +1, atr_stop, "RSI_Oversold_Bounce"))
    sig = (h1["rsi14"] > 70) & (h1["d1_close"] < h1["d1_ema200"]) & (h1["close"] < h1["open"])
    strats.append((sig, -1, atr_stop, "RSI_Overbought_Fade"))

    # BB bounce/fade
    sig = (h1["close"] < h1["bb_lower"]) & (h1["close"] > h1["open"]) & \
          (h1["d1_close"] > h1["d1_ema200"])
    strats.append((sig, +1, atr_1x, "BB_Lower_Bounce"))
    sig = (h1["close"] > h1["bb_upper"]) & (h1["close"] < h1["open"]) & \
          (h1["d1_close"] < h1["d1_ema200"])
    strats.append((sig, -1, atr_1x, "BB_Upper_Fade"))

    # EMA extension snap-back
    for p in [50, 100]:
        sig = (h1["close"] > h1[f"ema{p}"] * 1.005) & \
              (h1["close"] < h1["open"]) & (h1["d1_close"] > h1["d1_ema200"])
        strats.append((sig, -1, atr_stop, f"EMA{p}_Extension_Fade"))
        sig = (h1["close"] < h1[f"ema{p}"] * 0.995) & \
              (h1["close"] > h1["open"]) & (h1["d1_close"] > h1["d1_ema200"])
        strats.append((sig, +1, atr_stop, f"EMA{p}_Snap_Long"))

    # ═══ FAMILY 4: SESSION-BASED (CAD-relevant: NY session 12-17 GMT) ══════════
    ny = h1["hour"].between(12, 17)
    sig = ny & (h1["close"] > h1["open"]) & (h1["d1_close"] > h1["d1_ema200"]) & (h1["rsi14"] > 55)
    strats.append((sig, +1, atr_stop, "NY_Session_Momentum_Long"))
    sig = ny & (h1["close"] < h1["open"]) & (h1["d1_close"] < h1["d1_ema200"]) & (h1["rsi14"] < 45)
    strats.append((sig, -1, atr_stop, "NY_Session_Momentum_Short"))

    london = h1["hour"].between(8, 10)
    sig = london & (h1["close"] > h1["open"]) & (h1["d1_close"] > h1["d1_ema200"])
    strats.append((sig, +1, atr_stop, "London_Open_Long"))
    sig = london & (h1["close"] < h1["open"]) & (h1["d1_close"] < h1["d1_ema200"])
    strats.append((sig, -1, atr_stop, "London_Open_Short"))

    # Asia range breakout (00-04 GMT)
    asia = h1["hour"].between(0, 4)
    sig = asia & (h1["close"] > h1["open"]) & (h1["high"] > h1["hh12"]) & \
          (h1["d1_close"] > h1["d1_ema200"])
    strats.append((sig, +1, rng_stop_l, "Asia_Range_Long"))
    sig = asia & (h1["close"] < h1["open"]) & (h1["low"] < h1["ll12"]) & \
          (h1["d1_close"] < h1["d1_ema200"])
    strats.append((sig, -1, rng_stop_s, "Asia_Range_Short"))

    # ═══ FAMILY 5: CAD-SPECIFIC (Oil correlation, BOC hours) ═══════════════════
    # CAD usually moves on oil correlation — test 13:30 GMT (US oil inventory)
    oil_hr = h1["hour"].isin([13, 14])
    sig = oil_hr & (h1["close"] > h1["open"]) & (h1["d1_close"] > h1["d1_ema50"])
    strats.append((sig, +1, atr_stop, "Oil_Hour_Long"))
    sig = oil_hr & (h1["close"] < h1["open"]) & (h1["d1_close"] < h1["d1_ema50"])
    strats.append((sig, -1, atr_stop, "Oil_Hour_Short"))

    # EMA20 reclaim no filter (pure)
    sig = (h1["low"] <= h1["ema20"]) & (h1["close"] > h1["ema20"]) & (h1["close"] > h1["open"])
    strats.append((sig, +1, atr_stop, "EMA20_Reclaim_NoFilter"))
    sig = (h1["high"] >= h1["ema20"]) & (h1["close"] < h1["ema20"]) & (h1["close"] < h1["open"])
    strats.append((sig, -1, atr_stop, "EMA20_Reject_NoFilter"))

    count = 0
    for sig_s, direction, stop_fn, label in strats:
        t = sim(sig_s, direction, stop_fn, RR, label)
        s = stats(t, label, RR)
        if s:
            all_results.append(s)
            count += 1
    print(f"{count} strategies")


# ── Results ───────────────────────────────────────────────────────────────────
df = pd.DataFrame(all_results)
df.to_csv(Path(__file__).parent / "usdcad_all_scan.csv", index=False)

df_sorted = df.sort_values("oos_sumr", ascending=False)

print("\n\n" + "="*125)
print("  USDCAD — ALL STRATEGY FAMILIES × ALL RR — ranked by OOS SumR")
print("="*125)
print(f"\n{'Strategy':<35} {'RR':>5} {'N':>5} {'WR%':>6} {'SumR':>8} {'PF':>5} "
      f"{'IS_R':>8} {'IS_PF':>6} {'OOS_N':>6} {'OOS_R':>8} {'OOS_PF':>7}  OK")
print("-"*125)
for _, row in df_sorted.head(60).iterrows():
    ok = "✓✓" if row["oos_sumr"]>0 and row["oos_pf"]>=1.20 and row["is_pf"]>=1.10 and row["oos_n"]>=20 else \
         "✓"  if row["oos_sumr"]>0 and row["oos_pf"]>=1.10 and row["oos_n"]>=15 else ""
    print(f"{row['strategy']:<35} {row['rr']:>5.1f} {row['n']:>5} {row['wr']:>6.1f} "
          f"{row['sum_r']:>8.1f} {row['pf']:>5.2f} {row['is_sumr']:>8.1f} {row['is_pf']:>6.2f} "
          f"{row['oos_n']:>6} {row['oos_sumr']:>8.1f} {row['oos_pf']:>7.2f}  {ok}")

# ── Best RR per strategy ───────────────────────────────────────────────────────
print("\n\n" + "="*125)
print("  BEST RR PER STRATEGY (highest OOS SumR)")
print("="*125)
best = df.loc[df.groupby("strategy")["oos_sumr"].idxmax()].sort_values("oos_sumr", ascending=False)
print(f"\n{'Strategy':<35} {'RR':>5} {'N':>5} {'WR%':>6} {'IS_PF':>7} {'OOS_R':>8} {'OOS_PF':>8}  OK")
print("-"*80)
for _, row in best.iterrows():
    ok = "✓✓" if row["oos_sumr"]>0 and row["oos_pf"]>=1.20 and row["is_pf"]>=1.10 and row["oos_n"]>=20 else \
         "✓"  if row["oos_sumr"]>0 and row["oos_pf"]>=1.10 and row["oos_n"]>=15 else ""
    print(f"{row['strategy']:<35} {row['rr']:>5.1f} {row['n']:>5} {row['wr']:>6.1f} "
          f"{row['is_pf']:>7.2f} {row['oos_sumr']:>8.1f} {row['oos_pf']:>8.2f}  {ok}")

# ── Top 10 Long / Top 10 Short ────────────────────────────────────────────────
for direction, label in [(+1, "LONG"), (-1, "SHORT")]:
    dir_strats = [s for s in ["Reclaim","Long","Bounce","Snap","Fill"] if True]
    if direction == +1:
        mask = best["strategy"].str.contains("Long|Reclaim|Bounce|Snap|Fill|Momentum_Long|Session_Long|Asia_Long|Oil_Hour_Long|NoFilter_Long|EMA20_Reclaim_NoFilter")
    else:
        mask = best["strategy"].str.contains("Short|Reject|Fade|NoFilter_Short|EMA20_Reject_NoFilter")
    subset = best[mask].sort_values("oos_sumr", ascending=False).head(10)
    print(f"\n\n  TOP 10 {label}:")
    print(f"  {'Strategy':<35} {'RR':>5} {'OOS_R':>8} {'OOS_PF':>8} {'IS_PF':>7}  OK")
    print("  " + "-"*70)
    for _, row in subset.iterrows():
        ok = "✓✓" if row["oos_sumr"]>0 and row["oos_pf"]>=1.20 and row["is_pf"]>=1.10 and row["oos_n"]>=20 else \
             "✓"  if row["oos_sumr"]>0 and row["oos_pf"]>=1.10 and row["oos_n"]>=15 else ""
        print(f"  {row['strategy']:<35} {row['rr']:>5.1f} {row['oos_sumr']:>8.1f} "
              f"{row['oos_pf']:>8.2f} {row['is_pf']:>7.2f}  {ok}")

print("\nSaved → usdcad_all_scan.csv")
print("Done.")
