#!/usr/bin/env python3
"""
Build a drawdown-based risk allocation and validate it IS -> OOS.

Reads the MT5 backtest trade list, derives per-module risk from IN-SAMPLE
(pre-2023) drawdowns targeting a conservative portfolio MaxDD, then reports the
resulting drawdown IN-SAMPLE, OUT-OF-SAMPLE, and FULL — under the current risk,
the new risk, and the new risk + a concurrent-exposure cap.

Risk layer only. No strategy logic / entries / exits changed.

Run:
    python build_risk_allocation.py --trades reports/mt5_portfolio_trades.csv --target 25 --capital 10000
"""

import argparse

import numpy as np
import pandas as pd

import config
from src.risk import allocator as A
from src.reporting.backtest_report import _table

REPORTS = config.PROJECT_ROOT / "reports"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trades", default="reports/mt5_portfolio_trades.csv")
    ap.add_argument("--target", type=float, default=25.0, help="Target IS MaxDD %% (positive).")
    ap.add_argument("--capital", type=float, default=10000.0)
    ap.add_argument("--exposure-cap", type=float, default=None,
                    help="Max concurrent open risk %% (default: auto = 6x avg new risk).")
    args = ap.parse_args()

    t = pd.read_csv(config.PROJECT_ROOT / args.trades, parse_dates=["entry_dt", "exit_dt"])
    modules = sorted(t["module"].unique())
    base = A.base_risk_map(modules)
    is_, oos = A.split_is_oos(t)
    print(f"[risk] trades={len(t)}  IS={len(is_)} (<2023)  OOS={len(oos)} (>=2023)")

    # derive DD-weighted risk from IN-SAMPLE only
    new_map, is_dd_new, k, ddR_is, n_is = A.dd_weighted_map(is_, -abs(args.target), args.capital)

    # validate base vs new on IS / OOS / FULL
    def row(name, rm):
        return {"scenario": name,
                "IS_MaxDD%": round(A.portfolio_maxdd(is_, rm, args.capital)[0], 1),
                "OOS_MaxDD%": round(A.portfolio_maxdd(oos, rm, args.capital)[0], 1),
                "FULL_MaxDD%": round(A.portfolio_maxdd(t, rm, args.capital)[0], 1)}

    val = [row("CURRENT risk", base), row(f"NEW DD-weighted (IS target {args.target:.0f}%)", new_map)]

    # exposure cap (applied on top of the new map)
    avg_new = float(np.mean(list(new_map.values())))
    cap = args.exposure_cap if args.exposure_cap else round(6 * avg_new, 2)
    capped = {}
    for label, sub in [("IS", is_), ("OOS", oos), ("FULL", t)]:
        dd, _, sk, tk = A.portfolio_equity_capped(sub, args.capital, new_map, cap)
        capped[label] = (round(dd, 1), sk, tk)
    val.append({"scenario": f"NEW + exposure cap ({cap}% concurrent)",
                "IS_MaxDD%": capped["IS"][0], "OOS_MaxDD%": capped["OOS"][0],
                "FULL_MaxDD%": capped["FULL"][0]})
    val_df = pd.DataFrame(val)

    # per-module allocation table
    n_full = t.groupby("module").size().to_dict()
    rows = []
    for m in modules:
        rows.append({"Module": m, "Symbol": t.loc[t.module == m, "symbol"].iloc[0],
                     "N_total": n_full.get(m, 0), "N_IS": n_is.get(m, 0),
                     "IS_DD_R": round(ddR_is.get(m, float("nan")), 1),
                     "base_risk%": base[m], "new_risk%": round(new_map[m], 3),
                     "low_sample": "yes" if n_is.get(m, 0) < 150 else ""})
    alloc = pd.DataFrame(rows).sort_values("IS_DD_R", ascending=False)

    REPORTS.mkdir(exist_ok=True)
    alloc.to_csv(REPORTS / "risk_allocation.csv", index=False)
    val_df.to_csv(REPORTS / "risk_validation.csv", index=False)

    css = ("body{font-family:Segoe UI,Arial,sans-serif;margin:24px}"
           "table{border-collapse:collapse;margin:8px 0 20px;font-size:13px}"
           "th,td{border:1px solid #ccc;padding:4px 8px;text-align:right}"
           "th{background:#f0f0f0}td:first-child,th:first-child{text-align:left}"
           ".n{color:#a00;font-size:13px}")
    full_dd_new = val[1]["FULL_MaxDD%"]
    oos_dd_new = val[1]["OOS_MaxDD%"]
    verdict = ("OOS drawdown stays under 30% -> the IS-derived sizing held out of sample."
               if abs(oos_dd_new) <= 30 else
               "OOS drawdown EXCEEDS 30% -> the IS fit did NOT hold; lower the target or rely on the exposure cap.")
    html = [f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body>",
            "<h1>Drawdown-Based Risk Allocation (risk layer only)</h1>",
            f"<p class='n'>Derived from IN-SAMPLE (&lt;2023) drawdowns, target IS MaxDD {args.target:.0f}%. "
            f"Validated on OUT-OF-SAMPLE (&ge;2023). Strategy logic unchanged. "
            f"Dollar equity remains compounding-distorted; judge by MaxDD%.</p>",
            f"<p><b>Verdict:</b> {verdict} (new-map OOS MaxDD {oos_dd_new}%, full {full_dd_new}%)</p>",
            _table(val_df, "Validation: MaxDD by scenario (IS / OOS / FULL)"),
            _table(alloc, "Per-module risk: current vs new (sorted by IS drawdown)"),
            "</body></html>"]
    (REPORTS / "risk_allocation_report.html").write_text("\n".join(html), encoding="utf-8")

    print("\n==== VALIDATION (MaxDD %) ====")
    print(val_df.to_string(index=False))
    print(f"\nexposure cap used: {cap}% concurrent  "
          f"(skipped {capped['FULL'][1]} of {capped['FULL'][1]+capped['FULL'][2]} entries on FULL)")
    print(f"\nreports -> {REPORTS}\\risk_allocation.csv | risk_validation.csv | risk_allocation_report.html")


if __name__ == "__main__":
    main()
