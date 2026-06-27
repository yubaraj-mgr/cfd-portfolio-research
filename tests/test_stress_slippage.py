"""
Unit tests for stress_slippage.py — the stop-gap stress test.

Synthetic trades only (no real data), verifying the perturbation logic:
  - stop (SL) exits lose EXACTLY the slip fraction; TP exits are untouched;
  - total net R is monotonically non-increasing as slip grows;
  - slip=0 is a no-op (reproduces the input book);
  - book_stats runs through the canonical engine and PF falls as slip rises.

Runnable: `python tests/test_stress_slippage.py` or `pytest tests/test_stress_slippage.py`.
"""

import sys
import pathlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import stress_slippage as ss  # noqa: E402


def _toy():
    # 4 trades on one module: 2 stop-outs, 1 winner, 1 timeout. Non-overlapping.
    return pd.DataFrame([
        dict(symbol="USTEC.a", module="USTEC_ORB_Long", side="long",
             entry_dt="2025-01-01 17:00", exit_dt="2025-01-01 19:00",
             stop_dist=10.0, r_gross=-1.0, cost_r=0.05, r_net=-1.05,
             reason="SL", risk_pct=0.25),
        dict(symbol="USTEC.a", module="USTEC_ORB_Long", side="long",
             entry_dt="2025-01-02 17:00", exit_dt="2025-01-02 22:00",
             stop_dist=10.0, r_gross=5.0, cost_r=0.05, r_net=4.95,
             reason="TP", risk_pct=0.25),
        dict(symbol="USTEC.a", module="USTEC_ORB_Long", side="long",
             entry_dt="2025-01-03 17:00", exit_dt="2025-01-03 21:00",
             stop_dist=10.0, r_gross=-1.0, cost_r=0.05, r_net=-1.05,
             reason="SL", risk_pct=0.25),
        dict(symbol="USTEC.a", module="USTEC_ORB_Long", side="long",
             entry_dt="2025-01-06 17:00", exit_dt="2025-01-06 22:00",
             stop_dist=10.0, r_gross=0.30, cost_r=0.05, r_net=0.25,
             reason="TIMEOUT", risk_pct=0.25),
    ]).assign(entry_dt=lambda d: pd.to_datetime(d.entry_dt),
              exit_dt=lambda d: pd.to_datetime(d.exit_dt))


def test_slip_zero_is_noop():
    df = _toy()
    out = ss.stressed_book(df, 0.0)
    assert (out["r_net"] == df["r_net"]).all()


def test_only_stops_are_slipped():
    df = _toy()
    out = ss.stressed_book(df, 0.20)
    sl = out["reason"] == "SL"
    # stops lose exactly 0.20 more R than the input
    assert ((df.loc[sl, "r_net"] - out.loc[sl, "r_net"]).round(10) == 0.20).all()
    # everything that is not a stop is unchanged
    assert (out.loc[~sl, "r_net"] == df.loc[~sl, "r_net"]).all()


def test_market_slip_hits_timeouts_only():
    df = _toy()
    out = ss.stressed_book(df, 0.0, market_slip_r=0.03)
    is_mkt = out["reason"].isin(["TIMEOUT", "END"])
    assert ((df.loc[is_mkt, "r_net"] - out.loc[is_mkt, "r_net"]).round(10) == 0.03).all()
    assert (out.loc[~is_mkt, "r_net"] == df.loc[~is_mkt, "r_net"]).all()


def test_sumr_monotonic_in_slip():
    df = _toy()
    sums = [ss.stressed_book(df, s)["r_net"].sum() for s in [0.0, 0.1, 0.25, 0.5]]
    assert all(b <= a + 1e-12 for a, b in zip(sums, sums[1:]))


def test_pf_falls_through_engine():
    df = _toy()
    st0, _ = ss.book_stats(df)
    st1, _ = ss.book_stats(ss.stressed_book(df, 0.5))
    assert st1["profit_factor"] < st0["profit_factor"]
    assert st0["trades"] == 4   # engine sees all trades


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
