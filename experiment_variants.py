"""
Portfolio-level A/B test of two validated tweaks, measured through the REAL engine.

Imports portfolio_backtest_full (monolith strategy logic UNTOUCHED; __main__ guarded
so importing does not run it) and reuses its sim / apply_costs / portfolio_equity /
compute_stats so the numbers are directly comparable to portfolio_report.txt.

Scenarios:
  BASELINE  current live book (no USTEC, gold EMA20 reclaim @ RR7)
  A         higher-RR gold: XAUUSD EMA20 reclaim RR 7 -> 10 (validated: train avgR rises with RR)
  B         small re-added USTEC: D1EMA50-hours reclaim (RR6) + NR7_Short (RR7), small risk each
  C         A + B together

Everything else identical. We report N, PF, SumR(net), AvgR, MaxDD%, final $, CAGR.
"""
import copy
import pandas as pd
import portfolio_backtest_full as pbf

BASE_CAP = 3000
USTEC_SMALL_RISK = 0.10   # "small" sizing for the thin-but-real USTEC edge


# ── reusable non-XAU / non-USTEC book (exactly main()'s other modules) ──────────
def build_other():
    t = []
    t += pbf.audjpy_long(allow_overlap=True, use_filter=False)
    t += pbf.audjpy_short(allow_overlap=True, use_filter=False)
    t += pbf.gbpjpy_long(allow_overlap=True, use_filter=False)
    # gbpjpy_short intentionally disabled (regime failure) — matches main()
    t += pbf.usdjpy_long(allow_overlap=True, use_filter=False)
    t += pbf.usdjpy_short(allow_overlap=True, use_filter=False)
    t += pbf.build_btc_trades(allow_overlap=True)
    t += pbf.build_us500_trades()
    t += pbf.eurusd_failed_nr7_short()
    t += pbf.eurusd_mr_dipfade_long()
    t += pbf.usdjpy_mr_dipfade_long()
    t += pbf.usdchf_mr_stretch_short()
    return t


# ── XAUUSD with a tunable EMA20-reclaim RR (M1 InsideBreakout fixed at RR7) ──────
def build_xau(ema20_rr):
    sym = "XAUUSD.a"
    h  = pbf.prep_h1(sym)
    d  = pbf.prep_d1(sym)
    h4 = pbf.prep_h4(sym)
    h  = pbf.merge_d1_to_h1(h, d)
    if h4 is not None:
        h = pbf.merge_h4_to_h1(h, h4)
    out = []
    bull_d1  = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    inside   = h["d1_is_inside"].fillna(False).astype(bool)
    breakout = (h["high"] > h["hh12"]) & (h["close"] > h["hh12"])
    out += pbf.sim(h, bull_d1 & inside & breakout, +1,
                   lambda r: max(float(r["close"]) - float(r["ll12"]), float(r["atr14"])),
                   7.0, 0, sym, "XAUUSD_InsideBreakout", allow_overlap=True)
    reclaim = (h["low"] <= h["ema20"]) & (h["close"] > h["ema20"]) & (h["close"] > h["open"])
    out += pbf.sim(h, bull_d1 & reclaim, +1,
                   lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                   float(ema20_rr), 0, sym, "XAUUSD_EMA20_Reclaim", allow_overlap=True)
    return out


# ── extra VALIDATED gold long edges (EMA50 reclaim RR8, NR7 breakout long RR6) ──
# scan definitions (D1 EMA200 bull, no slope filter) — both survived all 3 blocks.
# Note: these are still GOLD LONGS → add gold beta/concentration, not true diversification.
def build_xau_extra():
    sym = "XAUUSD.a"
    h = pbf.prep_h1(sym)
    d = pbf.prep_d1(sym)
    h = pbf.merge_d1_to_h1(h, d)
    h["ema50_h1"] = h["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    dc = d.copy()
    dc["d1_range"] = dc["high"] - dc["low"]
    dc["nr7"] = dc["d1_range"] == dc["d1_range"].rolling(7).min()
    dc["date_"] = dc["dt"].dt.date if "dt" in dc.columns else dc.index.date
    lk = dc.set_index("date_")["nr7"]
    lk.index = [(pd.Timestamp(x) + pd.Timedelta(days=1)).date() for x in lk.index]
    fidx = pd.date_range(pd.Timestamp(min(lk.index)), pd.Timestamp(max(lk.index)), freq="D")
    lk = lk.reindex([z.date() for z in fidx]).ffill()
    h["prev_nr7"] = h["date_"].map(lk).fillna(False).astype(bool)
    out = []
    bull = (h["d1_close"] > h["d1_ema200"])
    sig = bull & (h["low"] <= h["ema50_h1"]) & (h["close"] > h["ema50_h1"]) & (h["close"] > h["open"])
    out += pbf.sim(h, sig, +1, lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                   8.0, 0, sym, "XAUUSD_EMA50_Reclaim", allow_overlap=True)
    sig = h["prev_nr7"] & (h["high"] > h["d1_high"]) & (h["close"] > h["open"])
    out += pbf.sim(h, sig, +1, lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                   6.0, 0, sym, "XAUUSD_NR7_Long", allow_overlap=True)
    return out


# ── small re-added USTEC: cleaner D1EMA50-hours reclaim + validated NR7_Short ────
def build_ustec_small():
    sym = "USTEC.a"
    h = pbf.prep_h1(sym)
    d = pbf.prep_d1(sym)
    h = pbf.merge_d1_to_h1(h, d)
    h["hour"] = pd.to_datetime(h["dt"]).dt.hour
    out = []
    # D1EMA50-hours reclaim long (RR6) — the cleaner M1 variant (8/9 yrs green in validation)
    sig = (h["d1_close"] > h["d1_ema50"]) & (h["low"] <= h["ema20"]) & \
          (h["close"] > h["ema20"]) & (h["close"] > h["open"]) & h["hour"].between(8, 18)
    out += pbf.sim(h, sig, +1, lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                   6.0, 0, sym, "USTEC_D1EMA50_Hrs", allow_overlap=True)
    # NR7_Short (RR7) — reuse the monolith's exact module, validated best USTEC edge
    out += [t for t in pbf.build_ustec_trades() if t["module"] == "USTEC_NR7_Short"]
    return out


def risk_map(with_ustec=False, with_xau_extra=False):
    m = dict(pbf.MODULE_RISK_PCT)
    if with_ustec:
        m["USTEC_D1EMA50_Hrs"] = USTEC_SMALL_RISK
        m["USTEC_NR7_Short"]   = USTEC_SMALL_RISK
    if with_xau_extra:
        m["XAUUSD_EMA50_Reclaim"] = 0.10
        m["XAUUSD_NR7_Long"]      = 0.15
    return m


def evaluate(trades, rmap):
    tr = pbf.apply_costs(copy.deepcopy(trades))     # deepcopy: don't mutate shared dicts
    df = pd.DataFrame(tr)
    df["entry_dt"] = pd.to_datetime(df["entry_dt"])
    df["exit_dt"]  = pd.to_datetime(df["exit_dt"])
    df["risk_pct"] = df["module"].map(rmap).fillna(1.0)
    eq = pbf.portfolio_equity(df, BASE_CAP, 1.0)
    st = pbf.compute_stats(df, eq, BASE_CAP)
    # XAUUSD-only and USTEC-only sub-PF for context
    def sub_sumr(symbol):
        s = df[df.symbol == symbol]["r_net"].dropna()
        return round(float(s.sum()), 1), len(s)
    st["xau_sumr"], st["xau_n"] = sub_sumr("XAUUSD.a")
    st["ustec_sumr"], st["ustec_n"] = sub_sumr("USTEC.a")
    return st


print("Building books (this loads all assets; ~1-2 min)...", flush=True)
other = build_other()
xau7  = build_xau(7)
xau10 = build_xau(10)
xaux  = build_xau_extra()
ustec = build_ustec_small()
print(f"  other={len(other)}  xau@RR7={len(xau7)}  xau@RR10={len(xau10)}  "
      f"xau_extra={len(xaux)}  ustec_small={len(ustec)}", flush=True)

scenarios = {
    "BASELINE (live: no USTEC, gold RR7)":   (other + xau7,                  risk_map(False)),
    "A  gold EMA20 RR7->10":                 (other + xau10,                 risk_map(False)),
    "B  + small USTEC (0.10% ea)":           (other + xau7 + ustec,          risk_map(True)),
    "C  A + B (RR10 gold + USTEC)":          (other + xau10 + ustec,         risk_map(True)),
    "MAX  C + gold EMA50recl + NR7long":     (other + xau10 + xaux + ustec,  risk_map(True, True)),
}

rows = []
for name, (trades, rmap) in scenarios.items():
    st = evaluate(trades, rmap)
    st["scenario"] = name
    rows.append(st)
    print(f"  done: {name}", flush=True)

print("\n" + "=" * 104)
print("  PORTFOLIO A/B TEST  —  $3,000 base, per-module fixed risk, full engine (2018-2026)")
print("=" * 104)
print(f"{'Scenario':<36}{'N':>6}{'PF':>6}{'SumR':>8}{'AvgR':>7}{'MaxDD%':>8}"
      f"{'Final$':>16}{'CAGR%':>8}   {'XAU SumR':>9}{'USTEC SumR':>11}")
print("-" * 104)
base = rows[0]
for st in rows:
    final = st["final_equity"]
    finals = f"{final:,.0f}" if final > 0 else "BLOWN"
    print(f"{st['scenario']:<36}{st['trades']:>6}{st['profit_factor']:>6.2f}"
          f"{st['sum_r']:>8.0f}{st['avg_r']:>7.3f}{st['max_dd_pct']:>8.1f}"
          f"{finals:>16}{st['cagr_pct']:>8.1f}   {st['xau_sumr']:>9.0f}{st['ustec_sumr']:>11.0f}")

print("\n── change vs BASELINE ──")
for st in rows[1:]:
    dpf  = st["profit_factor"] - base["profit_factor"]
    dsr  = st["sum_r"] - base["sum_r"]
    ddd  = st["max_dd_pct"] - base["max_dd_pct"]   # less negative = better
    print(f"  {st['scenario']:<34} ΔPF {dpf:+.2f}   ΔSumR {dsr:+.0f}R   "
          f"ΔMaxDD {ddd:+.1f}pp ({'better' if ddd > 0 else 'worse'})")

out = "experiment_variants_results.csv"
pd.DataFrame(rows).to_csv(out, index=False)
print(f"\nSaved: {out}")
