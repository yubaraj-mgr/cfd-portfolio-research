"""
Unit tests for merge_d1_to_h1() — D1->H1 date alignment (ROADMAP.md Step 4c).

Verifies the +1 calendar-day shift (an H1 bar sees YESTERDAY's closed D1 bar),
the weekend forward-fill (Monday's H1 bars see Friday's D1 bar), and the +2-day
"two completed bars back" lookup (d1_prev2_*).

Runnable: `python tests/test_merge.py` or `pytest tests/test_merge.py`.
"""

import sys
import pathlib
from datetime import date

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import portfolio_backtest_full as pbf  # noqa: E402

EPS = 1e-9


def build_d1():
    # Wed, Thu, Fri, [weekend], Mon, Tue 2024-01 — distinct closes/highs so we
    # can identify exactly which D1 bar an H1 bar resolves to.
    dates = [date(2024, 1, 3), date(2024, 1, 4), date(2024, 1, 5),
             date(2024, 1, 8), date(2024, 1, 9)]
    return pd.DataFrame({
        "date_": dates,
        "close": [103.0, 104.0, 105.0, 108.0, 109.0],
        "high":  [1003.0, 1004.0, 1005.0, 1008.0, 1009.0],
        "low":   [3.0, 4.0, 5.0, 8.0, 9.0],
        "open":  [103.0, 104.0, 105.0, 108.0, 109.0],
    })


def build_h1():
    dts = [pd.Timestamp("2024-01-05 10:00"),   # Friday
           pd.Timestamp("2024-01-08 10:00"),   # Monday
           pd.Timestamp("2024-01-09 10:00")]   # Tuesday
    h = pd.DataFrame({"dt": dts})
    h["date_"] = h["dt"].dt.date
    return h


def _row(merged, d):
    return merged.loc[merged["date_"] == d].iloc[0]


def test_one_day_forward_shift():
    # Each H1 bar sees the PREVIOUS day's D1 close (the last closed daily bar).
    merged = pbf.merge_d1_to_h1(build_h1(), build_d1())
    assert abs(_row(merged, date(2024, 1, 5))["d1_close"] - 104.0) < EPS  # Fri -> Thu
    assert abs(_row(merged, date(2024, 1, 9))["d1_close"] - 108.0) < EPS  # Tue -> Mon


def test_monday_sees_friday_weekend_ffill():
    # The headline case: Monday's H1 bars must see FRIDAY's D1 bar (not a
    # nonexistent weekend bar, and not Monday's own not-yet-closed bar).
    merged = pbf.merge_d1_to_h1(build_h1(), build_d1())
    assert abs(_row(merged, date(2024, 1, 8))["d1_close"] - 105.0) < EPS  # Mon -> Fri


def test_prev2_two_days_back():
    # d1_prev2_* uses a +2 day shift: Friday's H1 bars see Wednesday's D1 high.
    merged = pbf.merge_d1_to_h1(build_h1(), build_d1())
    assert abs(_row(merged, date(2024, 1, 5))["d1_prev2_high"] - 1003.0) < EPS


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
