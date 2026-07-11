# -*- coding: utf-8 -*-
"""Per-module WIN/LOSS anatomy by session + time bucket, on the live book's own trades.

User ask (2026-07-11): "check what session we're mostly winning on and what session/time
we're losing most of our trades - each strategy individually."

Frame it right for a FAT-TAIL book (18% win rate): losses outnumber wins EVERYWHERE by
design. What matters is WHERE the win-R is earned vs WHERE the loss-R bleeds, per module.
For each module x exclusive session partition (verified clock, tz_probe):
    n, win%, winR (sum of positive R), lossR (sum of negative R), net, and each
    partition's SHARE of the module's total win-R and loss-R.
Plus each module's best/worst 3h UTC bucket (n>=25) so 'what time' is answered too.

DESCRIPTIVE ONLY - hour gates are a settled null ([[monthly-bias-null]]); the companion
stability check lives in live_book_session_audit.py.

Run: PYTHONUTF8=1 python research/sessions/module_winloss_by_session.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
from research.sessions.session_box import server_to_utc  # noqa: E402

REF = ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv"
PARTS = [("Asia", 0, 7), ("London", 7, 13), ("LDN+NY", 13, 16), ("NY-late", 16, 22), ("Off", 22, 24)]


def main():
    t = pd.read_csv(REF, parse_dates=["entry_dt", "exit_dt"])
    t["utc"] = server_to_utc(t["entry_dt"])
    t["uh"] = t["utc"].dt.hour + t["utc"].dt.minute / 60.0
    t["part"] = "Off"
    for name, a, b in PARTS:
        t.loc[(t["uh"] >= a) & (t["uh"] < b), "part"] = name
    t["h3"] = (t["utc"].dt.hour // 3) * 3          # 3h UTC buckets: 00,03,06,...,21

    order = (t.groupby("module")["r_net"].sum().sort_values(ascending=False)).index
    for mod in order:
        g = t[t.module == mod]
        wr = g[g.r_net > 0]["r_net"]
        lr = g[g.r_net <= 0]["r_net"]
        print(f"\n================ {mod}  (n={len(g)}, win {100*(g.r_net>0).mean():.0f}%, "
              f"net {g.r_net.sum():+.0f}R = wins +{wr.sum():.0f}R / losses {lr.sum():.0f}R) ================")
        print(f"  {'session':<9}{'n':>6}{'win%':>6}{'winR':>9}{'lossR':>9}{'net':>8}{'%ofWins':>9}{'%ofLoss':>9}")
        for name, _, _ in PARTS:
            gg = g[g.part == name]
            if len(gg) < 5:
                continue
            w = gg[gg.r_net > 0]["r_net"].sum()
            l = gg[gg.r_net <= 0]["r_net"].sum()
            print(f"  {name:<9}{len(gg):>6}{100*(gg.r_net>0).mean():>6.0f}{w:>+9.1f}{l:>+9.1f}"
                  f"{gg.r_net.sum():>+8.1f}{100*w/max(wr.sum(),1e-9):>8.0f}%{100*l/min(lr.sum(),-1e-9):>8.0f}%")
        # best / worst 3h bucket
        rows = []
        for h, gg in g.groupby("h3"):
            if len(gg) >= 25:
                rows.append((h, len(gg), gg.r_net.mean(), gg.r_net.sum()))
        if rows:
            best = max(rows, key=lambda r: r[2]); worst = min(rows, key=lambda r: r[2])
            print(f"  best 3h : {best[0]:02d}-{best[0]+3:02d}Z  avgR {best[2]:+.2f} (n={best[1]}, sum {best[3]:+.0f}R)")
            print(f"  worst 3h: {worst[0]:02d}-{worst[0]+3:02d}Z  avgR {worst[2]:+.2f} (n={worst[1]}, sum {worst[3]:+.0f}R)")

    # book roll-up: where do ALL wins / ALL losses live?
    print("\n================ WHOLE BOOK: where the win-R and loss-R live ================")
    W = t[t.r_net > 0].groupby("part")["r_net"].sum()
    L = t[t.r_net <= 0].groupby("part")["r_net"].sum()
    print(f"  {'session':<9}{'winR':>10}{'%wins':>7}{'lossR':>10}{'%loss':>7}{'net':>9}")
    for name, _, _ in PARTS:
        w, l = W.get(name, 0.0), L.get(name, 0.0)
        print(f"  {name:<9}{w:>+10.1f}{100*w/W.sum():>6.0f}%{l:>+10.1f}{100*l/L.sum():>6.0f}%{w+l:>+9.1f}")


if __name__ == "__main__":
    main()
