"""
FULL INSTITUTIONAL BACKTEST REPORT — capital $20,000, the LIVE book at RISK_SCALE=1.0.

Covers literally everything from the saved trade list (portfolio_trades.csv), so it
never needs the 6-min backtest to regenerate — just re-run this (seconds) or glance at
the saved files. Outputs to reports/full_backtest_20k/:
  REPORT.md                      full institutional narrative ($20K, all metrics)
  per_year.csv                   every year: N, win%, SumR, PF, $P&L, cumR, MaxDD_R
  monthly_R.csv / monthly_USD.csv  every month (R and $)
  per_strategy.csv               each module: N, win%, avgR, SumR, PF, MaxDD_R, R2, Kratio, $
  strategy_by_year_R.csv         module x year SumR matrix (regime grid)
  regime_survival.csv            per-strategy: SumR in each named regime + robustness flags
                                 (-> filter for strategies that did NOT collapse in any regime)

LEVERAGE NOTE: the R-engine does NOT model margin/leverage — capital only scales $,
1:30 vs 1:500 changes nothing in the math. A margin-feasibility check is included to
say whether 1:30 would actually bind on $20K (the only place leverage matters).
Pure read-and-summarise; touches no live logic.
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import portfolio_report_auto as A
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT
from src.research.psr import psr

CAP = 20000.0
LEVERAGE = 30
OUTD = ROOT / "reports" / "full_backtest_20k"; OUTD.mkdir(parents=True, exist_ok=True)
SRC = "IC"   # canonical live-book data (matches the MT5 EAs)

def load(which):
    base = ROOT if which == "IC" else ROOT/"research"/"dukascopy"/"output"
    t = pd.read_csv(base/"portfolio_trades.csv")
    t["entry_dt"] = pd.to_datetime(t["entry_dt"]); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    t["risk_pct"] = t["module"].map(MODULE_RISK_PCT).fillna(1.0)
    t["y"] = t["exit_dt"].dt.year
    return t.sort_values("exit_dt").reset_index(drop=True)

def eq_at(trades, cap):
    return pbf.portfolio_equity(trades, cap, 1.0)   # uses per-trade risk_pct col

def pf_of(r):
    g, b = r[r > 0].sum(), abs(r[r < 0].sum()); return float(g/b) if b else float("inf")

# ── load IC book, build $20K equity ─────────────────────────────────────────
t = load(SRC)
eq = eq_at(t, CAP)
# attach per-trade $ pnl back to trades by exit row order (equity rows are in exit order)
eq2 = eq.copy(); eq2["y"] = pd.to_datetime(eq2["exit_dt"]).dt.year
eq2["ym"] = pd.to_datetime(eq2["exit_dt"]).dt.to_period("M").astype(str)

H = A.headline_metrics(t, eq); Q = A.equity_quality(t); DD = A.drawdown_stats(eq); RS = A.rolling_sharpe(t)
final_eq = float(eq["equity"].iloc[-1]); net_usd = final_eq - CAP

# ── PER-YEAR (R + $) ────────────────────────────────────────────────────────
yr_rows = []
cum = 0.0
for y, g in t.groupby("y"):
    r = g["r_net"]; cum += r.sum()
    usd = eq2[eq2.y == y]["pnl"].sum()
    yr_rows.append(dict(Year=int(y), N=len(r), Win=round((r>0).mean()*100,1),
                        SumR=round(r.sum(),1), PF=round(pf_of(r),2),
                        MaxDD_R=round(A.max_dd_r(g.sort_values("exit_dt")["r_net"].values),1),
                        USD_PnL=round(usd,0), CumR=round(cum,1)))
per_year = pd.DataFrame(yr_rows)
per_year.to_csv(OUTD/"per_year.csv", index=False)

# ── MONTHLY (R + $) ─────────────────────────────────────────────────────────
monthly_R = A.monthly_r_table(t); monthly_R.reset_index().to_csv(OUTD/"monthly_R.csv", index=False)
mu = eq2.groupby("ym")["pnl"].sum().round(0); mu.to_csv(OUTD/"monthly_USD.csv")

# ── PER-STRATEGY ────────────────────────────────────────────────────────────
attr = A.module_attribution(t)
# add $ contribution per module
mod_usd = eq2.groupby("module")["pnl"].sum().round(0)
attr["USD_PnL"] = attr["Module"].map(mod_usd).fillna(0).astype(float)
attr.to_csv(OUTD/"per_strategy.csv", index=False)

# ── STRATEGY x YEAR matrix (regime grid) ────────────────────────────────────
myr = A.module_year_sumr(t); myr.reset_index().to_csv(OUTD/"strategy_by_year_R.csv", index=False)

# ── REGIME SURVIVAL (named regimes + robustness flags) ──────────────────────
REGIMES_IC = {
    "2018Q4_selloff": ("2018-10-01", "2019-01-01"),
    "2020_COVID_crash": ("2020-02-15", "2020-05-01"),
    "2020_recovery": ("2020-05-01", "2021-01-01"),
    "2021_bull": ("2021-01-01", "2022-01-01"),
    "2022_bear": ("2022-01-01", "2023-01-01"),
    "2023_24_bull": ("2023-01-01", "2025-01-01"),
    "2025_26_recent": ("2025-01-01", "2027-01-01"),
}
rows = []
for mod, g in t.groupby("module"):
    rec = {"Module": mod, "Symbol": g["symbol"].iloc[0], "N": len(g),
           "Total_SumR": round(g["r_net"].sum(), 1)}
    pos = 0
    for name, (a, b) in REGIMES_IC.items():
        rr = g[(g.exit_dt >= pd.Timestamp(a)) & (g.exit_dt < pd.Timestamp(b))]["r_net"]
        s = round(float(rr.sum()), 1) if len(rr) else 0.0
        rec[name] = s
        if s > 0: pos += 1
    # per-year robustness
    yr = g.groupby("y")["r_net"].sum()
    rec["years_active"] = int(len(yr))
    rec["years_positive"] = int((yr > 0).sum())
    rec["worst_year_R"] = round(float(yr.min()), 1) if len(yr) else 0.0
    rec["regimes_positive"] = pos
    rec["regimes_total"] = len(REGIMES_IC)
    rec["ALL_YEARS_POSITIVE"] = bool((yr > 0).all()) if len(yr) else False
    rec["ALL_REGIMES_POSITIVE"] = (pos == len(REGIMES_IC))
    rows.append(rec)
survival = pd.DataFrame(rows).sort_values(["ALL_REGIMES_POSITIVE","regimes_positive","Total_SumR"],
                                          ascending=[False, False, False])
survival.to_csv(OUTD/"regime_survival.csv", index=False)

# ── MARGIN FEASIBILITY at 1:30 (does leverage even bind?) ───────────────────
# crude per-trade notional = lots * contract * price; lots ~ risk$/(stopdist*tickval/ticksize)
def notional(row, cap):
    sym = row["symbol"]
    tickv = pbf.TICK_VALUE_USD.get(sym); ticks = pbf.TICK_SIZE.get(sym)
    sd = row["stop_dist"]
    if not tickv or not ticks or not sd or sd <= 0: return np.nan
    risk_usd = cap * row["risk_pct"] / 100.0
    lots = risk_usd / (sd / ticks * tickv)
    contract = pbf.CONTRACT_SIZE.get(sym, 100000) if hasattr(pbf, "CONTRACT_SIZE") else 100000
    return lots * contract * row["entry_px"]
try:
    t["_notional"] = t.apply(lambda r: notional(r, CAP), axis=1)
    # peak concurrent notional via entry/exit events
    ev = []
    for _, r in t.iterrows():
        if pd.notna(r["_notional"]):
            ev.append((r["entry_dt"], r["_notional"])); ev.append((r["exit_dt"], -r["_notional"]))
    ev.sort(); cur = peak_not = 0.0
    for _, d in ev:
        cur += d; peak_not = max(peak_not, cur)
    margin_cap = CAP * LEVERAGE
    margin_note = (f"peak concurrent notional ~${peak_not:,.0f} vs 1:{LEVERAGE} capacity "
                   f"${margin_cap:,.0f} -> {'OK, leverage NOT binding' if peak_not < margin_cap else 'WOULD BIND — some trades blocked live'}")
except Exception as e:
    margin_note = f"(margin estimate unavailable: {e})"

# ── headline summary to console + stash for the narrative ───────────────────
print(f"$20K BOOK ({SRC}): PF {H['profit_factor']:.2f}  SumR {H['sum_r']:.0f}  win {H['win_pct']:.1f}%  "
      f"MaxDD {H['max_dd_pct_compounding']:.1f}%  final ${final_eq:,.0f} (net ${net_usd:,.0f})")
print(f"equity quality R2 {Q['equity_r2']:.3f} K {Q['k_ratio']:.1f} Ulcer {Q['ulcer_r']:.1f} "
      f"Sortino {Q['sortino_monthly']:.2f} profit-months {Q['pct_profitable_months']:.0f}%")
print("MARGIN:", margin_note)
print(f"ALL-REGIME survivors: {int(survival['ALL_REGIMES_POSITIVE'].sum())} / {len(survival)} modules")
print(f"ALL-YEAR  survivors: {int(survival['ALL_YEARS_POSITIVE'].sum())} / {len(survival)} modules")

# save a small json-ish summary line for quick glance
pd.DataFrame([{**H, **Q, **DD, **RS, "final_usd": final_eq, "net_usd": net_usd,
               "capital": CAP, "leverage": LEVERAGE, "margin_note": margin_note,
               "all_regime_survivors": int(survival['ALL_REGIMES_POSITIVE'].sum()),
               "all_year_survivors": int(survival['ALL_YEARS_POSITIVE'].sum())}]
             ).to_csv(OUTD/"headline_summary.csv", index=False)

# ── DEEP-HISTORY regime survival (Dukascopy 2000-2026 — the richer regime test) ──
REGIMES_DEEP = {
    "2000_02_dotcom": ("2000-01-01", "2003-01-01"),
    "2008_GFC": ("2008-01-01", "2009-07-01"),
    "2011_12_eurocrisis": ("2011-01-01", "2013-01-01"),
    "2013_17_DROUGHT": ("2013-01-01", "2018-01-01"),
    "2018_19": ("2018-01-01", "2020-01-01"),
    "2020_COVID": ("2020-01-01", "2020-07-01"),
    "2022_bear": ("2022-01-01", "2023-01-01"),
    "2023_26_recent": ("2023-01-01", "2027-01-01"),
}
try:
    td = load("DEEP")
    drows = []
    for mod, g in td.groupby("module"):
        rec = {"Module": mod, "Symbol": g["symbol"].iloc[0], "N": len(g),
               "Total_SumR": round(g["r_net"].sum(), 1)}
        traded = pos = 0
        for name, (a, b) in REGIMES_DEEP.items():
            rr = g[(g.exit_dt >= pd.Timestamp(a)) & (g.exit_dt < pd.Timestamp(b))]["r_net"]
            if len(rr) < 5:
                rec[name] = None                      # not active in this regime (n/a, not a collapse)
            else:
                s = round(float(rr.sum()), 1); rec[name] = s
                traded += 1; pos += (s > 0)
        rec["regimes_active"] = traded; rec["regimes_positive"] = pos
        rec["SURVIVED_ALL_ACTIVE"] = (traded > 0 and pos == traded)
        drows.append(rec)
    deep_surv = pd.DataFrame(drows).sort_values(["SURVIVED_ALL_ACTIVE", "regimes_positive", "Total_SumR"],
                                                ascending=[False, False, False])
    deep_surv.to_csv(OUTD/"regime_survival_DEEP_2000_2026.csv", index=False)
    n_deep_surv = int(deep_surv["SURVIVED_ALL_ACTIVE"].sum())
except Exception as e:
    deep_surv = None; n_deep_surv = -1
    print("deep regime survival skipped:", e)

# ── BUILD THE FULL MARKDOWN NARRATIVE ───────────────────────────────────────
auto_md, *_ = A.render(t, eq)            # reuse the full auto-report body (R-based, honest)
L = []
L.append(f"# Full Institutional Backtest — ${CAP:,.0f} capital, 1:{LEVERAGE} leverage\n")
L.append(f"**Book:** live portfolio at `RISK_SCALE=1.0` (21 modules, {t['symbol'].nunique()} symbols).  "
         f"**Data:** IC Markets {H['start']} → {H['end']} ({H['years']} yrs).  "
         f"**Generated from** the saved trade list — re-run `reports/full_backtest_20k/build_report.py` (seconds), "
         f"or just glance at the CSVs in this folder.\n")
L.append("## ⚠️ Read this first (honesty box)\n")
L.append(f"- **R-based metrics (PF, SumR, win%, %-drawdown, equity quality) are the REAL numbers** and are "
         f"capital/leverage-independent.\n"
         f"- **The ${final_eq:,.0f} final equity is COMPOUNDING FANTASY** (fixed-fractional reinvestment for "
         f"{H['years']} yrs with no withdrawals/limits). Do not read it as a real forecast.\n"
         f"- **Leverage 1:{LEVERAGE} is NOT modelled by the R-engine** (no margin). Rough margin check: "
         f"{margin_note}. If it binds, the live MT5 book (which enforces margin) will take FEWER trades than this "
         f"Python run — a real source of Python↔MT5 divergence that only the MT5 tester can settle.\n")
L.append(f"**Headline $:** start ${CAP:,.0f} → (fantasy) ${final_eq:,.0f}; honest read = PF "
         f"**{H['profit_factor']:.2f}**, **{H['sum_r']:.0f} R**, MaxDD **{H['max_dd_pct_compounding']:.1f}%**, "
         f"profitable months **{Q['pct_profitable_months']:.0f}%**.\n")

L.append("## Per-year record (R and $)\n")
L.append(A._md_table(per_year) + "\n")
L.append("_USD_PnL is the per-year $ change on the compounding curve (fantasy-scaled); SumR is the honest read._\n")

L.append("## Regime survival — did each strategy hold up across regimes?\n")
L.append(f"**IC era (2018-26): {int(survival['ALL_REGIMES_POSITIVE'].sum())} / {len(survival)} modules positive in "
         f"EVERY named regime; {int(survival['ALL_YEARS_POSITIVE'].sum())} / {len(survival)} positive EVERY year.**\n")
show = survival[["Module","Symbol","Total_SumR","years_positive","years_active","worst_year_R",
                 "regimes_positive","ALL_YEARS_POSITIVE","ALL_REGIMES_POSITIVE"]].head(25)
L.append(A._md_table(show) + "\n")
if deep_surv is not None:
    L.append(f"### Deep history (Dukascopy 2000-2026) — the stronger test ({len(REGIMES_DEEP)} regimes incl. 2008 GFC + the 2013-17 drought)\n")
    L.append(f"**{n_deep_surv} / {len(deep_surv)} modules survived (positive in) EVERY regime they were active in.** "
             f"(Blank = module not active in that regime, not a collapse.)\n")
    dshow = deep_surv[["Module","Symbol","Total_SumR","regimes_active","regimes_positive","SURVIVED_ALL_ACTIVE",
                       "2008_GFC","2013_17_DROUGHT","2022_bear"]].head(25)
    L.append(A._md_table(dshow) + "\n")
L.append("_Full grids: `regime_survival.csv` (IC, named regimes + per-year flags) and "
         "`regime_survival_DEEP_2000_2026.csv`. Filter on `ALL_REGIMES_POSITIVE` / `SURVIVED_ALL_ACTIVE` "
         "to isolate the all-weather strategies._\n")

L.append("## — Full auto-metrics (equity quality, monthly grid, per-module attribution) —\n")
L.append(auto_md)

(OUTD/"REPORT.md").write_text("\n".join(L), encoding="utf-8")
print(f"deep all-regime survivors: {n_deep_surv}")
print("Saved CSVs + REPORT.md ->", OUTD)
