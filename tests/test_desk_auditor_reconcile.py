"""P0 truthfulness tests for the desk_auditor reconcile check (design C2).

The auditor's `intended_usd` is RECOMPUTED from audit-run equity x current MODULE_RISK_PCT,
NOT frozen at booking. That makes the old RECONCILE breach both false-negative (an over-risk
looks perfect once equity grows) and false-positive (equity drift trips the band). P0:
  - `reconcile_row` returns UNVERIFIED (never a pass/bug), and COVERAGE_INCOMPLETE on a
    zero/invalid denominator (which would otherwise crash every future 21:30 run);
  - `build_digest` NEVER emits an unqualified "ALL CLEAR" while sizing is unverified;
  - the per-position UNVERIFIED FYI is once-ever (not weekly spam).

Run: PYTHONUTF8=1 python -m pytest tests/test_desk_auditor_reconcile.py -q
"""
import datetime as dt
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pytest

try:
    from tools.desk_auditor import reconcile_row, build_digest, RECON_BAND, FIELDS
except (ImportError, ModuleNotFoundError) as e:  # MetaTrader5 unavailable in some CI envs
    pytest.skip(f"desk_auditor deps unavailable ({type(e).__name__}: {e})",
                allow_module_level=True)

import pandas as pd

TODAY = dt.date(2026, 8, 5)          # a Wednesday -> weekday, not the weekly digest
NOW = 1_000_000.0


def _led(rows):
    """Build a ledger DataFrame with all FIELDS columns; rows override defaults."""
    default = dict(position_id=1, module="XAUUSD_EMA20_Reclaim", symbol="XAUUSD.a",
                   volume=0.1, entry_px=2000.0, exit_px=2000.0, sl=1.0, open_dt="",
                   close_dt="", pnl=-10.0, swap=0.0, commission=0.0,
                   risk_usd="", intended_usd="", r_net="")
    return pd.DataFrame([{**default, **r} for r in rows])[FIELDS]


# ---------- reconcile_row unit contract ----------

def test_reconcile_row_valid_is_unverified_with_dev():
    status, dev = reconcile_row(60.0, 40.0)
    assert status == "UNVERIFIED"
    assert dev == pytest.approx(0.5)                 # 60/40 - 1


def test_reconcile_row_invalid_is_coverage_incomplete_never_divides():
    for risk, intended in [(36.0, 0.0), (36.0, -5.0), (36.0, float("nan")),
                           (36.0, float("inf")), (36.0, ""), ("x", 40.0)]:
        status, dev = reconcile_row(risk, intended)  # must NOT raise ZeroDivision/ValueError
        assert status == "COVERAGE_INCOMPLETE"
        assert dev is None


def test_false_pass_12k_to_16k_returns_unverified_not_pass():
    """Canonical false-PASS: opened $12k (intended $36), engine wrongly risked $48, closes at
    $16k so intended recomputes to $48 -> dev 0%. Old logic PASSED silently; P0 -> UNVERIFIED."""
    recomputed_intended = round(16_000.0 * 0.30 / 100.0, 2)   # $48.00
    status, dev = reconcile_row(48.0, recomputed_intended)
    assert abs(dev) < 1e-9                            # the 0% the old check trusted
    assert abs(dev) <= RECON_BAND                     # old logic would have PASSED
    assert status == "UNVERIFIED"                     # P0: not certified fine


# ---------- run/render-level contract (build_digest) ----------

def test_false_pass_digest_is_never_all_clear():
    """The $48/$48 row makes NO breach (dev 0), yet the phone must NOT read 'ALL CLEAR'."""
    led = _led([dict(position_id=1001, risk_usd=48.0, intended_usd=48.0)])
    body, tg_body, fresh_keys = build_digest(led, 16_000.0, 0, [], st={}, weekly=False,
                                             today=TODAY, now=NOW)
    assert "ALL CLEAR" not in tg_body                                    # the old lie is gone
    assert "UNVERIFIED" in tg_body                                       # honest status shown
    assert "NO ACTIONABLE FINDINGS" in tg_body
    assert "reconcile: UNVERIFIED" in body                              # report body honest too
    assert not any(k.startswith("recon:") for k in fresh_keys)          # no old actionable breach
    assert not any(k.startswith("unverif_recon:") for k in fresh_keys)  # 0% dev -> not even an FYI


def test_weekly_digest_carries_sizing_unverified_banner():
    led = _led([dict(position_id=1001, risk_usd=48.0, intended_usd=48.0)])
    _body, tg_body, _fk = build_digest(led, 16_000.0, 0, [], st={}, weekly=True,
                                       today=TODAY, now=NOW)
    assert "SIZING RECONCILIATION: UNVERIFIED" in tg_body


def test_zero_intent_row_does_not_crash_and_is_coverage_incomplete():
    """A 0-denominator row persists in the ledger; it must not brick the run."""
    led = _led([dict(position_id=1002, risk_usd=36.0, intended_usd=0.0)])
    body, tg_body, _fk = build_digest(led, 12_000.0, 0, [], st={}, weekly=False,
                                      today=TODAY, now=NOW)                # must not raise
    assert "COVERAGE-INCOMPLETE" in body
    assert "ALL CLEAR" not in tg_body


def test_over_band_is_fyi_not_actionable():
    """A >30% deviation surfaces as a soft FYI, never a 'NEEDS YOU' engine-bug alert."""
    led = _led([dict(position_id=2001, risk_usd=60.0, intended_usd=40.0)])   # dev +50%
    _body, tg_body, fresh_keys = build_digest(led, 12_000.0, 0, [], st={}, weekly=False,
                                              today=TODAY, now=NOW)
    assert "unverif_recon:2001" in fresh_keys
    assert "NEEDS YOU" not in tg_body and "NEED YOU" not in tg_body       # not actionable
    assert "⚠️" in tg_body                                                 # soft FYI


def test_unverified_fyi_is_once_ever():
    """After a confirmed send stamps the key, the same FYI must not re-fire."""
    led = _led([dict(position_id=2001, risk_usd=60.0, intended_usd=40.0)])
    _b1, _t1, fresh1 = build_digest(led, 12_000.0, 0, [], st={}, weekly=False,
                                    today=TODAY, now=NOW)
    assert "unverif_recon:2001" in fresh1
    stamped = {"unverif_recon:2001": str(NOW)}                            # simulate a sent+stamped run
    _b2, _t2, fresh2 = build_digest(led, 12_000.0, 0, [], st=stamped, weekly=False,
                                    today=TODAY, now=NOW + 86400)          # a day later
    assert "unverif_recon:2001" not in fresh2                             # once-ever, no weekly spam


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
