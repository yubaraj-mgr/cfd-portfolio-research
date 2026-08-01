"""
Parity test — the live EURUSD module IS the source of truth.

Proves src/strategy/eurusd_failed_nr7.build() + sim() reproduces the monolith's
eurusd_failed_nr7_short() trades EXACTLY on the historical CSVs. This is what
lets the live engine reuse the extracted signal with zero risk of Python-vs-
Python drift: if anyone edits one and not the other, this test fails.

Skips gracefully if the EURUSD CSV data isn't present on this machine.

Runnable: `python tests/test_eurusd_signal_parity.py` or `pytest tests/...`.
"""

import sys
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import portfolio_backtest_full as pbf  # noqa: E402
from src.strategy import eurusd_failed_nr7 as mod  # noqa: E402

_FIELDS = ["symbol", "module", "side", "entry_dt", "exit_dt",
           "entry_px", "exit_px", "stop_dist", "r", "reason", "hold_h"]


def _data_available():
    return (config.CANDLE_2018 / "EURUSD.a_H1.csv").exists() and \
           (config.CANDLE_2018 / "EURUSD.a_Daily.csv").exists()


def test_live_signal_matches_monolith():
    if not _data_available():
        pytest.skip("EURUSD CSV data absent (gitignored) - local-data parity gate")

    # Source of truth.
    truth = pbf.eurusd_failed_nr7_short()

    # Extracted live module fed the SAME raw CSVs, run through the SAME sim().
    h_raw = pbf.load_h1(mod.SYMBOL)
    d_raw = pbf.load_d1(mod.SYMBOL)
    h = mod.build(h_raw, d_raw)
    extracted = pbf.sim(h, h["signal"], mod.SIDE, mod.stop_dist_fn,
                        mod.RR, mod.MAX_HOLD, mod.SYMBOL, mod.NAME, allow_overlap=True)

    assert len(truth) == len(extracted), \
        f"trade count differs: monolith={len(truth)} extracted={len(extracted)}"

    for i, (a, b) in enumerate(zip(truth, extracted)):
        for f in _FIELDS:
            av, bv = a.get(f), b.get(f)
            if isinstance(av, float) and isinstance(bv, float):
                assert abs(av - bv) < 1e-9, f"trade {i} field {f}: {av} != {bv}"
            else:
                assert av == bv, f"trade {i} field {f}: {av} != {bv}"

    print(f"OK: {len(truth)} trades identical between monolith and live module")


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
