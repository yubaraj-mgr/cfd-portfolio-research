"""
Unit tests for portfolio_equity() — event-driven shared-equity accounting
(ROADMAP.md Step 4b).

Covers: sequential compounding, frozen-equity-at-entry for concurrent trades,
per-trade risk_pct override, and a CHARACTERIZATION test of the same-timestamp
event ordering.

  *** DISCREPANCY FLAGGED FOR REVIEW ***
  PROJECT_HANDOVER.md §12 and ARCHITECTURE.md §4 state that at the same
  timestamp "exits sort before entries" and call this intentional. The actual
  code (portfolio_backtest_full.py:817) assigns sort-key 0 to ENTRIES and 1 to
  EXITS, so ENTRIES sort FIRST. test_same_timestamp_ordering_is_entry_first()
  locks in the real behavior. Do NOT "fix" this without approval + a full
  backtest re-run, because it would change portfolio_equity.csv.

Runnable: `python tests/test_equity.py` or `pytest tests/test_equity.py`.
"""

import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import portfolio_backtest_full as pbf  # noqa: E402

EPS = 1e-9
T = pd.Timestamp


def trades_df(rows):
    return pd.DataFrame(rows)


def test_sequential_compounding():
    # Trade 1 closes +2R, trade 2 (later, no overlap) closes -1R. risk 1%.
    df = trades_df([
        dict(symbol="A", module="M", entry_dt=T("2024-01-01 00:00"),
             exit_dt=T("2024-01-01 01:00"), r_net=2.0),
        dict(symbol="A", module="M", entry_dt=T("2024-01-01 02:00"),
             exit_dt=T("2024-01-01 03:00"), r_net=-1.0),
    ])
    eq = pbf.portfolio_equity(df, initial_equity=10000.0, risk_pct=1.0)

    # 10000 * (1 + 0.01*2) = 10200 ; then 10200 * (1 - 0.01*1) = 10098
    assert [round(x, 6) for x in eq["equity"].tolist()] == [10200.0, 10098.0]
    assert [round(x, 6) for x in eq["pnl"].tolist()] == [200.0, -102.0]


def test_concurrent_uses_frozen_entry_equity():
    # A opens, B opens while A is still open, B closes, then A closes.
    # Both +1R at 1% risk. A's pnl must use equity FROZEN at A's entry (10000),
    # NOT the equity after B closed (10100).
    df = trades_df([
        dict(symbol="A", module="M", entry_dt=T("2024-01-01 00:00"),
             exit_dt=T("2024-01-01 03:00"), r_net=1.0),   # A (outer)
        dict(symbol="B", module="M", entry_dt=T("2024-01-01 01:00"),
             exit_dt=T("2024-01-01 02:00"), r_net=1.0),   # B (inner)
    ])
    eq = pbf.portfolio_equity(df, initial_equity=10000.0, risk_pct=1.0)

    # Exit order by time: B (02:00) then A (03:00).
    assert [round(x, 6) for x in eq["pnl"].tolist()] == [100.0, 100.0]
    assert [round(x, 6) for x in eq["equity"].tolist()] == [10100.0, 10200.0]
    # If A had re-compounded off B's close it would be 101 -> 10201 (it must not).


def test_per_trade_risk_pct_override():
    # A trade carrying its own risk_pct column overrides the default arg.
    df = trades_df([
        dict(symbol="A", module="M", entry_dt=T("2024-01-01 00:00"),
             exit_dt=T("2024-01-01 01:00"), r_net=4.0, risk_pct=0.25),
    ])
    eq = pbf.portfolio_equity(df, initial_equity=10000.0, risk_pct=1.0)
    # Uses 0.25%, not the 1.0% default: 10000 * 0.25/100 * 4 = 100
    assert abs(eq["pnl"].iloc[0] - 100.0) < EPS
    assert abs(eq["equity"].iloc[0] - 10100.0) < EPS


def test_same_timestamp_ordering_is_entry_first():
    # CHARACTERIZATION (see module docstring): A exits exactly when B enters.
    # Actual code processes B's entry BEFORE A's exit, so B is sized on the
    # pre-A-close equity (10000) -> B pnl == 100 and final equity == 10200.
    # (If exits sorted first, as the docs claim, B would size on 10100 and the
    #  final equity would be 10201.)
    df = trades_df([
        dict(symbol="A", module="M", entry_dt=T("2024-01-01 00:00"),
             exit_dt=T("2024-01-01 01:00"), r_net=1.0),
        dict(symbol="B", module="M", entry_dt=T("2024-01-01 01:00"),
             exit_dt=T("2024-01-01 02:00"), r_net=1.0),
    ])
    eq = pbf.portfolio_equity(df, initial_equity=10000.0, risk_pct=1.0)

    pnl_b = eq.loc[eq["symbol"] == "B", "pnl"].iloc[0]
    assert abs(pnl_b - 100.0) < EPS                       # entries-first behavior
    assert abs(eq["equity"].iloc[-1] - 10200.0) < EPS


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
