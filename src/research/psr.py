"""
Probabilistic Sharpe Ratio (PSR) and Deflated Sharpe Ratio (DSR).

Reference: Bailey & Lopez de Prado, "The Sharpe Ratio Efficient Frontier"
(2012) and "The Deflated Sharpe Ratio" (2014).

WHY THIS EXISTS (item #1 of the LEAN institutional study, LEAN_INSTITUTIONAL_REVIEW.md):
our two worst self-deception risks are
  (a) thin, FAT-TAILED edges (the 1:7 runners) where a good-looking avgR/Sharpe is
      really just a few lucky winners in a small sample, and
  (b) the brute-force lab trying HUNDREDS of configs, so the best one looks great
      partly by multiple-testing luck.
The red-flag checklist names both but never put a NUMBER on them. PSR/DSR do.

  - PSR(r)          -> P(true Sharpe > 0) given this sample's size, SKEW and KURTOSIS.
                       Corrects raw Sharpe for small n + fat tails. Kills hazard (a).
  - DSR(r, N, sd)   -> PSR but the benchmark is the Sharpe you'd EXPECT as the best of
                       N random trials. Penalises trying many configs. Kills hazard (b).

UNIT CONVENTION: we score on the project's natural unit — the PER-TRADE net-R series
(r_net), NOT annualised daily returns. The "Sharpe" here is the per-trade Sharpe
SR = mean(r)/std(r). That is the correct unit for bracket trades and it bakes in the
fat right tail directly, which is exactly what PSR's skew/kurtosis terms correct for.
PSR already carries the sample-size term sqrt(n-1), so configs with few trades are
penalised automatically.

Stdlib only (statistics.NormalDist) — no scipy, so requirements.txt stays at 3 packages.
"""

import math
from statistics import NormalDist

import numpy as np

_N = NormalDist()                    # standard normal: .cdf() and .inv_cdf()
_EULER = 0.5772156649015329          # Euler-Mascheroni constant (gamma)


def _clean(r):
    r = np.asarray(r, dtype=float)
    return r[np.isfinite(r)]


def per_trade_sharpe(r):
    """Sample per-trade Sharpe mean/std (ddof=1). NaN if < 2 obs or zero variance."""
    r = _clean(r)
    if r.size < 2:
        return float("nan")
    sd = r.std(ddof=1)
    if sd == 0:
        return float("nan")
    return float(r.mean() / sd)


def skew_kurt(r):
    """Population skewness and NON-excess kurtosis (normal == 3.0), the convention
    Bailey & Lopez de Prado use in the PSR formula."""
    r = _clean(r)
    if r.size < 2:
        return float("nan"), float("nan")
    m = r.mean()
    s2 = ((r - m) ** 2).mean()
    if s2 == 0:
        return 0.0, 3.0
    skew = ((r - m) ** 3).mean() / s2 ** 1.5
    kurt = ((r - m) ** 4).mean() / s2 ** 2
    return float(skew), float(kurt)


def psr_from_moments(sr, n, skew, kurt, sr_benchmark=0.0):
    """Core PSR from precomputed moments — lets callers avoid re-holding the series.

    sr     : observed per-trade Sharpe
    n      : number of trades (observations)
    skew   : skewness of the return series
    kurt   : NON-excess kurtosis (normal == 3)
    Returns P(true Sharpe > sr_benchmark) in [0, 1], or NaN if undefined.
    """
    if n is None or n < 3 or not math.isfinite(sr):
        return float("nan")
    # variance of the Sharpe estimator (the PSR denominator term)
    denom = 1.0 - skew * sr + ((kurt - 1.0) / 4.0) * sr * sr
    if denom <= 0:
        return float("nan")
    z = (sr - sr_benchmark) * math.sqrt(n - 1) / math.sqrt(denom)
    return float(_N.cdf(z))


def psr(r, sr_benchmark=0.0):
    """Probabilistic Sharpe Ratio of a per-trade return series vs a benchmark Sharpe."""
    r = _clean(r)
    sr = per_trade_sharpe(r)
    skew, kurt = skew_kurt(r)
    return psr_from_moments(sr, r.size, skew, kurt, sr_benchmark)


def expected_max_sharpe(n_trials, trials_sr_std):
    """E[max Sharpe] across n_trials independent strategies whose per-trade Sharpe
    estimates have standard deviation trials_sr_std. This is the DSR deflation
    benchmark: 'how good would the BEST of N random tries look by luck alone?'."""
    n_trials = int(n_trials)
    if n_trials < 2 or trials_sr_std <= 0 or not math.isfinite(trials_sr_std):
        return 0.0
    a = _N.inv_cdf(1.0 - 1.0 / n_trials)
    b = _N.inv_cdf(1.0 - 1.0 / (n_trials * math.e))
    return float(trials_sr_std * ((1.0 - _EULER) * a + _EULER * b))


def deflated_sharpe_from_moments(sr, n, skew, kurt, n_trials, trials_sr_std):
    """DSR from precomputed moments. Returns (dsr, sr_benchmark).

    dsr           : P(true Sharpe > expected best-of-N-trials Sharpe) in [0, 1]
    sr_benchmark  : the deflation benchmark that was used
    """
    sr_star = expected_max_sharpe(n_trials, trials_sr_std)
    return psr_from_moments(sr, n, skew, kurt, sr_benchmark=sr_star), sr_star


def deflated_sharpe(r, n_trials, trials_sr_std):
    """DSR of a per-trade return series. trials_sr_std = std of the per-trade Sharpe
    across ALL configs tried; n_trials = how many configs were tried."""
    r = _clean(r)
    sr = per_trade_sharpe(r)
    skew, kurt = skew_kurt(r)
    return deflated_sharpe_from_moments(sr, r.size, skew, kurt, n_trials, trials_sr_std)
