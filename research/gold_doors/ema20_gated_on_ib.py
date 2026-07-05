# -*- coding: utf-8 -*-
"""User idea (2026-07-06): turn EMA20_Reclaim ON/OFF based on InsideBreakout's state (EMA20 loses
-145% when IB is co-losing, so gate it off then). This is GATE-A applied to EMA20-on-IB. Test:
  (1) EMA20 ungated vs GATE-A-on-IB (ON iff IB's last CLOSED trade was a win) - in-sample seduction;
  (2) 3-block holdout (train<=2022 | test 23-24 | fwd>=2025) - does removing the co-loss bucket
      PERSIST, or is it the same n=1 hindsight?
  (3) whole GOLD book (IB always-on + gated EMA20) vs baseline vs the honest benchmark: EMA20 trimmed
      to the SAME avg exposure by STATIC sizing (does the switch beat a flat dial?).
No-lookahead: gate state uses only IB exits strictly before each EMA20 entry."""
import pathlib
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "mini_v5"))
from build_pressure import assemble

d = assemble()
d["entry_dt"] = pd.to_datetime(d["entry_dt"]); d["exit_dt"] = pd.to_datetime(d["exit_dt"])
d = d[pd.notna(d.r_net)].copy(); d["wR"] = d.risk_pct * d.r_net
IB = d[d.module == "XAUUSD_InsideBreakout"].sort_values("exit_dt").reset_index(drop=True)
EM = d[d.module == "XAUUSD_EMA20_Reclaim"].sort_values("entry_dt").reset_index(drop=True)
EM["yr"] = EM.exit_dt.dt.year

ib_ex = IB.exit_dt.values; ib_win = (IB.r_net > 0).values
j = np.searchsorted(ib_ex, EM.entry_dt.values, side="left") - 1
EM["on"] = np.where(j >= 0, ib_win[np.clip(j, 0, len(ib_win) - 1)], True)   # ON iff IB last close a win


def rd(x):
    if len(x) == 0:
        return 0.0, 0.0
    eq = np.cumsum(np.r_[0.0, x.sort_values("exit_dt").wR.values])
    return x.wR.sum(), float((eq[1:] - np.maximum.accumulate(eq)[1:]).min())


def line(tag, x):
    r, dd = rd(x)
    print(f"  {tag:30} n={len(x):5}  ret={r:7.1f}%  DD={dd:7.1f}%  MAR={r/abs(dd) if dd<0 else 9.99:5.2f}")


print("(1) EMA20 alone: ungated vs GATE-A-on-IB")
line("EMA20 ungated", EM)
line("EMA20 gated (IB last a win)", EM[EM.on])
f = EM[EM.on].risk_pct.sum() / EM.risk_pct.sum()
print(f"     gate keeps {100*EM.on.mean():.0f}% of EMA20 trades ({100*f:.0f}% of its risk)")

print("\n(2) 3-BLOCK HOLDOUT on the gated EMA20 (does the co-loss removal persist?)")
for tag, sub in [("EMA20 ungated", EM), ("EMA20 gated", EM[EM.on])]:
    tr = sub[sub.yr <= 2022]; te = sub[(sub.yr >= 2023) & (sub.yr <= 2024)]; fw = sub[sub.yr >= 2025]
    print(f"  {tag:14} train avgR={tr.r_net.mean():+.3f} | test avgR={te.r_net.mean():+.3f} | fwd avgR={fw.r_net.mean():+.3f}")
# does gating help each block's return vs ungated?
for nm, a, b in [("train<=22", 2000, 2022), ("test23-24", 2023, 2024), ("fwd25-26", 2025, 2026)]:
    u = EM[(EM.yr >= a) & (EM.yr <= b)]; gt = EM[(EM.yr >= a) & (EM.yr <= b) & EM.on]
    ur, _ = rd(u); gr, _ = rd(gt)
    print(f"    {nm}: ungated wR {ur:7.1f}%  ->  gated wR {gr:7.1f}%  (delta {gr-ur:+.1f}%)")

print("\n(3) WHOLE GOLD BOOK: baseline vs gated-EMA20 vs STATIC EMA20 trim (same avg exposure)")
line("IB + EMA20 (baseline)", pd.concat([IB, EM]))
line("IB + EMA20[gated on IB]", pd.concat([IB, EM[EM.on]]))
em_static = EM.copy(); em_static["wR"] = em_static["wR"] * f    # flat-trim EMA20 to the gate's exposure
line(f"IB + EMA20 x{f:.2f} (STATIC trim)", pd.concat([IB, em_static]))
print("\n  READ: if the gate's fwd-block delta is ~0/negative (co-loss removal doesn't persist) and the")
print("  STATIC-trim book matches/beats the gated book, it's GATE-A again = n=1, static wins. If the")
print("  gate's advantage holds in the fwd block AND beats static, it's worth the OOS 2-drought test.")
