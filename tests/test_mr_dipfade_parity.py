"""
Parity test — the live MR dip-fade modules ARE the source of truth.

Proves src/strategy/{eurusd,usdjpy}_mr_dipfade.build() + sim() reproduce the
monolith's eurusd_mr_dipfade_long() / usdjpy_mr_dipfade_long() trades EXACTLY on
the historical CSVs. Guards against Python-vs-Python drift (edit one, not the
other -> this fails).

Skips gracefully if the CSV data isn't present on this machine.

Runnable: `python tests/test_mr_dipfade_parity.py` or `pytest tests/...`.
"""

import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import portfolio_backtest_full as pbf  # noqa: E402
from src.strategy import eurusd_mr_dipfade as eur_mod  # noqa: E402
from src.strategy import usdjpy_mr_dipfade as jpy_mod  # noqa: E402
from src.strategy import usdchf_mr_stretch as chf_mod  # noqa: E402

_FIELDS = ["symbol", "module", "side", "entry_dt", "exit_dt",
           "entry_px", "exit_px", "stop_dist", "r", "reason", "hold_h"]


def _data_available(sym):
    return (config.CANDLE_2018 / f"{sym}_H1.csv").exists() and \
           (config.CANDLE_2018 / f"{sym}_Daily.csv").exists()


def _check(truth, mod):
    h_raw = pbf.load_h1(mod.SYMBOL)
    d_raw = pbf.load_d1(mod.SYMBOL)
    h = mod.build(h_raw, d_raw)
    extracted = pbf.sim(h, h["signal"], mod.SIDE, mod.stop_dist_fn,
                        mod.RR, mod.MAX_HOLD, mod.SYMBOL, mod.NAME, allow_overlap=True)
    assert len(truth) == len(extracted), \
        f"{mod.NAME}: trade count differs monolith={len(truth)} extracted={len(extracted)}"
    for i, (a, b) in enumerate(zip(truth, extracted)):
        for f in _FIELDS:
            av, bv = a.get(f), b.get(f)
            if isinstance(av, float) and isinstance(bv, float):
                assert abs(av - bv) < 1e-9, f"{mod.NAME} trade {i} field {f}: {av} != {bv}"
            else:
                assert av == bv, f"{mod.NAME} trade {i} field {f}: {av} != {bv}"
    print(f"OK: {mod.NAME} {len(truth)} trades identical between monolith and live module")


def test_eurusd_mr_dipfade_parity():
    if not _data_available("EURUSD.a"):
        print("SKIP test_eurusd_mr_dipfade_parity: EURUSD CSV data not found")
        return
    _check(pbf.eurusd_mr_dipfade_long(), eur_mod)


def test_usdjpy_mr_dipfade_parity():
    if not _data_available("USDJPY.a"):
        print("SKIP test_usdjpy_mr_dipfade_parity: USDJPY CSV data not found")
        return
    _check(pbf.usdjpy_mr_dipfade_long(), jpy_mod)


def test_usdchf_mr_stretch_parity():
    if not _data_available("USDCHF.a"):
        print("SKIP test_usdchf_mr_stretch_parity: USDCHF CSV data not found")
        return
    _check(pbf.usdchf_mr_stretch_short(), chf_mod)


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
