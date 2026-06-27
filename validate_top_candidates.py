"""
Forward-holdout VALIDATION of the top XAUUSD + USTEC brute-force candidates.

Reuses the EXACT data build + simulator + cost model from scan_xauusd_all.py /
scan_ustec_all.py (apples-to-apples with what ranked), but replaces the loose
2-way IS/OOS split with the strict guardrail test used in scan_all_assets.py:

  train   : 2018-2022   (used to pick)
  test    : 2023-2024   (used to confirm)
  forward : 2025-2026   HOLDOUT — never used for ranking, the real test

SURVIVOR  = avgR > 0 in ALL THREE blocks, with enough trades per block.
Plus a walk-forward sanity check: how many individual years are positive.

Only the strategies that already topped each asset's board are re-tested here,
across a small RR neighbourhood, to answer:
  - which top candidates actually survive the untouched 2025-26 holdout?
  - is XAUUSD EMA20-reclaim RR10 real, or just the 2024-25 gold rally?
  - are the high-PF recency-suspect ones (e.g. USTEC InsideDay RR10) frauds?
"""
import pandas as pd
import numpy as np
from pathlib import Path

CANDLES = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal"
               r"\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018")

# price-unit spread cost, identical to the per-asset scan scripts
COST_PTS = {"XAUUSD.a": 0.09, "USTEC.a": 0.97}

TRAIN_END = 2022      # train  <= 2022
TEST_END  = 2024      # test    2023-2024 ; forward >= 2025
MIN_TR, MIN_TE, MIN_FW = 30, 15, 8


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
    tr = pd.concat([(df["high"] - df["low"]).abs(),
                    (df["high"] - pc).abs(),
                    (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(period, min_periods=period).mean()


def build(symbol):
    h1 = read_csv(CANDLES / f"{symbol}_H1.csv")
    h4 = read_csv(CANDLES / f"{symbol}_H4.csv")
    d1 = read_csv(CANDLES / f"{symbol}_Daily.csv")

    h1["atr"] = calc_atr(h1)
    for p in [20, 50, 100, 200]:
        h1[f"ema{p}"] = ema_s(h1["close"], p)
    h1["hour"] = h1.index.hour
    h1["year"] = h1.index.year
    h1["date_"] = h1.index.date

    d1["d1_range"] = d1["high"] - d1["low"]
    d1["nr7"] = d1["d1_range"] == d1["d1_range"].rolling(7).min()
    d1["inside"] = (d1["high"] < d1["high"].shift(1)) & (d1["low"] > d1["low"].shift(1))
    for p in [50, 200]:
        d1[f"ema{p}"] = ema_s(d1["close"], p)
    d1["date_"] = d1.index.date

    def map_d1(col, shift=1):
        tmp = d1.copy()
        tmp["val"] = d1[col].shift(shift)
        lk = tmp.set_index("date_")["val"]
        lk.index = pd.to_datetime(lk.index.astype(str))
        lk2 = lk.reindex(pd.date_range(lk.index.min(), lk.index.max(), freq="D")).ffill()
        lk2.index = lk2.index.date
        return pd.Series(h1["date_"].map(lk2).values, index=h1.index)

    h1["prev_nr7"]    = map_d1("nr7").fillna(False).astype(bool)
    h1["prev_inside"] = map_d1("inside").fillna(False).astype(bool)
    h1["d1_high"]   = map_d1("high")
    h1["d1_low"]    = map_d1("low")
    h1["d1_high2"]  = map_d1("high", shift=2)
    h1["d1_low2"]   = map_d1("low",  shift=2)
    h1["d1_ema50"]  = map_d1("ema50")
    h1["d1_ema200"] = map_d1("ema200")

    h4["ema50"] = ema_s(h4["close"], 50)
    h4["slope50"] = (h4["ema50"] - h4["ema50"].shift(10)) / h4["close"].replace(0, np.nan) * 100
    hs = h4[["ema50", "slope50"]].copy()
    hs.index = hs.index + pd.Timedelta(hours=4)
    hm = hs.reset_index()
    hm.columns = ["dt", "h4_ema50", "h4_slope50"]
    h1 = pd.merge_asof(h1.reset_index().sort_values("dt"), hm.sort_values("dt"),
                       on="dt", direction="backward").set_index("dt").sort_index()
    return h1


def sim(h1, sig, direction, stop_fn, rr, spread):
    out = []
    for dt in h1.index[sig]:
        row = h1.loc[dt]
        sd = stop_fn(row)
        if sd <= 0 or np.isnan(sd) or np.isinf(sd):
            continue
        entry = float(row["close"])
        sl = entry - sd if direction == 1 else entry + sd
        tp = entry + sd * rr if direction == 1 else entry - sd * rr
        r = None
        for _, fr in h1.loc[dt:].iloc[1:301].iterrows():
            hi, lo = float(fr["high"]), float(fr["low"])
            if direction == 1:
                if lo <= sl: r = -1.0; break
                if hi >= tp: r = rr;   break
            else:
                if hi >= sl: r = -1.0; break
                if lo <= tp: r = rr;   break
        if r is None:
            continue
        out.append({"r": r - spread / sd, "year": dt.year})
    return pd.DataFrame(out)


def pf(s):
    gp = float(s[s > 0].sum())
    gl = float(abs(s[s < 0].sum())) or 0.001
    return round(gp / gl, 2)


def evaluate(h1, name, sig, direction, stop_fn, rr, spread):
    t = sim(h1, sig, direction, stop_fn, rr, spread)
    if len(t) < (MIN_TR + MIN_TE + MIN_FW):
        return None
    r = t["r"]
    tr = t[t.year <= TRAIN_END]["r"]
    te = t[(t.year > TRAIN_END) & (t.year <= TEST_END)]["r"]
    fw = t[t.year > TEST_END]["r"]
    if len(tr) < MIN_TR or len(te) < MIN_TE or len(fw) < MIN_FW:
        return None
    yearly = t.groupby("year")["r"].sum()
    pos_yrs = int((yearly > 0).sum())
    surv = (tr.mean() > 0) and (te.mean() > 0) and (fw.mean() > 0)
    return {
        "strategy": name, "rr": rr, "n": len(r),
        "full_pf": pf(r), "wr": round((r > 0).mean() * 100, 1),
        "tr_n": len(tr), "tr_avgR": round(tr.mean(), 3), "tr_pf": pf(tr),
        "te_n": len(te), "te_avgR": round(te.mean(), 3), "te_pf": pf(te),
        "fw_n": len(fw), "fw_avgR": round(fw.mean(), 3), "fw_pf": pf(fw),
        "pos_yrs": pos_yrs, "tot_yrs": len(yearly),
        "SURV": "YES" if surv else "no",
    }


# ── stop functions (identical to the scans) ─────────────────────────────────
def atr_stop(r): return max(1.25 * float(r["atr"]), 1e-6)


# ── candidate signal builders (verbatim from the per-asset scans) ───────────
def s_ema_reclaim_long(h, p):
    return (h["close"] > h["d1_ema200"]) & (h["low"] <= h[f"ema{p}"]) & \
           (h["close"] > h[f"ema{p}"]) & (h["close"] > h["open"])

def s_insideday_long(h):
    return h["prev_inside"] & (h["high"] > h["d1_high2"]) & (h["close"] > h["open"])

def s_h4bull_ema20(h):
    return h["h4_ema50"].notna() & (h["close"] > h["h4_ema50"]) & (h["h4_slope50"] > 0) & \
           (h["low"] <= h["ema20"]) & (h["close"] > h["ema20"]) & (h["close"] > h["open"])

def s_nr7_breakout_long(h):
    return h["prev_nr7"] & (h["high"] > h["d1_high"]) & (h["close"] > h["open"])

def s_nr7_breakout_short(h):
    return h["prev_nr7"] & (h["low"] < h["d1_low"]) & (h["close"] < h["open"])

def s_d1ema50_ema20_hours(h):
    return (h["close"] > h["d1_ema50"]) & (h["low"] <= h["ema20"]) & \
           (h["close"] > h["ema20"]) & (h["close"] > h["open"]) & h["hour"].between(8, 18)


# (name, build_sig, direction, stop, [rr list])
CANDIDATES = {
    "XAUUSD.a": [
        ("EMA20_Reclaim_Long*",  lambda h: s_ema_reclaim_long(h, 20),  1, atr_stop, [6, 7, 8, 10]),
        ("EMA50_Reclaim_Long",   lambda h: s_ema_reclaim_long(h, 50),  1, atr_stop, [7, 8, 10]),
        ("InsideDay_Long*",      s_insideday_long,                     1, atr_stop, [5, 6, 7]),
        ("H4Bull_EMA20_Reclaim", s_h4bull_ema20,                       1, atr_stop, [7, 8, 10]),
        ("NR7_Breakout_Long",    s_nr7_breakout_long,                  1, atr_stop, [6, 7]),
    ],
    "USTEC.a": [
        ("EMA20_Reclaim_Long*",       lambda h: s_ema_reclaim_long(h, 20), 1, atr_stop, [5, 6, 7, 8]),
        ("NR7_Breakout_Short*",       s_nr7_breakout_short,               -1, atr_stop, [5, 6, 7]),
        ("D1EMA50_EMA20_Reclaim_Hrs", s_d1ema50_ema20_hours,               1, atr_stop, [5, 6, 7]),
        ("H4Bull_EMA20_Reclaim",      s_h4bull_ema20,                      1, atr_stop, [5, 6]),
        ("InsideDay_Long(recency?)",  s_insideday_long,                    1, atr_stop, [8, 10]),
    ],
}

HEAD = (f"{'Strategy':<26}{'RR':>4}{'N':>6}{'PF':>5}{'WR':>5}   "
        f"{'train avgR/PF':>15}   {'test avgR/PF':>15}   {'FWD avgR/PF':>15}  "
        f"{'+yrs':>5}  SURV")

rows_all = []
for sym, cands in CANDIDATES.items():
    h1 = build(sym)
    spread = COST_PTS[sym]
    print(f"\n{'='*120}\n  {sym}  —  forward-holdout validation "
          f"(train<=2022 / test 23-24 / FWD 25-26)   spread={spread} px,  bars={len(h1)}\n{'='*120}")
    print(HEAD)
    print("-" * 120)
    res = []
    for name, bsig, direction, stop_fn, rrs in cands:
        sig = bsig(h1)
        for rr in rrs:
            row = evaluate(h1, name, sig, direction, stop_fn, float(rr), spread)
            if row:
                row["symbol"] = sym
                res.append(row)
    # keep candidate display order; within a strategy sort by rr
    for row in res:
        print(f"{row['strategy']:<26}{row['rr']:>4.0f}{row['n']:>6}{row['full_pf']:>5.2f}{row['wr']:>5.1f}   "
              f"{row['tr_avgR']:>+7.3f}/{row['tr_pf']:<6.2f}   "
              f"{row['te_avgR']:>+7.3f}/{row['te_pf']:<6.2f}   "
              f"{row['fw_avgR']:>+7.3f}/{row['fw_pf']:<6.2f}  "
              f"{row['pos_yrs']:>2}/{row['tot_yrs']:<2}  {row['SURV']}")
    rows_all.extend(res)

df = pd.DataFrame(rows_all)
out = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\validate_top_candidates.csv")
df.to_csv(out, index=False)

surv = df[df.SURV == "YES"]
print(f"\n{'='*120}")
print(f"SURVIVORS (positive in train AND test AND 2025-26 forward holdout): {len(surv)} of {len(df)} configs tested")
print(f"{'='*120}")
for sym in CANDIDATES:
    g = surv[surv.symbol == sym].sort_values("fw_avgR", ascending=False)
    print(f"\n{sym}:")
    if len(g) == 0:
        print("  — none survived all three blocks —")
    for _, r in g.iterrows():
        print(f"  {r['strategy']:<26} RR{r['rr']:.0f}  fwd avgR {r['fw_avgR']:+.3f} (PF {r['fw_pf']:.2f}, "
              f"n{r['fw_n']})  | {r['pos_yrs']}/{r['tot_yrs']} yrs green")
print(f"\n(* = a strategy currently/previously in the live portfolio)")
print(f"Saved: {out}")
