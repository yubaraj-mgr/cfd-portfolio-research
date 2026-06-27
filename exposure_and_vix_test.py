#!/usr/bin/env python3
"""
Two real "manage the losers" levers, tested honestly:

A) VIX REGIME FILTER (external data) — does a risk-off / high-VIX environment
   predict negative expectancy? Uses YESTERDAY's VIX close (no lookahead).
   Robust only if negative in BOTH IS (<2023) and OOS (>=2023).

B) EXPOSURE CAP — cap total simultaneous open RISK% (your strategies stack, so
   one bad swing can hit 8 correlated positions at once). Event-driven, causal.
   Does it cut max drawdown without killing return? IS + OOS drawdown reported.
"""
from pathlib import Path
import numpy as np
import pandas as pd

import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

ROOT = Path(__file__).resolve().parent
VIX_CSV = Path(r"C:\Users\yubar\AppData\Local\Temp\claude\C--Users-yubar-Documents-Codex-2026-06-20-files-mentioned-by-the-user-new\b5deec8a-cf6a-4829-90dd-2e8cd65a1eff\scratchpad\vix_cboe.csv")
IS_END = pd.Timestamp("2023-01-01")


def load_trades():
    df = pd.read_csv(ROOT / "regime_pause_trades.csv", parse_dates=["entry_dt", "exit_dt"])
    df["risk_pct"] = df["module"].map(MODULE_RISK_PCT).fillna(1.0)
    return df


def attach_vix(df):
    v = pd.read_csv(VIX_CSV)
    v["vdate"] = pd.to_datetime(v["DATE"], format="%m/%d/%Y")
    v = v.sort_values("vdate")
    v["avail"] = v["vdate"] + pd.Timedelta(days=1)          # close of day D usable from D+1
    v = v[["avail", "CLOSE"]].rename(columns={"CLOSE": "vix"})
    df = df.sort_values("entry_dt")
    out = pd.merge_asof(df, v, left_on="entry_dt", right_on="avail", direction="backward")
    return out


def part_a(df):
    print("\n" + "=" * 78)
    print("A) VIX REGIME — is there a risk-off environment with NEGATIVE expectancy?")
    print("=" * 78)
    df = df.dropna(subset=["vix"]).copy()
    is_m = df["entry_dt"] < IS_END
    print(f"  VIX coverage: {df['vix'].notna().mean()*100:.0f}% of trades | "
          f"range {df['vix'].min():.1f}-{df['vix'].max():.1f}  base avgR "
          f"IS {df.loc[is_m,'r_net'].mean():+.3f} / OOS {df.loc[~is_m,'r_net'].mean():+.3f}")
    bins = [0, 15, 20, 25, 30, 100]
    lab = ["calm<15", "15-20", "20-25", "25-30", "stress>30"]
    df["vbin"] = pd.cut(df["vix"], bins, labels=lab)
    print("\n  POOLED — avg R by VIX regime (IS vs OOS):")
    print(f"  {'regime':>10}{'n_IS':>7}{'avgR_IS':>9}{'n_OOS':>7}{'avgR_OOS':>10}")
    for b in lab:
        m = df["vbin"] == b
        ris, roos = df.loc[m & is_m, "r_net"], df.loc[m & ~is_m, "r_net"]
        if len(ris) and len(roos):
            print(f"  {b:>10}{len(ris):>7}{ris.mean():>+9.3f}{len(roos):>7}{roos.mean():>+10.3f}")

    print("\n  Robust NEGATIVE-expectancy VIX bins per strategy (neg in BOTH IS & OOS, n_IS>=25 n_OOS>=15):")
    hits = 0
    for mod, g in df.groupby("module"):
        gm = g["entry_dt"] < IS_END
        for b in lab:
            mm = g["vbin"] == b
            ris, roos = g.loc[mm & gm, "r_net"], g.loc[mm & ~gm, "r_net"]
            if len(ris) >= 25 and len(roos) >= 15 and ris.mean() < 0 and roos.mean() < 0:
                print(f"    {mod} [VIX {b}]: IS {ris.mean():+.3f}R (n{len(ris)}) | OOS {roos.mean():+.3f}R (n{len(roos)})")
                hits += 1
    if not hits:
        print("    NONE — no strategy has a robust negative-expectancy VIX regime.")

    print("\n  END-TO-END: skip all trades with yesterday's VIX > T  (pooled):")
    print(f"  {'T':>5}{'IS_kept':>9}{'OOS_kept':>9}{'IS_removed':>11}{'OOS_removed':>12}{'%skip':>7}")
    for T in [20, 25, 30, 35, 40]:
        keep = df["vix"] <= T
        kis = df.loc[keep & is_m, "r_net"].sum(); koos = df.loc[keep & ~is_m, "r_net"].sum()
        ris = df.loc[~keep & is_m, "r_net"].sum(); roos = df.loc[~keep & ~is_m, "r_net"].sum()
        print(f"  {T:>5}{kis:>+9.0f}{koos:>+9.0f}{ris:>+11.0f}{roos:>+12.0f}{(~keep).mean()*100:>6.1f}%")
    print("  (removed R POSITIVE => the filter throws away PROFIT; removed R negative => filter helps)")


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


def dd_pct(eq):
    e = eq.values
    return float((e / np.maximum.accumulate(e) - 1).min() * 100)


def part_b(df):
    print("\n" + "=" * 78)
    print("B) EXPOSURE CAP — cap total simultaneous open RISK%  (does it cut drawdown?)")
    print("=" * 78)
    print(f"  {'cap':>7}{'n_taken':>9}{'return%':>11}{'maxDD%':>9}{'IS_DD%':>9}{'OOS_DD%':>9}{'CAGR%':>9}")
    for cap in [1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 10.0, 999.0]:
        taken = df if cap >= 999 else df[cap_select(df, cap)]
        eq = pbf.portfolio_equity(taken, 3000, 1.0)
        st = pbf.compute_stats(taken, eq, 3000)
        eq2 = eq.copy(); eq2["exit_dt"] = pd.to_datetime(eq2["exit_dt"])
        is_dd = dd_pct(eq2.loc[eq2["exit_dt"] < IS_END, "equity"]) if (eq2["exit_dt"] < IS_END).any() else 0
        oos_dd = dd_pct(eq2.loc[eq2["exit_dt"] >= IS_END, "equity"]) if (eq2["exit_dt"] >= IS_END).any() else 0
        tag = "baseline" if cap >= 999 else f"{cap:.1f}%"
        print(f"  {tag:>7}{len(taken):>9}{st['total_return_pct']:>+11.0f}{st['max_dd_pct']:>9.1f}"
              f"{is_dd:>9.1f}{oos_dd:>9.1f}{st['cagr_pct']:>9.1f}")
    print("  return% is compounded (explosive — relative only). Watch maxDD% vs baseline at each cap.")


def main():
    df = load_trades()
    print(f"trades: {len(df)}")
    df = attach_vix(df)
    part_a(df)
    part_b(df)


if __name__ == "__main__":
    main()
