#!/usr/bin/env python3
"""
Head-to-head: EXPOSURE CAP vs UNIFORM DOWNSIZE.

Key fact: in non-compounded risk-weighted R-space, scaling every trade by s scales
BOTH return and drawdown by s -> the return/drawdown ratio (MAR) is INVARIANT to
uniform downsizing. So uniform downsizing can only slide you along one straight
line. The exposure cap is only worth it if it lifts you OFF that line -> a better
MAR (more return at the same drawdown). We measure that directly, IS and OOS.

contribution_i = (risk_pct_i/100) * r_net_i   (honest, compounding-free)
"""
from pathlib import Path
import numpy as np
import pandas as pd

from src.strategy.module_meta import MODULE_RISK_PCT

ROOT = Path(__file__).resolve().parent
IS_END = pd.Timestamp("2023-01-01")


def load():
    df = pd.read_csv(ROOT / "regime_pause_trades.csv", parse_dates=["entry_dt", "exit_dt"])
    df["risk_pct"] = df["module"].map(MODULE_RISK_PCT).fillna(1.0)
    df["contrib"] = df["risk_pct"] / 100.0 * df["r_net"]
    return df.sort_values("exit_dt").reset_index(drop=True)


def cap_select(df, cap):
    ent = df["entry_dt"].values; ext = df["exit_dt"].values; rp = df["risk_pct"].values
    n = len(df)
    evs = [(ent[i], 1, i) for i in range(n)] + [(ext[i], 0, i) for i in range(n)]
    evs.sort(key=lambda e: (e[0], e[1]))
    taken = np.zeros(n, bool); openrisk = 0.0
    for _, typ, i in evs:
        if typ == 1:
            if openrisk + rp[i] <= cap + 1e-9:
                taken[i] = True; openrisk += rp[i]
        elif taken[i]:
            openrisk = max(0.0, openrisk - rp[i])
    return taken


def curve(contribs):
    eq = np.cumsum(contribs)
    if len(eq) == 0:
        return 0.0, 0.0
    dd = (eq - np.maximum.accumulate(eq)).min()
    return float(eq[-1]) * 100, float(dd) * 100      # in % of fixed base


def report(df, label):
    base_ret, base_dd = curve(df["contrib"].values)
    base_mar = base_ret / abs(base_dd) if base_dd else 0
    print(f"\n### {label}")
    print(f"  BASELINE (= any uniform size): return {base_ret:+.1f}%  maxDD {base_dd:.1f}%  "
          f"MAR {base_mar:.2f}  (uniform downsizing keeps MAR {base_mar:.2f} at EVERY size)")
    print(f"  {'cap':>7}{'return%':>9}{'maxDD%':>9}{'MAR':>6}   matched-DD uniform return -> winner")
    for cap in [1.0, 1.5, 2.0, 3.0, 4.0, 6.0]:
        sub = df[cap_select(df, cap)]
        ret, dd = curve(sub["contrib"].values)
        mar = ret / abs(dd) if dd else 0
        # uniform downsize matched to the SAME drawdown:
        s = abs(dd) / abs(base_dd) if base_dd else 0
        uni_ret = s * base_ret
        delta = ret - uni_ret
        win = "CAP WINS" if delta > 0.5 else ("~tie" if abs(delta) <= 0.5 else "downsize wins")
        print(f"  {cap:>6.1f}%{ret:>+9.1f}{dd:>9.1f}{mar:>6.2f}   uniform@sameDD {uni_ret:+7.1f}%  "
              f"=> {win} ({delta:+.1f}%)")


def main():
    df = load()
    print(f"trades: {len(df)}  (non-compounded, risk-weighted; uniform-downsize MAR is scale-invariant)")
    report(df, "WHOLE PERIOD 2018-2026")
    report(df[df["entry_dt"] < IS_END].reset_index(drop=True), "IN-SAMPLE 2018-2022")
    report(df[df["entry_dt"] >= IS_END].reset_index(drop=True), "OUT-OF-SAMPLE 2023-2026")
    print("\nVerdict logic: MAR(cap) > MAR(baseline) AND 'CAP WINS' in BOTH IS and OOS")
    print("=> exposure cap genuinely beats just trading smaller. Otherwise: just size down.")


if __name__ == "__main__":
    main()
