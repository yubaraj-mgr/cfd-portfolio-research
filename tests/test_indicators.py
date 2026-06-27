"""
Unit tests for the NR7 calculation (ROADMAP.md Step 4d).

NR7 ("narrowest range of last 7 days") currently has NO standalone function in
the codebase — the same expression is inlined in eurusd_failed_nr7_short()
(portfolio_backtest_full.py:461-471), build_ustec_trades() (552-560), and
build_us500_trades() (615-622). These tests pin that EXACT formula and its
prev-day H1 mapping with toy data, so they serve as the executable SPEC that the
future src/data/indicators.is_nr7() (ROADMAP Step 5) must reproduce.

The formula under test (verbatim from production):
    d["d1_range"] = d["high"] - d["low"]
    d["nr7"]      = d["d1_range"] == d["d1_range"].rolling(7).min()

Runnable: `python tests/test_indicators.py` or `pytest tests/test_indicators.py`.
"""

import sys
import pathlib
from datetime import date, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
from src.data.indicators import is_nr7  # noqa: E402


def nr7_flags(ranges):
    """Run the extracted is_nr7() on a list of daily ranges -> bool list."""
    d = pd.DataFrame({"high": ranges, "low": [0.0] * len(ranges)})
    return is_nr7(d).tolist()


def test_only_narrowest_in_window_is_nr7():
    # Bar index 6 (the 7th bar) is the narrowest; the first 6 bars cannot be
    # NR7 (rolling window of 7 is not yet full -> NaN -> False).
    ranges = [10, 9, 8, 11, 12, 9, 2, 7, 8, 10]
    flags = nr7_flags(ranges)
    assert flags == [False, False, False, False, False, False,
                     True, False, False, False]
    assert sum(flags) == 1
    assert flags.index(True) == 6


def test_first_six_bars_are_never_nr7():
    # Strictly decreasing ranges: every bar is its window's min in principle,
    # but the first 6 still can't qualify (incomplete window).
    flags = nr7_flags([7, 6, 5, 4, 3, 2, 1, 1, 1, 1])
    assert flags[:6] == [False] * 6


def test_prev_nr7_maps_to_next_day_h1():
    # Mirror the production mapping: NR7 on day D marks day D+1's H1 bars
    # (prev_nr7 == "yesterday was NR7"), forward-filled across gaps.
    ranges = [10, 9, 8, 11, 12, 9, 2, 7, 8, 10]   # NR7 only on day index 6
    base = date(2024, 1, 1)
    ddates = [base + timedelta(days=i) for i in range(len(ranges))]

    d = pd.DataFrame({"high": ranges, "low": [0.0] * len(ranges), "date_": ddates})
    d["nr7"] = is_nr7(d)

    nr7_lk = d.set_index("date_")["nr7"].copy()
    nr7_lk.index = [(pd.Timestamp(x) + pd.Timedelta(days=1)).date()
                    for x in nr7_lk.index]
    full_idx = pd.date_range(pd.Timestamp(min(nr7_lk.index)),
                             pd.Timestamp(max(nr7_lk.index)), freq="D")
    nr7_lk = nr7_lk.reindex([x.date() for x in full_idx]).ffill()

    # H1 bars on day 6 (the NR7 day), day 7 (the day AFTER), and day 8.
    h = pd.DataFrame({"date_": [base + timedelta(days=6),
                                base + timedelta(days=7),
                                base + timedelta(days=8)]})
    h["prev_nr7"] = h["date_"].map(nr7_lk).fillna(False).astype(bool)

    assert h["prev_nr7"].tolist() == [False, True, False]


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
