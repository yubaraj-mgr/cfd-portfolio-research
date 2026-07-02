#!/usr/bin/env python
"""REVIEW CHECK 3: Version B entry-bar same-bar-benefit probe.

On a Version-B entry bar the engine skips open-gap checks but D2 still arms
+1R / +1.5R / +3R off the FULL H1 bar extreme. If the H1 extreme occurred in
M15 candles BEFORE the trigger candle, the engine may grant a favorable arm
(BE, partial fill, time-stop suppression) from PRE-ENTRY prices -- an
anti-pessimistic ambiguity. Quantify: for each B trade, was any favorable
level (entry+1R/+1.5R/+3R) reached by the H1 bar extreme but NOT by any M15
candle from the trigger candle onward?
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine as E  # noqa: E402


def probe(sym: str, stem: str) -> None:
    trades = pd.read_csv(Path(__file__).resolve().parents[1] / "out" / stem,
                         parse_dates=["dt_signal", "dt_entry", "dt_exit"])
    sd = E.load_symbol(sym)
    h1 = sd["h1"]
    m15 = E.load_m15(sym)
    dtix = {pd.Timestamp(t): k for k, t in enumerate(h1["dt"])}
    mdt = m15["dt"].values

    n_affected = {1.0: 0, 1.5: 0, 3.0: 0}
    n_win_ok = 0
    for _, t in trades.iterrows():
        i = dtix[pd.Timestamp(t["dt_signal"])]
        j = i + 1                                   # entry bar
        side = 1 if t["side"] == "long" else -1
        e = t["entry"]; sdist = t["stop_dist"]
        tc = np.datetime64(pd.Timestamp(t["dt_signal"]) + pd.Timedelta(hours=1))
        # sanity: B entry must land inside (tc, tc+1h]
        ed = pd.Timestamp(t["dt_entry"])
        assert np.datetime64(ed) > tc and np.datetime64(ed) <= tc + np.timedelta64(1, "h"), \
            f"B entry outside window: {t['dt_signal']} -> {ed}"
        n_win_ok += 1
        # M15 candles of the entry hour
        i0 = np.searchsorted(mdt, tc, side="left")
        seg = m15.iloc[i0: i0 + 8]
        seg = seg[seg["dt"].values < tc + np.timedelta64(1, "h")]
        # trigger candle = the one whose CLOSE time == dt_entry
        trig_open = np.datetime64(ed - pd.Timedelta(minutes=15))
        post = seg[seg["dt"].values >= trig_open]
        if not len(post):
            continue
        post_fav = float(post["h"].max()) if side > 0 else float(post["l"].min())
        h1fav = float(h1["h"].iloc[j]) if side > 0 else float(h1["l"].iloc[j])
        for mult in (1.0, 1.5, 3.0):
            lvl = e + side * mult * sdist
            engine_arms = (h1fav - lvl) * side >= 0
            honest_arms = (post_fav - lvl) * side >= 0
            if engine_arms and not honest_arms:
                n_affected[mult] += 1
    print(f"-> {sym}: {len(trades)} B trades, entry-window sanity ok={n_win_ok}")
    print(f"   pre-entry-only favorable arms:  +1R: {n_affected[1.0]}   "
          f"+1.5R: {n_affected[1.5]}   +3R: {n_affected[3.0]}")


if __name__ == "__main__":
    probe("US500", "trades_US500_B_CM1_0.25pct.csv")
    probe("NAS100", "trades_NAS100_B_CM1_0.25pct.csv")
