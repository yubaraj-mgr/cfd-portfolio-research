"""
Auto-generated portfolio analytics report  (item #4 of the LEAN institutional study,
LEAN_INSTITUTIONAL_REVIEW.md; closes ROADMAP Step 10).

PROBLEM: generate_report.py has the last run's numbers HARDCODED — rerun the
backtest and the PDF silently goes stale and lies. LEAN auto-generates a
standardized tearsheet from the actual results. This does the same, computed
ENTIRELY from the saved artifacts (portfolio_trades.csv + portfolio_equity.csv),
so the report is ALWAYS current. It also adds the LEAN-grade metrics we lacked:
  - PSR (Probabilistic Sharpe Ratio, our own src/research/psr.py),
  - monthly returns table (in R — compounding-free),
  - drawdown depth AND duration,
  - rolling Sharpe,
  - per-module return attribution (overall + by year).

HONESTY: the project compounds risk% on equity, so portfolio_equity.csv's $-equity
runs to fantasy levels (~$31B) — the project already flags the $-column as the
"uncapped-compounding fantasy". So this report LEADS with R-based metrics (SumR,
MaxDD in R, monthly R) which are risk-normalised and real; the equity %-drawdown is
shown as the canonical headline but labelled as compounding.

Touches NO live logic / strategy / source-of-truth — pure read-and-summarise.

Run (after a backtest):  PYTHONUTF8=1 python portfolio_report_auto.py
"""

import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from src.research.psr import psr, per_trade_sharpe  # noqa: E402

TRADES = ROOT / "portfolio_trades.csv"
EQUITY = ROOT / "portfolio_equity.csv"
OUT_MD = ROOT / "outputs" / "portfolio_analytics.md"
OUT_CSV = ROOT / "outputs" / "portfolio_metrics.csv"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def max_dd_r(r_ordered):
    """Linear (compounding-free) max drawdown of a return stream, in R."""
    r = np.asarray(r_ordered, dtype=float)
    if r.size == 0:
        return 0.0
    cum = np.cumsum(r)
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))
    return float((cum - peak[1:]).min())


def _linearity(cum):
    """(R^2, K-ratio) of a cumulative-R curve vs a straight line.
    R^2 in [0,1] = how STRAIGHT the equity climbs (higher = smoother/more reliable).
    K-ratio = slope / std-error(slope) = the equity-slope t-stat (Kestner) = how
    CONSISTENT the climb is over time (higher = steadier, fewer lucky lumps)."""
    cum = np.asarray(cum, dtype=float)
    n = cum.size
    if n < 3:
        return float("nan"), float("nan")
    t = np.arange(n, dtype=float)
    slope, intercept = np.polyfit(t, cum, 1)
    fit = slope * t + intercept
    ss_res = float(((cum - fit) ** 2).sum())
    ss_tot = float(((cum - cum.mean()) ** 2).sum())
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    sxx = float(((t - t.mean()) ** 2).sum())
    resid_var = ss_res / (n - 2)
    se_slope = (resid_var / sxx) ** 0.5 if (sxx > 0 and resid_var > 0) else float("nan")
    k_ratio = slope / se_slope if (se_slope and se_slope > 0) else float("nan")
    return r2, k_ratio


def equity_quality(trades):
    """Equity-curve QUALITY metrics (computed in R = compounding-free, honest):
    linearity (R^2), K-ratio, Ulcer index (depth+duration of pain), Sortino,
    gain-to-pain, and % profitable months."""
    t = trades.dropna(subset=["r_net"]).copy()
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    t = t.sort_values("exit_dt")
    cum = np.cumsum(t["r_net"].to_numpy(dtype=float))
    r2, k = _linearity(cum)
    peak = np.maximum.accumulate(cum)
    dd = cum - peak                                   # <= 0, in R
    ulcer_r = float(np.sqrt((dd ** 2).mean())) if len(dd) else float("nan")
    monthly = t.set_index("exit_dt")["r_net"].resample("ME").sum()
    neg = monthly[monthly < 0]
    downside = float(np.sqrt((neg ** 2).mean())) if len(neg) else 0.0
    sortino = float(monthly.mean() / downside * np.sqrt(12)) if downside > 0 else float("inf")
    gain_to_pain = float(monthly.sum() / abs(neg.sum())) if neg.sum() != 0 else float("inf")
    pct_pos = float((monthly > 0).mean() * 100) if len(monthly) else float("nan")
    return {
        "equity_r2": r2,
        "k_ratio": k,
        "ulcer_r": ulcer_r,
        "sortino_monthly": sortino,
        "gain_to_pain": gain_to_pain,
        "pct_profitable_months": pct_pos,
        "n_months": int(len(monthly)),
    }


def headline_metrics(trades, equity):
    r = trades["r_net"].dropna()
    wins, losses = r[r > 0], r[r < 0]
    pf = float(wins.sum() / abs(losses.sum())) if losses.sum() != 0 else float("inf")
    eq = equity["equity"].values
    peak = np.maximum.accumulate(eq)
    dd_pct = float(((eq - peak) / peak * 100).min()) if len(eq) else 0.0
    start = pd.to_datetime(equity["exit_dt"].iloc[0])
    end = pd.to_datetime(equity["exit_dt"].iloc[-1])
    years = max((end - start).days / 365.25, 0.01)
    r_ordered = trades.sort_values("exit_dt")["r_net"].dropna().values
    return {
        "trades": int(len(r)),
        "win_pct": float((r > 0).mean() * 100),
        "avg_r": float(r.mean()),
        "sum_r": float(r.sum()),
        "profit_factor": pf,
        "per_trade_sharpe": per_trade_sharpe(r.values),
        "psr_vs0": psr(r.values),
        "max_dd_r": max_dd_r(r_ordered),
        "max_dd_pct_compounding": dd_pct,
        "start": start.date().isoformat(),
        "end": end.date().isoformat(),
        "years": round(years, 2),
    }


def monthly_r_table(trades):
    t = trades.dropna(subset=["r_net"]).copy()
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    t["y"], t["m"] = t["exit_dt"].dt.year, t["exit_dt"].dt.month
    piv = t.pivot_table(index="y", columns="m", values="r_net", aggfunc="sum").round(1)
    piv = piv.reindex(columns=range(1, 13))
    piv.columns = MONTHS
    piv["Total"] = piv.sum(axis=1, numeric_only=True).round(1)
    piv.index = piv.index.astype(int)
    piv.index.name = "Year"
    return piv


def drawdown_stats(equity):
    e = equity.copy()
    e["exit_dt"] = pd.to_datetime(e["exit_dt"])
    eq = e["equity"].values
    ts = e["exit_dt"].values
    # Longest peak-to-RECOVERY: time from a peak until equity regains that peak.
    # Only counts spans where equity actually went underwater (flat/rising => 0).
    peak, peak_t, longest_days, underwater = eq[0], ts[0], 0.0, False
    for i in range(len(eq)):
        if eq[i] >= peak:
            if underwater:
                longest_days = max(longest_days, float((ts[i] - peak_t) / np.timedelta64(1, "D")))
            peak, peak_t, underwater = eq[i], ts[i], False
        else:
            underwater = True
    if underwater:   # still underwater at the end — count to the last bar
        longest_days = max(longest_days, float((ts[-1] - peak_t) / np.timedelta64(1, "D")))
    cur_dd_pct = float((eq[-1] - eq.max()) / eq.max() * 100)
    return {"longest_dd_days": round(longest_days, 1), "current_dd_pct": round(cur_dd_pct, 2)}


def rolling_sharpe(trades):
    t = trades.dropna(subset=["r_net"]).copy()
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    monthly = t.set_index("exit_dt")["r_net"].resample("ME").sum()
    if monthly.std(ddof=1) == 0 or len(monthly) < 3:
        return {"ann_sharpe_monthlyR": float("nan"),
                "roll12_min": float("nan"), "roll12_median": float("nan"),
                "roll12_last": float("nan")}
    ann = float(monthly.mean() / monthly.std(ddof=1) * np.sqrt(12))
    roll = monthly.rolling(12).apply(
        lambda x: x.mean() / x.std(ddof=1) * np.sqrt(12) if x.std(ddof=1) else np.nan)
    roll = roll.dropna()
    return {
        "ann_sharpe_monthlyR": ann,
        "roll12_min": float(roll.min()) if len(roll) else float("nan"),
        "roll12_median": float(roll.median()) if len(roll) else float("nan"),
        "roll12_last": float(roll.iloc[-1]) if len(roll) else float("nan"),
    }


def module_attribution(trades):
    rows = []
    total = trades["r_net"].sum()
    for mod, g in trades.groupby("module"):
        r = g["r_net"].dropna()
        wins, losses = r[r > 0], r[r < 0]
        pf = float(wins.sum() / abs(losses.sum())) if losses.sum() != 0 else float("inf")
        cumr = g.sort_values("exit_dt")["r_net"].dropna().cumsum().to_numpy()
        r2, kr = _linearity(cumr)
        rows.append({
            "Module": mod,
            "Symbol": g["symbol"].iloc[0],
            "N": int(len(r)),
            "Win%": round(float((r > 0).mean() * 100), 1),
            "AvgR": round(float(r.mean()), 3),
            "SumR": round(float(r.sum()), 1),
            "PF": round(pf, 2),
            "MaxDD_R": round(max_dd_r(g.sort_values("exit_dt")["r_net"].dropna().values), 1),
            "R2": round(r2, 3),          # equity smoothness (0-1, higher = straighter)
            "Kratio": round(kr, 1),      # equity-slope t-stat (higher = steadier)
            "%ofSumR": round(float(r.sum() / total * 100), 1) if total else 0.0,
        })
    return pd.DataFrame(rows).sort_values("SumR", ascending=False).reset_index(drop=True)


def module_year_sumr(trades):
    t = trades.dropna(subset=["r_net"]).copy()
    t["y"] = pd.to_datetime(t["exit_dt"]).dt.year
    piv = t.pivot_table(index="module", columns="y", values="r_net", aggfunc="sum").round(1)
    piv["Total"] = piv.sum(axis=1).round(1)
    return piv.sort_values("Total", ascending=False)


def _md_table(df):
    """Render a DataFrame as a GitHub markdown table (no tabulate dependency)."""
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |",
           "| " + " | ".join("---" for _ in cols) + " |"]
    for _, row in df.iterrows():
        out.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in row.values) + " |")
    return "\n".join(out)


def render(trades, equity):
    h = headline_metrics(trades, equity)
    dd = drawdown_stats(equity)
    rs = rolling_sharpe(trades)
    eq = equity_quality(trades)
    attr = module_attribution(trades)
    monthly = monthly_r_table(trades)
    myr = module_year_sumr(trades)

    L = []
    L.append("# Portfolio Analytics (auto-generated)\n")
    L.append("_Computed live from `portfolio_trades.csv` + `portfolio_equity.csv` — never hardcoded. "
             "Re-run `portfolio_report_auto.py` after any backtest._\n")
    L.append(f"**Span:** {h['start']} → {h['end']}  ({h['years']} yrs)  |  "
             f"**Trades:** {h['trades']}  |  **Modules:** {trades['module'].nunique()}  "
             f"across {trades['symbol'].nunique()} symbols\n")

    L.append("## Headline (R-based = honest; $-equity is uncapped-compounding fantasy)\n")
    head = pd.DataFrame([
        ("Profit factor", f"{h['profit_factor']:.2f}"),
        ("Win rate", f"{h['win_pct']:.1f}%"),
        ("Avg R / trade", f"{h['avg_r']:.3f}"),
        ("Sum R", f"{h['sum_r']:.1f}"),
        ("Per-trade Sharpe", f"{h['per_trade_sharpe']:.3f}"),
        ("PSR (P[true Sharpe>0])", f"{h['psr_vs0']:.3f}"),
        ("Max drawdown (R, honest)", f"{h['max_dd_r']:.1f}"),
        ("Max drawdown (% equity, compounding)", f"{h['max_dd_pct_compounding']:.1f}%"),
        ("Annualised Sharpe (monthly R)", f"{rs['ann_sharpe_monthlyR']:.2f}"),
        ("Longest drawdown", f"{dd['longest_dd_days']:.0f} days"),
    ], columns=["Metric", "Value"])
    L.append(_md_table(head) + "\n")

    L.append("## Rolling 12-month Sharpe (monthly R)\n")
    L.append(f"- min **{rs['roll12_min']:.2f}**  ·  median **{rs['roll12_median']:.2f}**  "
             f"·  latest **{rs['roll12_last']:.2f}**\n")

    L.append("## Equity-curve quality (in R — how smooth/reliable, not just how big)\n")
    eqt = pd.DataFrame([
        ("Linearity R² (straightness, 0–1)", f"{eq['equity_r2']:.3f}"),
        ("K-ratio (equity-slope t-stat, consistency)", f"{eq['k_ratio']:.1f}"),
        ("Ulcer index (R — depth+duration of pain, lower=smoother)", f"{eq['ulcer_r']:.1f}"),
        ("Sortino (monthly R, downside-only)", f"{eq['sortino_monthly']:.2f}"),
        ("Gain-to-pain (ΣR ÷ Σ|losing months|)", f"{eq['gain_to_pain']:.2f}"),
        ("Profitable months", f"{eq['pct_profitable_months']:.0f}%  (of {eq['n_months']})"),
    ], columns=["Metric", "Value"])
    L.append(_md_table(eqt) + "\n")
    L.append("_R² near 1 = a straight, reliable climb; high K-ratio = steady (few lucky lumps); "
             "low Ulcer = shallow/short pain; Sortino & gain-to-pain weight the downside. "
             "Per-module R²/Kratio below show which strategies are smooth vs lumpy._\n")

    L.append("## Monthly returns (Sum R by month)\n")
    L.append(_md_table(monthly.reset_index()) + "\n")

    L.append("## Per-module attribution (overall)\n")
    L.append(_md_table(attr) + "\n")

    L.append("## Per-module Sum R by year (attribution over time)\n")
    L.append(_md_table(myr.reset_index()) + "\n")

    return "\n".join(L), h, dd, rs, eq


def main():
    if not TRADES.exists() or not EQUITY.exists():
        print("Missing portfolio_trades.csv / portfolio_equity.csv — run "
              "portfolio_backtest_full.py first.")
        sys.exit(2)
    trades = pd.read_csv(TRADES)
    equity = pd.read_csv(EQUITY)

    md, h, dd, rs, eq = render(trades, equity)
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(md, encoding="utf-8")

    flat = {**h, **dd, **rs, **eq}
    pd.DataFrame([flat]).to_csv(OUT_CSV, index=False)

    print("PORTFOLIO ANALYTICS (auto-generated, from CSV artifacts)")
    print(f"  span {h['start']}→{h['end']}  trades={h['trades']}")
    print(f"  PF={h['profit_factor']:.2f}  win={h['win_pct']:.1f}%  SumR={h['sum_r']:.0f}  "
          f"PSR={h['psr_vs0']:.3f}")
    print(f"  MaxDD={h['max_dd_pct_compounding']:.1f}% (compounding) / {h['max_dd_r']:.0f}R (honest)  "
          f"longest DD={dd['longest_dd_days']:.0f}d")
    print(f"  ann.Sharpe(monthlyR)={rs['ann_sharpe_monthlyR']:.2f}  "
          f"roll12 min/med/last={rs['roll12_min']:.2f}/{rs['roll12_median']:.2f}/{rs['roll12_last']:.2f}")
    print(f"  equity quality: R2={eq['equity_r2']:.3f}  K-ratio={eq['k_ratio']:.1f}  "
          f"Ulcer={eq['ulcer_r']:.1f}R  Sortino={eq['sortino_monthly']:.2f}  "
          f"gain/pain={eq['gain_to_pain']:.2f}  profit-months={eq['pct_profitable_months']:.0f}%")
    print(f"Saved → {OUT_MD}")
    print(f"Saved → {OUT_CSV}")


if __name__ == "__main__":
    main()
