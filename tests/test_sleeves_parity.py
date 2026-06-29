"""
Parity: the LIVE sleeve evaluators (src/strategy/sleeves_live.py) must reproduce
the research source of truth (research/new_portfolio_dollar_curve.py) exactly.

RV: replaying the live state machine (rv_entry_side / rv_should_exit) over the
same rolling-z series must yield the IDENTICAL set of (entry_dt, exit_dt) trades
that rv_trades() produces. Friday: the live trigger must fire on exactly the
Friday daily bars. These guard against the two-systems drift the architecture law
exists to prevent.
"""

import importlib.util
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.strategy import sleeves_live as S


def _load_research():
    # The research module reads sys.argv at import (INITIAL = float(sys.argv[1]));
    # neutralize it so pytest's argv doesn't crash the import.
    spec = importlib.util.spec_from_file_location("ndc", ROOT / "research/new_portfolio_dollar_curve.py")
    m = importlib.util.module_from_spec(spec)
    saved_argv = sys.argv
    sys.argv = ["new_portfolio_dollar_curve.py"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = saved_argv
    return m


def _synth_pair(n=600, beta=4.0, seed=7):
    rng = np.random.default_rng(seed)
    b = 100 + np.cumsum(rng.normal(0, 0.5, n))
    a = beta * b + rng.normal(0, 2.0, n)              # cointegrated, mean-reverting spread
    idx = pd.date_range("2015-01-01", periods=n, freq="D")
    return pd.Series(a, index=idx), pd.Series(b, index=idx)


def _live_replay(a, b, win, entry, stop, hold):
    """The live state machine, fed the same causal rolling z as rv_trades."""
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    beta = df["a"].rolling(win).cov(df["b"]) / df["b"].rolling(win).var()
    sp = df["a"] - beta * df["b"]
    z = (sp - sp.rolling(win).mean()) / sp.rolling(win).std()
    zv, idx, n = z.values, df.index, len(z)
    trades, pos, i = [], None, win + 1
    while i < n:
        zi = float(zv[i])
        if pos is None:
            side = S.rv_entry_side(zi, entry)
            if side is not None:
                pos = (side, i)
        else:
            side, ei = pos
            if S.rv_should_exit(side, zi, i - ei, stop, hold):
                trades.append((idx[ei], idx[i]))
                pos = None
        i += 1
    return trades


def test_rv_state_machine_matches_research():
    research = _load_research()
    a, b = _synth_pair()
    for win, entry, stop, hold in [(20, 2.5, 3.5, 40), (20, 3.0, 3.5, 40), (15, 2.0, 3.0, 30)]:
        ref = research.rv_trades(a, b, win, entry, stop, hold, 0.0, 0.75, "M", "SYM")
        ref_pairs = list(zip(ref["entry_dt"], ref["exit_dt"]))
        live_pairs = _live_replay(a, b, win, entry, stop, hold)
        assert ref_pairs == live_pairs, (
            f"RV parity mismatch @win={win},entry={entry}: "
            f"{len(ref_pairs)} research vs {len(live_pairs)} live trades")
        assert len(ref_pairs) > 3, f"degenerate test (only {len(ref_pairs)} trades) @win={win}"


def test_rv_compute_last_matches_full_series():
    """rv_compute's (z,beta,sd) on a truncated frame == the full-series value at
    that point (causal rolling) — the invariant the live last-bar read relies on."""
    a, b = _synth_pair()
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    beta = df["a"].rolling(20).cov(df["b"]) / df["b"].rolling(20).var()
    sp = df["a"] - beta * df["b"]
    z_full = ((sp - sp.rolling(20).mean()) / sp.rolling(20).std())
    for k in (300, 450, 599):
        z, bet, sd = S.rv_compute(a.iloc[: k + 1], b.iloc[: k + 1], 20)
        assert abs(z - z_full.iloc[k]) < 1e-9, f"z mismatch at {k}"


def test_friday_trigger_only_on_fridays():
    idx = pd.date_range("2024-01-01", periods=40, freq="D")   # spans several weeks
    for day in idx:
        d1 = pd.DataFrame({"dt": [day], "open": [1], "high": [1], "low": [1], "close": [1]})
        assert S.latest_d1_is_friday(d1) == (day.dayofweek == 4)


def test_rv_leg_sizing_is_beta_neutral():
    """lot_b == beta * lot_a * (va/vb), rounded — the neutrality identity."""
    la, lb, why = S.rv_leg_lots(12000, 0.75, S.rv_gap(3.0, 3.5), 50.0, 4.0,
                                1.0, 1.0, 0.01, 0.01, 100.0, 0.01, 0.01, 100.0)
    assert why == "ok" and la > 0
    assert abs(lb - 4.0 * la) < 0.01, f"not beta-neutral: la={la} lb={lb}"


if __name__ == "__main__":
    test_rv_state_machine_matches_research()
    test_rv_compute_last_matches_full_series()
    test_friday_trigger_only_on_fridays()
    test_rv_leg_sizing_is_beta_neutral()
    print("all sleeve parity tests PASSED")
