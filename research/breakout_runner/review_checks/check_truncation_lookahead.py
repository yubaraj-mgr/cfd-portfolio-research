#!/usr/bin/env python
"""REVIEW CHECK 1: truncation lookahead test.

For sampled H1 bars i (signals and non-signals), rebuild the entire signal stack
using ONLY data available at the signal close (h1[:i+1], d1 with close_time<=tc,
h4 resampled from the truncated h1) and confirm every score and the final
signal flag at i are IDENTICAL to the full-data run. Any difference = lookahead.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine as E  # noqa: E402

KEYS = ("sig_l", "sig_s", "bull", "bear", "chop", "comp_l", "comp_s",
        "exp_l", "exp_s", "fake_l", "fake_s")


def check_symbol(sym: str, n_sig_samples: int = 12, n_rand_samples: int = 8,
                 seed: int = 7) -> int:
    rng = np.random.default_rng(seed)
    p = E.Params()
    sd = E.load_symbol(sym)
    sg = E.compute_signals(sd, p)
    n = sg["n"]
    sig_idx = np.where(sg["sig_l"] | sg["sig_s"])[0]
    # sample signal bars and random valid later bars
    picks = []
    if len(sig_idx):
        picks += list(rng.choice(sig_idx, size=min(n_sig_samples, len(sig_idx)),
                                 replace=False))
    lo = max(2000, n // 10)
    picks += list(rng.integers(lo, n, size=n_rand_samples))
    picks = sorted(set(int(i) for i in picks))

    h1 = sd["h1"]; d1 = sd["d1"]
    bad = 0
    for i in picks:
        tc = h1["dt"].iloc[i] + pd.Timedelta(hours=1)
        h1t = h1.iloc[: i + 1].reset_index(drop=True)
        d1t = d1[d1["close_time"] <= tc].reset_index(drop=True).copy()
        # rebuild D1 EMA on truncated data (EMA is forward-recursive, so values
        # at past bars must be identical -- and they must be, or D1 leaks)
        d1t["ema200"] = d1t["c"].ewm(span=200, adjust=False, min_periods=200).mean()
        sdt = {"sym": sym, "h1": h1t, "d1": d1t, "h4": E.build_h4(h1t),
               "spread_cm1": sd["spread_cm1"][: i + 1]}
        sgt = E.compute_signals(sdt, p)
        diffs = []
        for k in KEYS:
            a = sg[k][i]; b = sgt[k][i]
            if bool(a != b) if k.startswith("sig") else int(a) != int(b):
                diffs.append(f"{k}: full={a} trunc={b}")
        # also the raw range + ATR that drive entry/stop
        for k in ("rh", "rl", "atr"):
            a, b = sg[k][i], sgt[k][i]
            if not (np.isnan(a) and np.isnan(b)) and abs(a - b) > 1e-9:
                diffs.append(f"{k}: full={a} trunc={b}")
        if diffs:
            bad += 1
            print(f"  [LOOKAHEAD?] {sym} i={i} dt={h1['dt'].iloc[i]} -> "
                  + "; ".join(diffs))
    tag = "OK" if bad == 0 else "FAIL"
    print(f"-> {sym}: {len(picks)} truncation samples, {bad} mismatches [{tag}]")
    return bad


def main() -> None:
    total = 0
    for sym in ("XAUUSD", "US500", "USDJPY"):
        total += check_symbol(sym)
    print(f"-> TOTAL mismatches: {total} "
          + ("(no lookahead detected)" if total == 0 else "(LOOKAHEAD FOUND)"))


if __name__ == "__main__":
    main()
