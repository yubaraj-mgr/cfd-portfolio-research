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
    # (Entry bar 6 low is 99.5 > SL 99.0: the HONEST sim exit-checks the entry
    # bar too, so it must not touch the stop for this scenario. Audit 2026-07-02.)
    o = [100, 100, 100, 100, 100, 100, 100, 101, 101]
    h = [101, 101, 101, 101, 101, 101, 101, 103, 101]
    l = [99, 99, 99, 99, 99, 99, 99.5, 100, 99]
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
    # (Entry bar 6 low 99.5 > SL 99.0 so the honest entry-bar check passes.)
    o = [100, 100, 100, 100, 100, 100, 100, 101, 101]
    h = [101, 101, 101, 101, 101, 101, 101, 103, 101]
    l = [99, 99, 99, 99, 99, 99, 99.5, 100, 99]
    c = [100, 100, 100, 100, 100, 100, 100, 101, 100]
    hh = make_h1(o, h, l, c)
    sig = signal_at(len(hh), 5)
    trades = pbf.sim(hh, sig, 1, lambda r: 1.0, 2.0, 0, "TEST.a", "M")
    pbf.apply_costs(trades, cost_r_override=0.1)
    t = trades[0]
    assert abs(t["r_gross"] - 2.0) < EPS
    assert abs(t["cost_r"] - 0.1) < EPS
    assert abs(t["r_net"] - 1.9) < EPS


# ── HONEST-SIM SEMANTICS (audit fixes 2026-07-02, docs/FABLE5_DESK_AUDIT.md) ──

def test_entry_bar_sl_exit():
    # The ENTRY bar's own low touches the stop -> the trade dies in its entry
    # hour at -1R with hold_h == 0 (old sim only exit-checked from the next bar).
    o = [100, 100, 100, 100, 100, 100, 100, 101, 101]
    h = [101, 101, 101, 101, 101, 101, 101, 103, 101]
    l = [99, 99, 99, 99, 99, 99, 98.9, 100, 99]     # bar 6 low 98.9 <= SL 99.0
    c = [100, 100, 100, 100, 100, 100, 100, 101, 100]
    hh = make_h1(o, h, l, c)
    sig = signal_at(len(hh), 5)
    trades = pbf.sim(hh, sig, 1, lambda r: 1.0, 2.0, 0, "TEST.a", "M")
    assert len(trades) == 1
    t = trades[0]
    assert t["reason"] == "SL" and t["hold_h"] == 0
    assert abs(t["r"] - (-1.0)) < EPS
    assert abs(t["exit_px"] - 99.0) < EPS


def test_gap_through_stop_fills_at_open():
    # Bar 7 OPENS below the stop (weekend/news gap) -> fill at the OPEN, r < -1
    # (old sim filled at the stop price and booked exactly -1R).
    o = [100, 100, 100, 100, 100, 100, 100, 97, 97]
    h = [101, 101, 101, 101, 101, 101, 101, 97.5, 98]
    l = [99, 99, 99, 99, 99, 99, 99.5, 96.5, 97]
    c = [100, 100, 100, 100, 100, 100, 100, 97, 97.5]
    hh = make_h1(o, h, l, c)
    sig = signal_at(len(hh), 5)
    trades = pbf.sim(hh, sig, 1, lambda r: 1.0, 2.0, 0, "TEST.a", "M")
    assert len(trades) == 1
    t = trades[0]
    assert t["reason"] == "SL"
    assert abs(t["exit_px"] - 97.0) < EPS          # the gap open, NOT the 99.0 stop
    assert abs(t["r"] - (-3.0)) < EPS              # (97-100)/1.0


def test_swap_cost_charged_on_overnight_holds():
    # A 2-night gold long pays nights * SWAP_FRAC_NIGHT * entry_px / stop_dist on
    # top of the spread cost (swap was never modeled before the audit). SCALE-FREE:
    # the charge is a fraction of the trade's own price level, so 2005 gold ($400)
    # and 2026 gold ($4,000) both pay ~5.7%/yr — a fixed price-units convention
    # overcharged old-gold ~9x (caught by falsification). No extra weekly factor:
    # calendar nights x nightly frac is already unbiased (7 broker swap-units per
    # 7 calendar nights — a 7/5 double-count was caught by review the same day).
    import pandas as pd
    t = [dict(symbol="XAUUSD.a", side="long", stop_dist=10.0, entry_px=2000.0,
              r=2.0, entry_dt=pd.Timestamp("2024-01-01 10:00"),
              exit_dt=pd.Timestamp("2024-01-03 10:00"))]
    pbf.apply_costs(t)
    spread_r = pbf.SPREAD_PRICE["XAUUSD.a"] / 10.0
    swap_r = -(2 * pbf.SWAP_FRAC_NIGHT["XAUUSD.a"][0] * 2000.0) / 10.0
    assert swap_r > 0                               # gold longs PAY swap
    assert abs(t[0]["cost_r"] - (spread_r + swap_r)) < EPS
    # intraday trade: no swap
    t2 = [dict(symbol="XAUUSD.a", side="long", stop_dist=10.0, entry_px=2000.0,
               r=1.0, entry_dt=pd.Timestamp("2024-01-01 10:00"),
               exit_dt=pd.Timestamp("2024-01-01 15:00"))]
    pbf.apply_costs(t2)
    assert abs(t2[0]["cost_r"] - spread_r) < EPS
    # NaT exit_dt must not crash (research scripts feed partial ledgers)
    t3 = [dict(symbol="XAUUSD.a", side="long", stop_dist=10.0, entry_px=2000.0,
               r=None, entry_dt=pd.Timestamp("2024-01-01 10:00"), exit_dt=pd.NaT)]
    pbf.apply_costs(t3)
    assert abs(t3[0]["cost_r"] - spread_r) < EPS


def test_short_sl_pays_ask_surcharge():
    # GATE-AUDIT FIX 2026-07-03: a SHORT stop-out triggers on the ASK, which
    # bid-based OHLC never shows (both live short SL exits fired at 3.8x/4.7x
    # median spread spikes). Modeled as ONE extra median spread on short+SL
    # exits only. Longs stop on the bid (exact in bid bars) -> no surcharge;
    # short TP/TIMEOUT exits are market/limit-style -> no surcharge.
    import pandas as pd
    spread_r = pbf.SPREAD_PRICE["XAUUSD.a"] / 10.0
    base = dict(symbol="XAUUSD.a", stop_dist=10.0, entry_px=2000.0, r=-1.0,
                entry_dt=pd.Timestamp("2024-01-01 10:00"),
                exit_dt=pd.Timestamp("2024-01-01 15:00"))
    short_sl = [dict(base, side="short", reason="SL")]
    long_sl = [dict(base, side="long", reason="SL")]
    short_tp = [dict(base, side="short", reason="TP", r=2.0)]
    pbf.apply_costs(short_sl)
    pbf.apply_costs(long_sl)
    pbf.apply_costs(short_tp)
    assert abs(short_sl[0]["cost_r"] - 2 * spread_r) < EPS   # round-turn + surcharge
    assert abs(long_sl[0]["cost_r"] - spread_r) < EPS        # longs unchanged
    assert abs(short_tp[0]["cost_r"] - spread_r) < EPS       # short TP unchanged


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
