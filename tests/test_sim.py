"""
Unit tests for sim() — the bar-by-bar trade simulator (ROADMAP.md Step 4a).

Tests the ACTUAL behavior of portfolio_backtest_full.sim() against hand-built
toy data: entry on the next bar's open, SL/TP price math, same-bar SL-wins,
timeout, and allow_overlap gating.

Runnable two ways:
    python tests/test_sim.py        # standalone (no pytest required)
    pytest tests/test_sim.py        # once pytest is installed
"""

import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import portfolio_backtest_full as pbf  # noqa: E402

EPS = 1e-9


def make_h1(opens, highs, lows, closes, start="2024-01-01"):
    """Build an H1 DataFrame with the columns sim() reads (dt, OHLC)."""
    n = len(opens)
    dt = pd.date_range(start, periods=n, freq="h")
    return pd.DataFrame(
        {"dt": dt, "open": opens, "high": highs, "low": lows, "close": closes}
    )


def signal_at(n, *indices):
    """Boolean Series of length n, True only at the given positions."""
    s = pd.Series([False] * n)
    for i in indices:
        s.iloc[i] = True
    return s


def test_entry_on_next_open_and_tp():
    # Signal fires on closed bar 5 -> entry on bar 6's OPEN. TP hit on bar 7.
    o = [100, 100, 100, 100, 100, 100, 100, 101, 101]
    h = [101, 101, 101, 101, 101, 101, 101, 103, 101]
    l = [99, 99, 99, 99, 99, 99, 99, 100, 99]
    c = [100, 100, 100, 100, 100, 100, 100, 101, 100]
    hh = make_h1(o, h, l, c)
    sig = signal_at(len(hh), 5)

    trades = pbf.sim(hh, sig, side=1, stop_fn=lambda r: 1.0, target_r=2.0,
                     max_hold=0, symbol="TEST.a", module="M")

    assert len(trades) == 1
    t = trades[0]
    assert t["side"] == "long"
    assert t["entry_dt"] == hh.iloc[6]["dt"]      # entry on bar 6, not bar 5
    assert abs(t["entry_px"] - 100.0) < EPS       # bar 6 OPEN
    assert abs(t["sl"] - 99.0) < EPS              # entry - stop
    assert abs(t["tp"] - 102.0) < EPS             # entry + stop*RR
    assert t["reason"] == "TP"
    assert abs(t["r"] - 2.0) < EPS                # r_gross == target_r
    assert abs(t["exit_px"] - 102.0) < EPS
    assert t["hold_h"] == 1                        # entered bar 6, exited bar 7


def test_cost_model_applied_to_r():
    # r_gross == r, r_net == r - cost (ROADMAP cost-model sanity, additive).
    o = [100, 100, 100, 100, 100, 100, 100, 101, 101]
    h = [101, 101, 101, 101, 101, 101, 101, 103, 101]
    l = [99, 99, 99, 99, 99, 99, 99, 100, 99]
    c = [100, 100, 100, 100, 100, 100, 100, 101, 100]
    hh = make_h1(o, h, l, c)
    sig = signal_at(len(hh), 5)
    trades = pbf.sim(hh, sig, 1, lambda r: 1.0, 2.0, 0, "TEST.a", "M")
    pbf.apply_costs(trades, cost_r_override=0.1)
    t = trades[0]
    assert abs(t["r_gross"] - 2.0) < EPS
    assert abs(t["cost_r"] - 0.1) < EPS
    assert abs(t["r_net"] - 1.9) < EPS


def test_same_bar_sl_and_tp_sl_wins():
    # Bar 7 hits both SL (low<=99) and TP (high>=102) -> SL wins, r = -1.
    o = [100, 100, 100, 100, 100, 100, 100, 100, 100]
    h = [101, 101, 101, 101, 101, 101, 101, 103, 101]
    l = [99.5, 99.5, 99.5, 99.5, 99.5, 99.5, 99.5, 98, 99.5]
    c = [100, 100, 100, 100, 100, 100, 100, 100, 100]
    hh = make_h1(o, h, l, c)
    sig = signal_at(len(hh), 5)

    trades = pbf.sim(hh, sig, side=1, stop_fn=lambda r: 1.0, target_r=2.0,
                     max_hold=0, symbol="TEST.a", module="M")

    assert len(trades) == 1
    t = trades[0]
    assert t["reason"] == "SL"
    assert abs(t["r"] - (-1.0)) < EPS
    assert abs(t["exit_px"] - 99.0) < EPS


def test_timeout_exit_at_max_hold():
    # No SL/TP hit; max_hold=3 -> exit at close of bar 9 (entry bar 6).
    o = [100, 100, 100, 100, 100, 100, 100, 100, 101, 102]
    h = [101, 101, 101, 101, 101, 101, 101, 101, 102, 103]
    l = [99.5, 99.5, 99.5, 99.5, 99.5, 99.5, 99.5, 100, 100, 100]
    c = [100, 100, 100, 100, 100, 100, 100, 100, 101, 102]
    hh = make_h1(o, h, l, c)
    sig = signal_at(len(hh), 5)

    trades = pbf.sim(hh, sig, side=1, stop_fn=lambda r: 1.0, target_r=5.0,
                     max_hold=3, symbol="TEST.a", module="M")

    assert len(trades) == 1
    t = trades[0]
    assert t["reason"] == "TIMEOUT"
    assert t["hold_h"] == 3
    assert abs(t["exit_px"] - 102.0) < EPS        # close of bar 9
    assert abs(t["r"] - 2.0) < EPS                # (102-100)/1 * side


def test_allow_overlap_gate():
    # Two signals (bars 5 and 7 -> entries bars 6 and 8). Price never hits
    # SL/TP, so the first stays open. allow_overlap controls the 2nd entry.
    n = 12
    o = [100] * n
    h = [100.5] * n
    l = [99.5] * n
    c = [100] * n
    hh = make_h1(o, h, l, c)
    sig = signal_at(n, 5, 7)

    no_overlap = pbf.sim(hh, sig, side=1, stop_fn=lambda r: 1.0, target_r=50.0,
                         max_hold=0, symbol="TEST.a", module="M",
                         allow_overlap=False)
    yes_overlap = pbf.sim(hh, sig, side=1, stop_fn=lambda r: 1.0, target_r=50.0,
                          max_hold=0, symbol="TEST.a", module="M",
                          allow_overlap=True)

    assert len(no_overlap) == 1      # 2nd entry blocked while 1st open
    assert len(yes_overlap) == 2     # both entries allowed
    assert all(t["reason"] == "END" for t in no_overlap + yes_overlap)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items())
           if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {fn.__name__}: {e}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"ERROR {fn.__name__}: {type(e).__name__}: {e}")
    print(f"\n{len(fns) - failed}/{len(fns)} passed")
    sys.exit(1 if failed else 0)
