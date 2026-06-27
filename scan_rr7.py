"""
Scan EURUSD across ALL RR values: 1.5, 2, 3, 4, 5, 6, 7, 8, 10
Tests every strategy family used in the live portfolio.
Splits 2018-2022 in-sample, 2023-2026 out-of-sample.
"""
import pandas as pd
import numpy as np
from pathlib import Path

MT5_FILES = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files")
CANDLES   = MT5_FILES / "CandleExports_2018"

SYMBOLS = {
    "EURUSD.a": {
        "h1":          CANDLES / "EURUSD.a_H1.csv",
        "d1":          CANDLES / "EURUSD.a_Daily.csv",
        "spread_pts":  0.00003,   # 0.3 pip in price units (1 pip = 0.0001)
        "comm_per_lot": 7.0,
        "tick_size":   0.00001,
        "tick_value":  1.0,
    }
}

RR_VALUES  = [1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 10.0]
ATR_PERIOD = 14
SPLIT_YEAR = 2023


# ── helpers ──────────────────────────────────────────────────────────────────
def read_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [c.strip("<>").lower().strip() for c in df.columns]
    if "time" in df.columns:
        df["dt"] = pd.to_datetime(df["date"] + " " + df["time"])
    else:
        df["dt"] = pd.to_datetime(df["date"])
    return df.set_index("dt").sort_index()


def build_h1(h1_raw: pd.DataFrame, d1_raw: pd.DataFrame) -> pd.DataFrame:
    h1 = h1_raw.copy()
    # H1 ATR
    tr = pd.concat([
        h1["high"] - h1["low"],
        (h1["high"] - h1["close"].shift(1)).abs(),
        (h1["low"]  - h1["close"].shift(1)).abs(),
    ], axis=1).max(axis=1)
    h1["atr"] = tr.ewm(span=ATR_PERIOD, adjust=False).mean()
    # H1 EMAs
    for p in [20, 50, 100]:
        h1[f"ema{p}"] = h1["close"].ewm(span=p, adjust=False).mean()
    # ATR rank
    h1["atr_pct"]  = h1["atr"] / h1["close"]
    h1["atr_rank"] = h1["atr_pct"].rolling(200).rank(pct=True)
    # rolling range
    h1["rng_high_12"] = h1["high"].shift(1).rolling(12).max()
    h1["rng_low_12"]  = h1["low"].shift(1).rolling(12).min()

    # D1 indicators
    d1 = d1_raw.copy()
    for p in [50, 200]:
        d1[f"d1_ema{p}"] = d1["close"].ewm(span=p, adjust=False).mean()
    d1["d1_range"] = d1["high"] - d1["low"]
    d1["nr7"]      = d1["d1_range"] == d1["d1_range"].rolling(7).min()
    d1["inside"]   = (d1["high"] < d1["high"].shift(1)) & (d1["low"] > d1["low"].shift(1))

    # map D1 → H1 (previous day values)
    def map_d1(series, shift=1):
        s = series.shift(shift)
        s.index = s.index.date
        s = s.reindex(pd.date_range(pd.Timestamp(min(s.index)), pd.Timestamp(max(s.index)), freq="D")).ffill()
        return pd.to_datetime(h1.index.date).map(s)

    h1["d1_ema200"]    = map_d1(d1["d1_ema200"])
    h1["d1_ema50"]     = map_d1(d1["d1_ema50"])
    h1["prev_nr7"]     = map_d1(d1["nr7"]).fillna(False).astype(bool)
    h1["prev_inside"]  = map_d1(d1["inside"]).fillna(False).astype(bool)
    h1["prev1_high"]   = map_d1(d1["high"])
    h1["prev1_low"]    = map_d1(d1["low"])
    h1["prev2_high"]   = map_d1(d1["high"], shift=2)
    h1["prev2_low"]    = map_d1(d1["low"],  shift=2)

    return h1


def sim(h1: pd.DataFrame, signals: pd.Series, direction: int,
        stop_fn, rr: float, label: str, cfg: dict) -> list[dict]:
    sp  = cfg["spread_pts"]
    com = cfg["comm_per_lot"]
    ts  = cfg["tick_size"]
    tv  = cfg["tick_value"]
    trades = []
    for dt in h1.index[signals]:
        row = h1.loc[dt]
        sd  = stop_fn(row)
        if sd <= 0 or np.isnan(sd):
            continue
        entry = row["close"]
        sl = entry - sd if direction == 1 else entry + sd
        tp = entry + sd * rr if direction == 1 else entry - sd * rr

        future   = h1.loc[dt:].iloc[1:201]
        r_gross  = None
        exit_dt  = None
        reason   = "timeout"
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
            "entry_dt": dt, "exit_dt": exit_dt,
            "r_gross": r_gross, "cost_r": cost_r,
            "r_net": r_gross - cost_r,
            "reason": reason, "year": dt.year,
        })
    return trades


def stats(trades: list, label: str, rr: float) -> dict | None:
    if len(trades) < 10:
        return None
    df = pd.DataFrame(trades)
    r  = df["r_net"]
    wins = r[r > 0]; loss = r[r < 0]
    gp = float(wins.sum()) if len(wins) else 0.0
    gl = float(abs(loss.sum())) if len(loss) else 0.001
    cum = r.cumsum(); dd = float((cum - cum.cummax()).min())

    is_r  = r[df["year"] <  SPLIT_YEAR]
    oos_r = r[df["year"] >= SPLIT_YEAR]
    is_gp  = float(is_r[is_r>0].sum())   if len(is_r)  else 0
    is_gl  = float(abs(is_r[is_r<0].sum())) if len(is_r)  else 0.001
    oos_gp = float(oos_r[oos_r>0].sum()) if len(oos_r) else 0
    oos_gl = float(abs(oos_r[oos_r<0].sum())) if len(oos_r) else 0.001

    return {
        "strategy": label, "rr": rr,
        "n":  len(r), "wr": round((r>0).mean()*100,1),
        "avg_r": round(r.mean(),3), "sum_r": round(r.sum(),1),
        "pf":  round(gp/gl,2), "max_dd_r": round(dd,1),
        "is_n":   len(is_r),  "is_sumr":  round(is_r.sum(),1),
        "is_pf":  round(is_gp/is_gl,2),
        "oos_n":  len(oos_r), "oos_sumr": round(oos_r.sum(),1),
        "oos_pf": round(oos_gp/oos_gl,2),
    }


# ── run ───────────────────────────────────────────────────────────────────────
all_results = []

for sym, cfg in SYMBOLS.items():
    print(f"\nLoading {sym}...")
    h1_raw = read_csv(cfg["h1"])
    d1_raw = read_csv(cfg["d1"])
    h1     = build_h1(h1_raw, d1_raw)
    print(f"  H1 bars: {len(h1)}  ({h1.index[0].date()} → {h1.index[-1].date()})")

    for RR in RR_VALUES:
        print(f"  RR={RR:.1f} ...", end=" ", flush=True)

        def atr_stop(row):  return max(1.25 * row["atr"], 1e-9)
        def rng_stop_l(row): return max(row["close"] - row["rng_low_12"],  row["atr"])
        def rng_stop_s(row): return max(row["rng_high_12"] - row["close"], row["atr"])

        strategies = []

        # EMA reclaim long
        for p in [20, 50, 100]:
            sig = (h1["close"] > h1["d1_ema200"]) & \
                  (h1["low"]  <= h1[f"ema{p}"]) & \
                  (h1["close"] > h1[f"ema{p}"]) & \
                  (h1["close"] > h1["open"])
            strategies.append((sig, +1, atr_stop, f"EMA{p}_Reclaim_Long"))

        # EMA reject short
        for p in [20, 50, 100]:
            sig = (h1["close"] < h1["d1_ema200"]) & \
                  (h1["high"]  >= h1[f"ema{p}"]) & \
                  (h1["close"]  < h1[f"ema{p}"]) & \
                  (h1["close"]  < h1["open"])
            strategies.append((sig, -1, atr_stop, f"EMA{p}_Reject_Short"))

        # PDL sweep long
        sig = (h1["close"] > h1["d1_ema200"]) & \
              (h1["low"]   < h1["prev1_low"]) & \
              (h1["close"] > h1["prev1_low"]) & \
              (h1["close"] > h1["open"])
        strategies.append((sig, +1, atr_stop, "PDL_Sweep_Long"))

        # PDH sweep short
        sig = (h1["close"] < h1["d1_ema200"]) & \
              (h1["high"]  > h1["prev1_high"]) & \
              (h1["close"] < h1["prev1_high"]) & \
              (h1["close"] < h1["open"])
        strategies.append((sig, -1, atr_stop, "PDH_Sweep_Short"))

        # Inside day breakout long/short
        sig = h1["prev_inside"] & (h1["high"] > h1["prev2_high"]) & (h1["close"] > h1["open"])
        strategies.append((sig, +1, atr_stop, "InsideDay_Long"))
        sig = h1["prev_inside"] & (h1["low"] < h1["prev2_low"]) & (h1["close"] < h1["open"])
        strategies.append((sig, -1, atr_stop, "InsideDay_Short"))

        # NR7 breakout long/short
        sig = h1["prev_nr7"] & (h1["high"] > h1["prev1_high"]) & (h1["close"] > h1["open"])
        strategies.append((sig, +1, atr_stop, "NR7_Long"))
        sig = h1["prev_nr7"] & (h1["low"] < h1["prev1_low"]) & (h1["close"] < h1["open"])
        strategies.append((sig, -1, atr_stop, "NR7_Short"))

        # Low-vol range breakout long/short
        sig = (h1["close"] > h1["d1_ema200"]) & (h1["atr_rank"] < 0.20) & \
              (h1["high"] > h1["rng_high_12"]) & (h1["close"] > h1["rng_high_12"])
        strategies.append((sig, +1, rng_stop_l, "LowVol_Range_Long"))
        sig = (h1["close"] < h1["d1_ema200"]) & (h1["atr_rank"] < 0.20) & \
              (h1["low"] < h1["rng_low_12"]) & (h1["close"] < h1["rng_low_12"])
        strategies.append((sig, -1, rng_stop_s, "LowVol_Range_Short"))

        count = 0
        for sig, direction, stop_fn, label in strategies:
            t = sim(h1, sig, direction, stop_fn, RR, label, cfg)
            s = stats(t, label, RR)
            if s:
                all_results.append(s)
                count += 1
        print(f"{count} strategies tested")


# ── summary table: best RR per strategy ──────────────────────────────────────
df = pd.DataFrame(all_results)

print("\n\n" + "="*110)
print("  EURUSD — ALL RR VALUES — ranked by OOS SumR")
print("="*110)
print(f"\n{'Strategy':<30} {'RR':>5} {'N':>5} {'WR%':>6} {'SumR':>8} {'PF':>5} "
      f"{'MaxDD':>7} {'IS_R':>8} {'IS_PF':>6} {'OOS_N':>6} {'OOS_R':>8} {'OOS_PF':>7} {'OK'}")
print("-"*110)

df_sorted = df.sort_values("oos_sumr", ascending=False)
for _, row in df_sorted.head(30).iterrows():
    ok = "✓" if row["oos_sumr"] > 0 and row["oos_pf"] >= 1.20 and row["oos_n"] >= 30 else ""
    print(f"{row['strategy']:<30} {row['rr']:>5.1f} {row['n']:>5} {row['wr']:>6.1f} "
          f"{row['sum_r']:>8.1f} {row['pf']:>5.2f} {row['max_dd_r']:>7.1f} "
          f"{row['is_sumr']:>8.1f} {row['is_pf']:>6.2f} "
          f"{row['oos_n']:>6} {row['oos_sumr']:>8.1f} {row['oos_pf']:>7.2f}  {ok}")

# best RR per strategy
print("\n\n" + "="*80)
print("  BEST RR PER STRATEGY (by OOS SumR)")
print("="*80)
best = df.loc[df.groupby("strategy")["oos_sumr"].idxmax()].sort_values("oos_sumr", ascending=False)
print(f"\n{'Strategy':<30} {'Best_RR':>8} {'OOS_R':>8} {'OOS_PF':>8} {'IS_R':>8} {'IS_PF':>8}")
print("-"*75)
for _, row in best.iterrows():
    ok = " ✓" if row["oos_sumr"] > 0 and row["oos_pf"] >= 1.20 else ""
    print(f"{row['strategy']:<30} {row['rr']:>8.1f} {row['oos_sumr']:>8.1f} "
          f"{row['oos_pf']:>8.2f} {row['is_sumr']:>8.1f} {row['is_pf']:>8.2f}{ok}")

out = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\eurusd_allrr_scan.csv")
df_sorted.to_csv(out, index=False)
print(f"\nFull results saved: {out}")
