# -*- coding: utf-8 -*-
"""WHERE does the live book earn its R, by session and by time-inside-session?

User ask (2026-07-11): "run our live engine backtest and find out which session they
work the best and around what time - first 1-3 hours, mid, or at the end."

DESCRIPTIVE analytics on the frozen mini-v5 deep trades (the live book's own source-of-
truth backtest, research/stop_audit/ref_mini_v5_deep_trades.csv) - NOT a filter hunt.
Hour-FILTERING is a settled null ([[monthly-bias-null]]: skip-bad-hours rank-corr -0.25
train->fwd; the NY-session hunt nulled too). So: measure and report honestly, and
year-block-check any pattern before anyone is tempted to gate on it.

Timezone: entry_dt is SERVER time = GMT+2/+3 NY-DST-aligned (verified in tz_probe.py).
Converted to UTC with session_box.server_to_utc, then tagged with the LuxAlgo session
windows + an EXCLUSIVE UTC partition (Asia 00-07, London 07-13, LDN+NY overlap 13-16,
NY-after 16-22, Late 22-24) so buckets do not double count.

Run: PYTHONUTF8=1 python research/sessions/live_book_session_audit.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
from research.sessions.session_box import SESSIONS, server_to_utc  # noqa: E402

REF = ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv"

# exclusive UTC-hour partition (classic FX day, no double counting)
PARTS = [("Asia", 0, 7), ("London", 7, 13), ("LDN+NY", 13, 16), ("NY-late", 16, 22), ("Off", 22, 24)]


def pf(r):
    dn = -r[r <= 0].sum()
    return (r[r > 0].sum() / dn) if dn > 0 else np.inf


def main():
    t = pd.read_csv(REF, parse_dates=["entry_dt", "exit_dt"])
    t["utc"] = server_to_utc(t["entry_dt"])
    t["uh"] = t["utc"].dt.hour + t["utc"].dt.minute / 60.0
    t["y"] = t["exit_dt"].dt.year
    t["part"] = "Off"
    for name, a, b in PARTS:
        m = (t["uh"] >= a) & (t["uh"] < b)
        t.loc[m, "part"] = name

    # LuxAlgo session tags (overlapping) + hours-into-session
    for s in SESSIONS:
        if s["name"] == "ny_equity":
            continue
        a = int(s["start"][:2]) + int(s["start"][2:]) / 60.0
        b = int(s["end"][:2]) + int(s["end"][2:]) / 60.0
        if a < b:
            m = (t["uh"] >= a) & (t["uh"] < b)
            hin = t["uh"] - a
        else:  # wraps midnight (sydney)
            m = (t["uh"] >= a) | (t["uh"] < b)
            hin = np.where(t["uh"] >= a, t["uh"] - a, t["uh"] + 24 - a)
        t[f"in_{s['name']}"] = m
        t[f"hin_{s['name']}"] = np.where(m, hin, np.nan)

    print(f"live book = frozen mini v5 deep trades: {len(t):,} trades "
          f"{t.entry_dt.min().date()}..{t.entry_dt.max().date()}\n")

    # ---- 0. entry-clock mechanics: is the module even free to choose its hour? ----
    print("=== ENTRY-CLOCK per module (top-3 UTC entry hours; % = concentration) ===")
    for mod, g in t.groupby("module"):
        vc = g["utc"].dt.hour.value_counts(normalize=True).sort_values(ascending=False)
        top = "  ".join(f"{h:02d}Z:{100*p:.0f}%" for h, p in vc.head(3).items())
        tag = "CLOCK-BOUND" if vc.iloc[0] > 0.5 else ("free" if vc.iloc[0] < 0.2 else "clustered")
        print(f"  {mod:<24} n={len(g):>5}  {top:<28} {tag}")

    # ---- 1. module x exclusive session partition ----
    print("\n=== MODULE x SESSION (exclusive UTC partition) - avgR (n) | ALL years ===")
    hdr = "".join(f"{p[0]:>14}" for p in PARTS)
    print(f"  {'module':<24}{hdr}")
    for mod, g in t.groupby("module"):
        cells = []
        for name, _, _ in PARTS:
            gg = g[g.part == name]
            cells.append(f"{gg.r_net.mean():+.2f}({len(gg):>4})" if len(gg) >= 5 else f"{'-':>10}")
        print(f"  {mod:<24}" + "".join(f"{c:>14}" for c in cells))

    # book-level
    print("\n=== WHOLE BOOK by exclusive partition ===")
    for name, _, _ in PARTS:
        gg = t[t.part == name]
        if not len(gg):
            continue
        print(f"  {name:<8} n={len(gg):>6}  sumR={gg.r_net.sum():>+8.1f}  avgR={gg.r_net.mean():+.3f}  "
              f"PF={pf(gg.r_net):.2f}  win={100*(gg.r_net>0).mean():.0f}%")

    # ---- 2. inside-session thirds: open (first 3h) / mid / close (last 3h) ----
    print("\n=== INSIDE-SESSION TIMING (LuxAlgo windows, overlapping): open/mid/close thirds ===")
    print("    (answers: first 1-3 hours, mid, or end?)")
    for s in ["tokyo", "london", "newyork"]:
        dur = 9.0
        sub = t[t[f"in_{s}"]]
        if len(sub) < 30:
            continue
        h = sub[f"hin_{s}"]
        b = pd.cut(h, [0, 3, dur - 3, dur], labels=["open0-3h", "mid", "last3h"], include_lowest=True)
        print(f"  -- {s} (n={len(sub)}) --")
        for lab, gg in sub.groupby(b, observed=True):
            print(f"     {lab:<9} n={len(gg):>5}  sumR={gg.r_net.sum():>+8.1f}  avgR={gg.r_net.mean():+.3f}  PF={pf(gg.r_net):.2f}")

    # ---- 3. book by UTC hour (the raw histogram) ----
    print("\n=== BOOK avgR by UTC entry hour (n>=80 only) ===")
    for h, gg in t.groupby(t["utc"].dt.hour):
        if len(gg) < 80:
            continue
        bar = "#" * int(max(0, round(20 * (gg.r_net.mean() + 0.2))))
        print(f"  {h:02d}Z n={len(gg):>5} avgR={gg.r_net.mean():+.3f} sumR={gg.r_net.sum():>+8.1f} {bar}")

    # ---- 4. STABILITY: does the 'best window' repeat across year blocks? ----
    print("\n=== STABILITY of partition ranking across blocks (<=2022 / 23-24 / >=2025) ===")
    print("    (a real timing effect must keep its sign & rank; [[monthly-bias-null]] says it won't)")
    for name, _, _ in PARTS:
        gg = t[t.part == name]
        if len(gg) < 60:
            continue
        a = gg[gg.y <= 2022].r_net
        b = gg[(gg.y >= 2023) & (gg.y <= 2024)].r_net
        c = gg[gg.y >= 2025].r_net
        f = lambda r: f"{r.mean():+.3f}(n{len(r)})" if len(r) >= 10 else "   -   "
        print(f"  {name:<8} train {f(a):>15}  test {f(b):>15}  fwd {f(c):>15}")

    # per-module stability for the biggest module (gold reclaim) by partition
    print("\n=== XAUUSD_EMA20_Reclaim partition stability (the 95%-of-P&L module) ===")
    g = t[t.module == "XAUUSD_EMA20_Reclaim"]
    for name, _, _ in PARTS:
        gg = g[g.part == name]
        if len(gg) < 40:
            continue
        a = gg[gg.y <= 2022].r_net
        b = gg[(gg.y >= 2023) & (gg.y <= 2024)].r_net
        c = gg[gg.y >= 2025].r_net
        f = lambda r: f"{r.mean():+.3f}(n{len(r)})" if len(r) >= 10 else "   -   "
        print(f"  {name:<8} train {f(a):>15}  test {f(b):>15}  fwd {f(c):>15}")


if __name__ == "__main__":
    main()
