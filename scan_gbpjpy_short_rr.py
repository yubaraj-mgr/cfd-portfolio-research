"""
GBPJPY Short — RR scan 1.0 to 6.0
Tests same signal logic as live EA across multiple reward:risk values.
IS: 2018-2022  |  OOS: 2023-2026

Signal (exact EA logic):
  - H4 bear trend: close < h4_ema50 AND h4_slope50 < 0
  - H1 12h-high false breakout: high > hh12 AND close < hh12 AND close < open
  - London hours: 8-15 GMT
  - Stop: max(high - close, 0.75 * atr14)
  - No max hold (same as live EA)
"""
import pandas as pd
import numpy as np
from pathlib import Path

CANDLES = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal"
               r"\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\ShortHunt_6")

RR_VALUES  = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0]
SPLIT_YEAR = 2023
SPREAD_PTS = 0.009    # GBPJPY spread in price units
COMM       = 7.0      # $7/lot
TICK_SIZE  = 0.001
TICK_VALUE = 0.69     # at USDJPY ~145


def read_csv(path):
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [c.strip("<>").lower().strip() for c in df.columns]
    if "time" in df.columns:
        df["dt"] = pd.to_datetime(df["date"] + " " + df["time"])
    else:
        df["dt"] = pd.to_datetime(df["date"])
    return df.set_index("dt").sort_index()


def ema(s, span):
    return s.ewm(span=span, adjust=False, min_periods=span).mean()


def atr14(df):
    pc = df["close"].shift(1)
    tr = pd.concat([(df["high"]-df["low"]).abs(),
                    (df["high"]-pc).abs(),
                    (df["low"]-pc).abs()], axis=1).max(axis=1)
    return tr.rolling(14, min_periods=14).mean()


print("Loading GBPJPY H1, H4...")
h1_raw = read_csv(CANDLES / "GBPJPY.a_H1.csv")
h4_raw = read_csv(CANDLES / "GBPJPY.a_H4.csv")

# ── build H1 indicators ────────────────────────────────────────────────────────
h1 = h1_raw.copy()
h1["atr14"] = atr14(h1)
h1["hh12"]  = h1["high"].shift(1).rolling(12, min_periods=12).max()
h1["hour"]  = h1.index.hour
h1["year"]  = h1.index.year

# ── build H4 indicators ────────────────────────────────────────────────────────
h4 = h4_raw.copy()
h4["ema50"]   = ema(h4["close"], 50)
h4["slope50"] = (h4["ema50"] - h4["ema50"].shift(10)) / h4["close"].replace(0, np.nan) * 100

# ── merge H4 → H1 (use last CLOSED H4 bar before each H1 bar) ─────────────────
h4_shifted = h4[["ema50", "slope50"]].copy()
h4_shifted.index = h4_shifted.index + pd.Timedelta(hours=4)  # bar closes 4h after open
h4_for_merge = h4_shifted.reset_index().rename(columns={"dt": "dt", "ema50": "h4_ema50", "slope50": "h4_slope50"})
h4_for_merge = h4_for_merge.rename(columns={"index": "dt"}) if "index" in h4_for_merge.columns else h4_for_merge

h1_reset = h1.reset_index()
merged = pd.merge_asof(
    h1_reset.sort_values("dt"),
    h4_for_merge.sort_values("dt"),
    on="dt",
    direction="backward"
).set_index("dt")
h1 = merged.sort_index()

print(f"H1 bars: {len(h1)}  ({h1.index[0].date()} → {h1.index[-1].date()})")
h4_ok = h1["h4_ema50"].notna().sum()
print(f"H4 data mapped to {h4_ok} H1 bars ({h4_ok/len(h1)*100:.1f}%)")

# ── signal (EA logic) ─────────────────────────────────────────────────────────
h4_bear   = h1["h4_ema50"].notna() & \
            (h1["close"] < h1["h4_ema50"]) & \
            (h1["h4_slope50"] < 0)
false_bo  = (h1["high"]  > h1["hh12"]) & \
            (h1["close"] < h1["hh12"]) & \
            (h1["close"] < h1["open"])
hour_ok   = h1["hour"].between(8, 15)

signal = h4_bear & false_bo & hour_ok

total_signals = signal.sum()
print(f"Total signals (all years): {total_signals}")

# ── per-year signal count ──────────────────────────────────────────────────────
print("\nSignals per year:")
for yr in sorted(h1["year"].unique()):
    n = signal[h1["year"] == yr].sum()
    print(f"  {yr}: {n}")

# ── simulate across RR values ─────────────────────────────────────────────────
def simulate(rr):
    trades = []
    for dt in h1.index[signal]:
        row = h1.loc[dt]
        sd  = max(float(row["high"]) - float(row["close"]), 0.75 * float(row["atr14"]))
        if sd <= 0 or np.isnan(sd):
            continue
        entry = float(row["close"])
        sl    = entry + sd
        tp    = entry - sd * rr

        future  = h1.loc[dt:].iloc[1:]
        r_gross = None; reason = "timeout"
        for fdt, fr in future.iterrows():
            hi = float(fr["high"]); lo = float(fr["low"])
            if hi >= sl: r_gross = -1.0; reason = "SL"; break
            if lo <= tp: r_gross = rr;   reason = "TP"; break
        if r_gross is None:
            continue
        cost_r  = (SPREAD_PTS / sd) + (COMM * TICK_SIZE / TICK_VALUE / sd)
        trades.append({
            "dt": dt, "year": dt.year,
            "r_gross": r_gross, "cost_r": cost_r,
            "r_net": r_gross - cost_r,
            "reason": reason, "rr": rr,
        })
    return trades


all_results = []
year_results = []

print(f"\nRunning RR scan...")
for rr in RR_VALUES:
    trades = simulate(rr)
    if len(trades) < 5:
        continue
    df = pd.DataFrame(trades)
    r  = df["r_net"]
    is_r  = r[df["year"] <  SPLIT_YEAR]
    oos_r = r[df["year"] >= SPLIT_YEAR]

    def pf(s):
        gp = float(s[s>0].sum()) if len(s[s>0]) else 0
        gl = float(abs(s[s<0].sum())) if len(s[s<0]) else 0.001
        return round(gp/gl, 2)

    all_results.append({
        "rr": rr,
        "n": len(r),
        "wr": round((r>0).mean()*100, 1),
        "sum_r": round(r.sum(), 1),
        "avg_r": round(r.mean(), 3),
        "pf": pf(r),
        "is_n": len(is_r),   "is_sumr": round(is_r.sum(), 1),   "is_pf": pf(is_r),
        "oos_n": len(oos_r), "oos_sumr": round(oos_r.sum(), 1), "oos_pf": pf(oos_r),
    })

    # year by year
    for yr in sorted(df["year"].unique()):
        yr_r = r[df["year"] == yr]
        year_results.append({
            "rr": rr, "year": yr,
            "n": len(yr_r),
            "wr": round((yr_r>0).mean()*100, 1),
            "sum_r": round(yr_r.sum(), 1),
            "pf": pf(yr_r),
        })


# ── print main table ──────────────────────────────────────────────────────────
print("\n\n" + "="*100)
print("  GBPJPY Short — All RR values — IS: 2018-2022 | OOS: 2023-2026")
print("="*100)
print(f"\n{'RR':>5} {'N':>6} {'WR%':>6} {'SumR':>8} {'AvgR':>7} {'PF':>5} "
      f"{'IS_N':>6} {'IS_R':>8} {'IS_PF':>7} {'OOS_N':>6} {'OOS_R':>8} {'OOS_PF':>7}  STATUS")
print("-"*100)
for row in all_results:
    ok = "✓✓ TRADE" if row["oos_sumr"]>0 and row["oos_pf"]>=1.20 and row["is_pf"]>=1.10 else \
         "✓  maybe" if row["oos_sumr"]>0 and row["oos_pf"]>=1.10 else \
         "✗  skip"
    print(f"{row['rr']:>5.1f} {row['n']:>6} {row['wr']:>6.1f} {row['sum_r']:>8.1f} "
          f"{row['avg_r']:>7.3f} {row['pf']:>5.2f} "
          f"{row['is_n']:>6} {row['is_sumr']:>8.1f} {row['is_pf']:>7.2f} "
          f"{row['oos_n']:>6} {row['oos_sumr']:>8.1f} {row['oos_pf']:>7.2f}  {ok}")


# ── print year-by-year for each RR ───────────────────────────────────────────
print("\n\n── YEAR-BY-YEAR PER RR ──────────────────────────────────────────────────────")
yr_df = pd.DataFrame(year_results)
for rr in RR_VALUES:
    sub = yr_df[yr_df["rr"] == rr]
    if sub.empty:
        continue
    total_r = sub["sum_r"].sum()
    print(f"\n  RR={rr:.1f}  (Total SumR={total_r:+.1f}R)")
    print(f"  {'Year':>6} {'N':>5} {'WR%':>6} {'SumR':>8} {'PF':>5}")
    for _, r in sub.iterrows():
        flag = " ← OOS" if r["year"] >= SPLIT_YEAR else ""
        print(f"  {int(r['year']):>6} {int(r['n']):>5} {r['wr']:>6.1f} {r['sum_r']:>8.1f} {r['pf']:>5.2f}{flag}")


# ── save ──────────────────────────────────────────────────────────────────────
out = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\gbpjpy_short_rr_scan.csv")
pd.DataFrame(all_results).to_csv(out, index=False)
print(f"\n\nSaved: {out}")
print("\nDone.")
