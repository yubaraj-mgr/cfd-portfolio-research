"""Data-quality check (2026-07-05, follow-up to DEEP_DATA_MANIFEST.md):

EQ_Friday_Long — USTEC leg vs the 54-business-day hole in USTEC.a (2023-08-25..11-10).

Facts established from source:
  * The sleeve reads H1 RESAMPLED to calendar-daily (research/new_portfolio_dollar_curve.py
    friday(); mirrored by src/strategy/sleeves_live.py). It does NOT read the Daily file,
    so research/dukascopy/data/USTEC.a_Daily_repaired.csv is NOT in its path; the H1 hole
    is unrepaired.
  * ret = next-available-daily-row close - Friday close. Over a data hole the "next row"
    is the first bar after the hole, so a Friday sitting at the hole edge books the whole
    missing period as one trade. exit_dt is HARDCODED entry+3 days, so such a trade is
    disguised as a normal weekend hold in the ledger.
  * EQ_Friday_Long was CUT in the mini flip 2026-07-04 (module_meta.CUT_MODULES) — no
    live exposure. This check corrects the recorded validation evidence only.

This script reproduces friday() verbatim on the deep data, flags every trade whose true
span exceeds 5 calendar days, quantifies the hole's contribution, and re-states the
USTEC leg's headline numbers with dirty evidence removed (synth 2011-12 + hole-affected).

Run: PYTHONUTF8=1 python research/data_quality/eq_friday_ustec_hole.py
"""
import importlib.util
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def _imp(name, rel):
    s = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


H = _imp("dh", "research/dukascopy/drought_hunt_helpers.py")

SPREADS = {"US500.a": 0.5, "USTEC.a": 1.5}   # verbatim friday() call site
HOLE_LO, HOLE_HI = pd.Timestamp("2023-08-20"), pd.Timestamp("2023-11-15")


def friday_leg(sym):
    """Verbatim new_portfolio_dollar_curve.friday() inner fri(), plus true-span audit
    columns (true_exit_dt = the daily row the return is actually measured to)."""
    spr = SPREADS[sym]
    d = H.load_h1(sym).set_index("dt")
    dd = pd.DataFrame({"close": d["close"].resample("1D").last(),
                       "atr": d["atr14"].resample("1D").last()}).dropna()
    dd["ret"] = dd["close"].diff().shift(-1)
    dd["true_exit_dt"] = pd.Series(dd.index, index=dd.index).shift(-1)
    dd["exit_close"] = dd["close"].shift(-1)
    dd = dd[dd.index.dayofweek == 4].dropna(subset=["ret", "atr"])
    out = pd.DataFrame({"symbol": sym, "entry_dt": dd.index,
                        "ledger_exit_dt": dd.index + pd.Timedelta(days=3),
                        "true_exit_dt": dd["true_exit_dt"].values,
                        "entry_close": dd["close"].values,
                        "exit_close": dd["exit_close"].values,
                        "atr": dd["atr"].values,
                        "r_net": dd["ret"].values / dd["atr"].values
                                 - spr / dd["atr"].values})
    out["span_days"] = (out["true_exit_dt"] - out["entry_dt"]).dt.days
    return out.reset_index(drop=True)


print("=" * 100)
print("EQ_Friday_Long — true trade spans on deep Dukascopy data (H1 resampled to daily)")
print("=" * 100)
for sym in ("US500.a", "USTEC.a"):
    t = friday_leg(sym)
    r = t["r_net"]
    print(f"\n{sym}: N={len(t)} sumR={r.sum():+.1f} "
          f"(span: 3d={int((t.span_days == 3).sum())}, 4d={int((t.span_days == 4).sum())}, "
          f"5d={int((t.span_days == 5).sum())}, >5d={int((t.span_days > 5).sum())})")
    bad = t[t.span_days > 5]
    if len(bad):
        print("  FABRICATED/hole-spanning trades (true span > 5 calendar days):")
        for _, b in bad.iterrows():
            print(f"    entry {b.entry_dt.date()} -> ledger exit {b.ledger_exit_dt.date()} "
                  f"but TRUE exit {b.true_exit_dt.date()} ({b.span_days}d): "
                  f"{b.entry_close:.1f} -> {b.exit_close:.1f}, atr={b.atr:.1f}, "
                  f"r_net={b.r_net:+.2f}R")
    else:
        print("  no trade spans more than 5 calendar days — no fabricated hold")

    if True:
        # evidence quality re-statement (both legs; hole applies to USTEC only)
        synth = t[t.entry_dt < "2013-01-01"]                     # manifest SYNTH 2011-12
        hole = t[t.span_days > 5]
        edge = t[(t.entry_dt >= HOLE_LO) & (t.entry_dt <= HOLE_HI)]
        clean = t[(t.entry_dt >= "2013-01-01") & (t.span_days <= 5)]
        print(f"\n  {sym} leg evidence re-statement:")
        print(f"    as-validated (full)      : N={len(t):4d} sumR={t.r_net.sum():+7.1f}")
        print(f"    synth-2011/12 entries    : N={len(synth):4d} sumR={synth.r_net.sum():+7.1f} (ATR from zero-range bars)")
        print(f"    hole-spanning trades     : N={len(hole):4d} sumR={hole.r_net.sum():+7.1f}")
        print(f"    trades near hole (audit) : N={len(edge):4d} "
              f"{[str(x.date()) for x in edge.entry_dt]}")
        print(f"    CLEAN (2013+, real spans): N={len(clean):4d} sumR={clean.r_net.sum():+7.1f} "
              f"avg={clean.r_net.mean():+.3f} win={float((clean.r_net > 0).mean() * 100):.1f}%")
        dr = clean[(clean.entry_dt >= "2013-01-01") & (clean.entry_dt < "2018-01-01")]
        mo = clean[clean.entry_dt >= "2018-01-01"]
        print(f"    clean drought 13-17      : N={len(dr):4d} sumR={dr.r_net.sum():+7.1f}")
        print(f"    clean modern 2018+       : N={len(mo):4d} sumR={mo.r_net.sum():+7.1f}")
        if sym == "USTEC.a":
            # how many Fridays of evidence the hole simply deletes
            holes_missing = pd.date_range("2023-08-25", "2023-11-10", freq="W-FRI")
            print(f"    Fridays deleted by hole  : {len(holes_missing)} "
                  f"({holes_missing[0].date()}..{holes_missing[-1].date()})")
