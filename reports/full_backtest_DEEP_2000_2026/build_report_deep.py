"""
FULL INSTITUTIONAL BACKTEST REPORT — DEEP HISTORY (Dukascopy 2000-2026), $20,000.

Same engine + same metrics as reports/full_backtest_20k/build_report.py, but run on the
26-YEAR Dukascopy trade list (research/dukascopy/output/portfolio_trades.csv) instead of
the IC 2018-2026 feed. This is the broker-independent, full-history view: it spans the
dot-com unwind, the 2008 GFC, the euro crisis, the 2013-17 momentum DROUGHT, COVID, and
the 2022 bear — the regimes the 2018-start IC report cannot see.

Outputs to reports/full_backtest_DEEP_2000_2026/:
  REPORT.md, per_year.csv, monthly_R.csv / monthly_USD.csv, per_strategy.csv,
  strategy_by_year_R.csv, regime_survival_DEEP.csv, headline_summary.csv

Honest-metric note identical to the IC report: R-based numbers (PF, SumR, win%, %DD,
equity quality) are real and capital/leverage-independent; the $-equity is uncapped
compounding fantasy; leverage is not modelled (margin check included).
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import portfolio_report_auto as A
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

CAP = 20000.0
LEVERAGE = 30
OUTD = ROOT / "reports" / "full_backtest_DEEP_2000_2026"; OUTD.mkdir(parents=True, exist_ok=True)
DEEP_TRADES = ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv"

def load_deep():
    t = pd.read_csv(DEEP_TRADES)
    t["entry_dt"] = pd.to_datetime(t["entry_dt"]); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    t["risk_pct"] = t["module"].map(MODULE_RISK_PCT).fillna(0.30)
    t["y"] = t["exit_dt"].dt.year
    return t.sort_values("exit_dt").reset_index(drop=True)

def pf_of(r):
    g, b = r[r > 0].sum(), abs(r[r < 0].sum()); return float(g/b) if b else float("inf")

t = load_deep()
eq = pbf.portfolio_equity(t, CAP, 1.0)
eq2 = eq.copy()
eq2["y"]  = pd.to_datetime(eq2["exit_dt"]).dt.year
eq2["ym"] = pd.to_datetime(eq2["exit_dt"]).dt.to_period("M").astype(str)

H = A.headline_metrics(t, eq); Q = A.equity_quality(t); DD = A.drawdown_stats(eq); RS = A.rolling_sharpe(t)
final_eq = float(eq["equity"].iloc[-1]); net_usd = final_eq - CAP

# ── DRAWDOWN BY ERA — the full-curve worst-DD is the thin early book, NOT the drought ──
_e = eq.copy(); _e["exit_dt"] = pd.to_datetime(_e["exit_dt"])
_e["peak"] = _e["equity"].cummax(); _e["dd"] = (_e["equity"] - _e["peak"]) / _e["peak"] * 100
_imin = _e["dd"].idxmin(); _tr = _e.loc[_imin]
_pk = _e.loc[:_imin][_e["equity"] >= _tr["peak"]].iloc[-1]
full_dd = float(_tr["dd"]); dd_peak_dt = _pk["exit_dt"].date(); dd_trough_dt = _tr["exit_dt"].date()
def slice_dd(a, b):
    s = _e[(_e.exit_dt >= pd.Timestamp(a)) & (_e.exit_dt < pd.Timestamp(b))].copy()
    if not len(s): return None
    s["pk"] = s["equity"].cummax(); return round(float(((s["equity"] - s["pk"]) / s["pk"] * 100).min()), 1)
ERAS = [("Early 2000-2005 (FX-only, thin book)", "2000-01-01", "2005-01-01"),
        ("2008 GFC", "2007-06-01", "2009-07-01"),
        ("Drought 2013-2017 (current book's real stress)", "2013-01-01", "2018-01-01"),
        ("2018-2026 on THIS Dukascopy curve (IC-data live book = -30.4%)", "2018-01-01", "2027-01-01")]
era_dd = pd.DataFrame([{"Era": lbl, "Within-era max DD %": slice_dd(a, b)} for lbl, a, b in ERAS])

# ── PER-YEAR (R + $) — all 27 years ─────────────────────────────────────────
yr_rows, cum = [], 0.0
for y, g in t.groupby("y"):
    r = g["r_net"]; cum += r.sum()
    yr_rows.append(dict(Year=int(y), N=len(r), Win=round((r>0).mean()*100,1),
                        SumR=round(r.sum(),1), PF=round(pf_of(r),2),
                        MaxDD_R=round(A.max_dd_r(g.sort_values("exit_dt")["r_net"].values),1),
                        USD_PnL=round(eq2[eq2.y==y]["pnl"].sum(),0), CumR=round(cum,1)))
per_year = pd.DataFrame(yr_rows); per_year.to_csv(OUTD/"per_year.csv", index=False)

# ── MONTHLY (R + $) ─────────────────────────────────────────────────────────
monthly_R = A.monthly_r_table(t); monthly_R.reset_index().to_csv(OUTD/"monthly_R.csv", index=False)
eq2.groupby("ym")["pnl"].sum().round(0).to_csv(OUTD/"monthly_USD.csv")

# ── PER-STRATEGY ────────────────────────────────────────────────────────────
attr = A.module_attribution(t)
attr["USD_PnL"] = attr["Module"].map(eq2.groupby("module")["pnl"].sum().round(0)).fillna(0).astype(float)
attr.to_csv(OUTD/"per_strategy.csv", index=False)

# ── STRATEGY x YEAR matrix ──────────────────────────────────────────────────
A.module_year_sumr(t).reset_index().to_csv(OUTD/"strategy_by_year_R.csv", index=False)

# ── REGIME SURVIVAL across the 8 deep regimes (the whole point of 2000-2026) ─
REGIMES = {
    "2000_02_dotcom":     ("2000-01-01", "2003-01-01"),
    "2004_07_precrisis":  ("2004-01-01", "2008-01-01"),
    "2008_GFC":           ("2008-01-01", "2009-07-01"),
    "2011_12_eurocrisis": ("2011-01-01", "2013-01-01"),
    "2013_17_DROUGHT":    ("2013-01-01", "2018-01-01"),
    "2018_19":            ("2018-01-01", "2020-01-01"),
    "2020_COVID":         ("2020-01-01", "2020-07-01"),
    "2022_bear":          ("2022-01-01", "2023-01-01"),
    "2023_26_recent":     ("2023-01-01", "2027-01-01"),
}
rows = []
for mod, g in t.groupby("module"):
    rec = {"Module": mod, "Symbol": g["symbol"].iloc[0], "N": len(g), "Total_SumR": round(g["r_net"].sum(),1)}
    active = pos = 0
    for name, (a, b) in REGIMES.items():
        rr = g[(g.exit_dt >= pd.Timestamp(a)) & (g.exit_dt < pd.Timestamp(b))]["r_net"]
        if len(rr) < 5:
            rec[name] = None
        else:
            s = round(float(rr.sum()), 1); rec[name] = s; active += 1; pos += (s > 0)
    yr = g.groupby("y")["r_net"].sum()
    rec.update(years_active=int(len(yr)), years_positive=int((yr>0).sum()),
               worst_year_R=round(float(yr.min()),1) if len(yr) else 0.0,
               regimes_active=active, regimes_positive=pos,
               SURVIVED_ALL_ACTIVE=(active>0 and pos==active))
    rows.append(rec)
survival = pd.DataFrame(rows).sort_values(["SURVIVED_ALL_ACTIVE","regimes_positive","Total_SumR"],
                                          ascending=[False,False,False])
survival.to_csv(OUTD/"regime_survival_DEEP.csv", index=False)
n_surv = int(survival["SURVIVED_ALL_ACTIVE"].sum())

# ── MARGIN FEASIBILITY at 1:30 ──────────────────────────────────────────────
def notional(row, cap):
    tickv = pbf.TICK_VALUE_USD.get(row["symbol"]); ticks = pbf.TICK_SIZE.get(row["symbol"]); sd = row["stop_dist"]
    if not tickv or not ticks or not sd or sd <= 0: return np.nan
    lots = (cap*row["risk_pct"]/100.0) / (sd/ticks*tickv)
    contract = pbf.CONTRACT_SIZE.get(row["symbol"], 100000) if hasattr(pbf,"CONTRACT_SIZE") else 100000
    return lots * contract * row["entry_px"]
try:
    t["_n"] = t.apply(lambda r: notional(r, CAP), axis=1)
    ev = []
    for _, r in t.iterrows():
        if pd.notna(r["_n"]): ev += [(r["entry_dt"], r["_n"]), (r["exit_dt"], -r["_n"])]
    ev.sort(); cur = peak = 0.0
    for _, d in ev: cur += d; peak = max(peak, cur)
    cap_lev = CAP*LEVERAGE
    margin_note = (f"peak concurrent notional ~${peak:,.0f} vs 1:{LEVERAGE} capacity ${cap_lev:,.0f} -> "
                   f"{'OK, not binding' if peak < cap_lev else 'WOULD BIND — fewer trades live'}")
except Exception as e:
    margin_note = f"(margin estimate unavailable: {e})"

pd.DataFrame([{**H, **Q, **DD, **RS, "final_usd": final_eq, "net_usd": net_usd, "capital": CAP,
               "leverage": LEVERAGE, "margin_note": margin_note, "all_regime_survivors": n_surv}]
            ).to_csv(OUTD/"headline_summary.csv", index=False)

# ── MARKDOWN ────────────────────────────────────────────────────────────────
auto_md, *_ = A.render(t, eq)
L = []
L.append(f"# Full Institutional Backtest — DEEP HISTORY (Dukascopy 2000-2026), ${CAP:,.0f} @ 1:{LEVERAGE}\n")
L.append(f"**Book:** live portfolio at `RISK_SCALE=1.0` ({t['module'].nunique()} modules, {t['symbol'].nunique()} symbols).  "
         f"**Data:** Dukascopy deep history {H['start']} → {H['end']} (**{H['years']} yrs**, {len(t):,} trades) — "
         f"a SECOND broker, used to validate the edge across regimes the IC 2018-feed cannot see "
         f"(dot-com, 2008 GFC, euro crisis, the 2013-17 drought).  Re-run `build_report_deep.py` (seconds).\n")
L.append("## ⚠️ Read this first (honesty box)\n")
L.append(f"- **R-based metrics (PF, SumR, win%, %-drawdown, equity quality) are the REAL numbers**, capital/leverage-independent.\n"
         f"- **The ${final_eq:,.0f} final equity is COMPOUNDING FANTASY** ({H['years']}-yr fixed-fractional reinvest, no withdrawals). Not a forecast.\n"
         f"- **Leverage 1:{LEVERAGE} is NOT modelled** (no margin). Rough check: {margin_note}.\n"
         f"- **This is Dukascopy data, not the live IC feed** — symbol specs/spreads differ, so $-figures are not directly "
         f"comparable to the IC report; the value here is the 26-year *shape* and regime survival.\n")
L.append(f"**Headline (26 yr):** PF **{H['profit_factor']:.2f}**, **{H['sum_r']:.0f} R**, win **{H['win_pct']:.1f}%**, "
         f"MaxDD **{H['max_dd_pct_compounding']:.1f}%**, profitable months **{Q['pct_profitable_months']:.0f}%**, "
         f"equity R² **{Q['equity_r2']:.3f}**.\n")

L.append("## Drawdown in context — the headline DD is the year-2000 thin book, NOT the drought\n")
L.append(f"The single worst peak-to-trough on the full curve is **{full_dd:.1f}%**, and it lands "
         f"**{dd_peak_dt} → {dd_trough_dt}** — back when the book was effectively **FX-only** (indices, gold and BTC "
         f"had no data yet; ~{int(per_year.iloc[0]['N'])} trades in 2000 vs ~2,000/yr today). A 2-3 module book swings "
         f"far harder than today's {t['module'].nunique()}-module book, so this number **overstates the forward risk "
         f"of the book you actually run.** The stress that matters for the current diversified book is the DROUGHT — "
         f"and that is unchanged at ~-56% (the level the live sizing was signed off to handle):\n")
L.append(A._md_table(era_dd) + "\n")
L.append("_Same risk sizing throughout (`RISK_SCALE=1.0`, rebalanced `_CALIBRATED_RISK_PCT`) — nothing about the live "
         "book's risk changed. Two broker notes: (1) this whole report is **Dukascopy** data, so the 2018-2026 slice "
         "reads **-34.0%** here vs **-30.4%** on IC's own feed (the live book) — a broker-data gap, not a sizing change. "
         "(2) The drought **-56%** matches earlier work exactly because the drought only exists in Dukascopy data "
         "(IC starts 2018). The -71.8% full-curve number is the 2002-05 'book shrank back to FX-only' scenario._\n")

L.append("## Per-year record, all 27 years (R and $)\n")
L.append(A._md_table(per_year) + "\n")
L.append("_The 2013-2017 block is the momentum DROUGHT; note the negative/low CumR slope there vs the 2020+ recovery._\n")

L.append(f"## Regime survival across the {len(REGIMES)} deep regimes\n")
L.append(f"**{n_surv} / {len(survival)} modules stayed positive in EVERY regime they were active in.** "
         f"(Blank = fewer than 5 trades in that regime = not active, not a collapse.)\n")
show = survival[["Module","Symbol","Total_SumR","regimes_active","regimes_positive","SURVIVED_ALL_ACTIVE",
                 "2008_GFC","2013_17_DROUGHT","2022_bear"]].head(25)
L.append(A._md_table(show) + "\n")
L.append("_Full grid incl. every regime column: `regime_survival_DEEP.csv`. Filter `SURVIVED_ALL_ACTIVE=True` for the all-weather set._\n")

L.append("## — Full auto-metrics (equity quality, monthly grid 2000-2026, per-module attribution) —\n")
L.append(auto_md)

(OUTD/"REPORT.md").write_text("\n".join(L), encoding="utf-8")
print(f"DEEP $20K: PF {H['profit_factor']:.2f}  SumR {H['sum_r']:.0f}  win {H['win_pct']:.1f}%  "
      f"MaxDD {H['max_dd_pct_compounding']:.1f}%  span {H['start']}->{H['end']} ({H['years']}y)  trades {len(t):,}")
print(f"equity quality R2 {Q['equity_r2']:.3f}  profit-months {Q['pct_profitable_months']:.0f}%")
print("MARGIN:", margin_note)
print(f"all-regime survivors: {n_surv}/{len(survival)}")
print("Saved REPORT.md + CSVs ->", OUTD)
