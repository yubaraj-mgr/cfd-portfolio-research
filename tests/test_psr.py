"""
Unit tests for src/research/psr.py (PSR / Deflated Sharpe).

Properties we assert (no external baseline needed — these are mathematical
invariants of PSR/DSR):
  - PSR is a probability in [0, 1].
  - PSR rises with a higher mean (stronger edge) and falls with a longer left tail.
  - PSR rises with more samples (same per-trade Sharpe, bigger n => more confident).
  - DSR <= PSR(vs 0) once you account for >1 trial, and falls as #trials rises.
  - expected_max_sharpe rises with #trials.
  - Degenerate inputs (too few obs, zero variance) return NaN, never crash.

Runnable: `python tests/test_psr.py` or `pytest tests/test_psr.py`.
"""

import math
import sys
import pathlib

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.research.psr import (  # noqa: E402
    per_trade_sharpe,
    skew_kurt,
    psr,
    expected_max_sharpe,
    deflated_sharpe,
)


def _rng(seed):
    return np.random.default_rng(seed)


def test_psr_is_a_probability():
    r = _rng(1).normal(0.05, 1.0, 500)
    p = psr(r)
    assert 0.0 <= p <= 1.0


def test_psr_rises_with_mean():
    base = _rng(2).normal(0.0, 1.0, 500)
    weak = psr(base + 0.02)      # tiny edge
    strong = psr(base + 0.20)    # bigger edge, same noise
    assert strong > weak
    assert psr(base - 0.20) < 0.5 < psr(base + 0.20)


def test_psr_rises_with_sample_size():
    # Same distribution, more trades -> higher confidence the Sharpe is real.
    # (per-trade Sharpe is ~identical; only the sqrt(n-1) term differs. ddof=1
    # makes it differ by a hair, hence a loose tolerance rather than exact.)
    small = np.tile([0.12, -0.10], 25)    # n=50,  modest per-trade Sharpe ~0.09
    big = np.tile([0.12, -0.10], 250)     # n=500, identical distribution
    assert abs(per_trade_sharpe(big) - per_trade_sharpe(small)) < 0.01
    assert psr(big) > psr(small)


def test_left_tail_hurts_psr():
    # Two series, SAME positive mean, one with a fat LEFT tail (negative skew +
    # bigger spread). PSR should penalise it. Mean kept small so neither series
    # saturates PSR at 1.0 (which would hide the difference).
    sym = _rng(5).normal(0.04, 1.0, 600)
    skewed = sym.copy()
    skewed[:20] -= 7.0                          # inject rare big losers (left tail)
    skewed = skewed + (sym.mean() - skewed.mean())  # re-center to sym's mean
    assert abs(skewed.mean() - sym.mean()) < 1e-9 and sym.mean() > 0
    sk_sym, _ = skew_kurt(sym)
    sk_bad, _ = skew_kurt(skewed)
    assert sk_bad < sk_sym                      # confirm it's more left-skewed
    assert psr(skewed) < psr(sym)


def test_expected_max_sharpe_grows_with_trials():
    sd = 0.5
    assert expected_max_sharpe(1, sd) == 0.0
    e10 = expected_max_sharpe(10, sd)
    e1000 = expected_max_sharpe(1000, sd)
    assert 0.0 < e10 < e1000                # best-of-more-trials looks luckier


def test_deflation_lowers_confidence():
    r = _rng(7).normal(0.12, 1.0, 600)
    plain = psr(r)                          # vs benchmark 0
    dsr1, star1 = deflated_sharpe(r, n_trials=5, trials_sr_std=0.3)
    dsr2, star2 = deflated_sharpe(r, n_trials=500, trials_sr_std=0.3)
    assert dsr1 <= plain + 1e-12            # any deflation can only lower it
    assert dsr2 < dsr1                      # more trials -> harsher deflation
    assert star2 > star1 > 0.0


def test_degenerate_inputs_return_nan():
    assert math.isnan(psr([0.1, 0.2]))             # < 3 obs
    assert math.isnan(psr([0.5, 0.5, 0.5, 0.5]))   # zero variance
    assert math.isnan(per_trade_sharpe([1.0]))     # < 2 obs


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
