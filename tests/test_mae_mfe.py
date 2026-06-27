"""
Unit tests for mae_mfe.py — the per-trade MAE/MFE excursion math.

Pure-function tests (no engine run): verify the adverse/favourable excursion is
measured over the right bar window, in R, for both long and short.

Runnable: `python tests/test_mae_mfe.py` or `pytest tests/test_mae_mfe.py`.
"""

import sys
import pathlib

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mae_mfe import excursion  # noqa: E402


def test_long_excursion():
    #               bar:   0     1     2     3
    highs = np.array([101.0, 104.0, 102.0, 100.0])
    lows = np.array([99.0, 97.0, 98.0, 95.0])
    # entry at bar 0, price 100, stop 10, held 2 bars -> window bars [0,1,2]
    mae, mfe = excursion(highs, lows, entry_i=0, hold_h=2, entry_px=100.0,
                         stop_dist=10.0, side=1)
    # favourable = max high in [0..2] = 104 -> +0.4R ; adverse = min low = 97 -> -0.3R
    assert abs(mfe - 0.4) < 1e-9
    assert abs(mae - (-0.3)) < 1e-9


def test_short_excursion():
    highs = np.array([101.0, 104.0, 102.0])
    lows = np.array([99.0, 97.0, 98.0])
    # short entry 100, stop 10, held 2 -> window [0,1,2]
    mae, mfe = excursion(highs, lows, entry_i=0, hold_h=2, entry_px=100.0,
                         stop_dist=10.0, side=-1)
    # favourable for short = entry - min low = 100-97 = +0.3R
    # adverse for short = entry - max high = 100-104 = -0.4R
    assert abs(mfe - 0.3) < 1e-9
    assert abs(mae - (-0.4)) < 1e-9


def test_window_respects_hold():
    highs = np.array([101.0, 102.0, 199.0])   # the spike is OUTSIDE the hold window
    lows = np.array([99.0, 98.0, 1.0])
    mae, mfe = excursion(highs, lows, entry_i=0, hold_h=1, entry_px=100.0,
                         stop_dist=10.0, side=1)   # window = bars [0,1] only
    assert abs(mfe - 0.2) < 1e-9    # max high 102, NOT 199
    assert abs(mae - (-0.2)) < 1e-9  # min low 98, NOT 1


def test_string_side_alias():
    highs = np.array([110.0, 100.0])
    lows = np.array([100.0, 90.0])
    mae, mfe = excursion(highs, lows, 0, 1, 100.0, 10.0, "long")
    assert abs(mfe - 1.0) < 1e-9 and abs(mae - (-1.0)) < 1e-9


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
