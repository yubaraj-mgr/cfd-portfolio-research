"""
Unit tests for portfolio_report_auto.py — the auto-generated analytics report.

Synthetic data only, verifying the pure compute functions:
  - max_dd_r matches a hand-computed drawdown;
  - headline SumR equals the sum of r_net (no hardcoding);
  - monthly table cell + yearly total are correct;
  - module attribution %ofSumR sums to ~100;
  - drawdown duration is 0 for a monotonic curve and correct for a dip.

Runnable: `python tests/test_report_auto.py` or `pytest tests/test_report_auto.py`.
"""

import sys
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import portfolio_report_auto as rep  # noqa: E402


def _trades():
    return pd.DataFrame([
        dict(symbol="A.a", module="M1", side="long", exit_dt="2025-01-10",
             r_net=2.0, reason="TP"),
        dict(symbol="A.a", module="M1", side="long", exit_dt="2025-01-20",
             r_net=-1.0, reason="SL"),
        dict(symbol="B.a", module="M2", side="long", exit_dt="2025-02-05",
             r_net=3.0, reason="TP"),
        dict(symbol="B.a", module="M2", side="long", exit_dt="2025-03-05",
             r_net=-1.0, reason="SL"),
    ])


def test_max_dd_r():
    # cum: +2, +1, +4, +3 -> peak 4, trough after = 3 -> dd -1
    assert abs(rep.max_dd_r([2.0, -1.0, 3.0, -1.0]) - (-1.0)) < 1e-9
    assert rep.max_dd_r([1.0, 1.0, 1.0]) == 0.0   # monotonic up, no dd


def test_headline_sumr_not_hardcoded():
    t = _trades()
    eq = pd.DataFrame({"exit_dt": t["exit_dt"], "equity": (1 + t["r_net"] * 0.01).cumprod() * 3000})
    h = rep.headline_metrics(t, eq)
    assert abs(h["sum_r"] - t["r_net"].sum()) < 1e-9    # 3.0
    assert h["trades"] == 4


def test_monthly_table():
    m = rep.monthly_r_table(_trades())
    assert abs(m.loc[2025, "Jan"] - 1.0) < 1e-9        # +2 -1
    assert abs(m.loc[2025, "Feb"] - 3.0) < 1e-9
    assert abs(m.loc[2025, "Total"] - 3.0) < 1e-9


def test_attribution_sums_to_100():
    a = rep.module_attribution(_trades())
    assert abs(a["%ofSumR"].sum() - 100.0) < 0.5
    m1 = a[a["Module"] == "M1"].iloc[0]
    assert m1["SumR"] == 1.0 and m1["N"] == 2


def test_linearity_straight_line():
    # a perfectly straight equity curve -> R^2 = 1 and a large K-ratio
    cum = np.arange(50, dtype=float) * 2.0
    r2, k = rep._linearity(cum)
    assert abs(r2 - 1.0) < 1e-9
    assert k > 1e6 or np.isinf(k)            # near-zero residuals -> huge t-stat
    # a noisy curve has lower R^2 than the straight one
    noisy = cum + np.array([(-1) ** i for i in range(50)], dtype=float) * 5
    r2n, _ = rep._linearity(noisy)
    assert r2n < r2


def test_equity_quality_keys_and_signs():
    t = pd.DataFrame({
        "exit_dt": pd.date_range("2025-01-31", periods=12, freq="ME"),
        "r_net": [2.0, -1.0, 3.0, 1.0, -2.0, 4.0, 1.0, -1.0, 2.0, 3.0, -1.0, 2.0],
    })
    q = rep.equity_quality(t)
    for key in ("equity_r2", "k_ratio", "ulcer_r", "sortino_monthly",
                "gain_to_pain", "pct_profitable_months", "n_months"):
        assert key in q
    assert q["n_months"] == 12
    assert q["ulcer_r"] >= 0.0
    # 8 up months of 12
    assert abs(q["pct_profitable_months"] - (8 / 12 * 100)) < 1e-6
    # gain-to-pain = sum(13) / |neg sum(-5)| = 13 / 5
    assert abs(q["gain_to_pain"] - (13.0 / 5.0)) < 1e-6


def test_drawdown_duration():
    # equity dips for ~10 days then recovers
    eq = pd.DataFrame({
        "exit_dt": pd.to_datetime(["2025-01-01", "2025-01-05", "2025-01-15", "2025-01-20"]),
        "equity": [100.0, 90.0, 95.0, 110.0],
    })
    dd = rep.drawdown_stats(eq)
    assert dd["longest_dd_days"] == 19.0     # peak 2025-01-01 -> recovery 2025-01-20 (peak-to-recovery)
    assert dd["current_dd_pct"] == 0.0       # ends at a new high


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
