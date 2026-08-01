"""
Golden-master regression test (the migration safety gate from the Step 3
migration plan).

Re-runs portfolio_backtest_full.py end-to-end and asserts the output artifacts
are byte-identical to the frozen baseline captured in Step 1:
  - portfolio_trades.csv   (full SHA-256)
  - portfolio_equity.csv   (full SHA-256)
  - portfolio_report.txt   (SHA-256 with the per-run "Generated :" line removed)

This is the test that makes every future extraction/refactor safe: run it before
and after a change; identical hashes == identical behavior. If the data folders
are not present, the test SKIPS (prints SKIP and passes) rather than failing.

NOTE: this re-runs the real backtest and therefore OVERWRITES the output files
in the project root with (expected-identical) content. It also sets
PYTHONIOENCODING=utf-8 for the subprocess to work around the known cp1252
console-encoding crash (a separate, still-unfixed issue).

Runnable: `python tests/test_regression.py` or `pytest tests/test_regression.py`.
"""

import sys
import os
import hashlib
import subprocess
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config  # noqa: E402

# Frozen baseline hashes.
# RE-BASELINED 2026-07-04 (10) — MINI FLIP (user order "delete the live, only keep mini"):
# MODULE_RISK_PCT["EURUSD_MR_DipFade_Long"] 1.079 -> 0.5 (the mini v5 override; full weight
# blows the mini root DD -32 -> -44.6%). trades CSV hash UNCHANGED (same trades, same costs
# — risk_pct only enters the equity compounding + the report header), equity + report
# re-baselined. The live book is now MINI v5 (5/11 modules executable; US500_ORB + 5
# structure longs pending live paths). History: (9) gate-audit cost rebalance, below.
# 2026-07-03 (9) — GATE-AUDIT COST REBALANCE (docs/GATE_CALIBRATION_AUDIT.md):
# (a) BlackBull FX costs rebalanced to measured bar-median spreads with commission
# zeroed (plain symbols are spread-only; AUDJPY was ~1.7x under-costed, others ~neutral
# composition swaps); (b) WTI added to SPREAD_PRICE at 0.12 (was SILENTLY ZERO — root
# book unaffected, WTI is live/deep-only); (c) BTC swap to broker spec (1.7x more
# negative on longs); (d) SHORT stop-outs pay one extra median spread (ask-side
# trigger — both live short SLs fired at 3.8x/4.7x spread spikes, unseen by bid bars).
# HONEST HEADLINE (root 2018+): SumR 4,726.2R (was 4,881.6), PF 1.39 (was 1.41),
# maxDD -39.9% (was -38.5%). All modules still TRADE except USDCHF_MR -> MARGINAL.
# History: (8/8b) THE HONESTY RE-COST, below.
# 2026-07-02 (8) — THE HONESTY RE-COST, final (external audit,
# docs/FABLE5_DESK_AUDIT.md). Three sim/cost fixes: (a) ENTRY-BAR exit checks (10.3% of
# trades touched SL in the entry hour; old sim exit-checked a bar late); (b) GAP-AWARE
# fills (a bar opening beyond the stop fills at the OPEN — 1,608 historical SL exits
# gapped through); (c) overnight SWAP modeled SCALE-FREE (SWAP_FRAC_NIGHT: fraction of
# the trade's own price per calendar night, BlackBull 2026-07-02 rates; two earlier swap
# implementations were killed by review — a 7/5 weekend double-count, then fixed price
# units that overcharged low-price history ~9x).
# HONEST HEADLINE (root 2018+): SumR 4,881.6R, maxDD -38.5% (was -22.0%), PF 1.41.
# Return ~unchanged vs the optimistic model; the RISK was what was understated.
# All live modules survive (USTEC_D1EMA50_Reclaim +269R TRADE after the swap-bug fix).
# DEEP 26yr honest: +4,263R (was +7,259R), PF 1.18, drought 2013-17 NET NEGATIVE
# (-136wR, was +54.5wR) at today's swap rates, ~9.8yrs max underwater. Plan on these.
# (An intermediate regen read +4,274R/PF 1.19 before the review fixes, e.g. the NaT
# swap guard, landed; final artifact 2026-07-02 19:09 = 4,262.82R — quote 4,263R.)
# History: (7) same fixes w/ swap bugs (superseded same day); 2026-07-01(6) gold spread
# 0.09->0.19; 06-29(5) RISK-TUNE; (4) realistic ceiling; (3) RISK_SCALE=1.0; (2) 0.80
# trim; (1) drought rebalance; 06-27 ORB.
BASELINE = {
    "portfolio_trades.csv": "56DBDDF7E46179063B138051816E86235A01D46B4F0B10961FD016E446F03ADA",
    "portfolio_equity.csv": "F30B9F542C5C611B8BAA54B3D4D5D2B35B68A905A57EDC785D10F2B0F78B4ED9",
}
# Canonical UTF-8 normalization of the report with the per-run "Generated :" line
# removed (the box-drawing chars are BOM-less UTF-8).
# 8b (2026-07-02): report hash ONLY re-baselined after the RV sleeve kill — the header's
# "Risk: per-strategy fixed (0.06-2.00%/trade)" line reads the MODULE_RISK_PCT min, which the
# killed RV modules (0.0) changed to "0.00-2.00%". Trades/equity hashes UNCHANGED (RV was never
# in the pbf book) — the backtest itself is byte-identical to baseline 8.
# 9 (2026-07-03): all three re-baselined for the gate-audit cost rebalance (see above).
REPORT_NO_TS_BASELINE = "13E81C5D64EEB2336DC6FF687364819DCA63C92B7A283CFA6749E7EC5765B177"


def _sha256_bytes(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _sha256_report_no_timestamp(path):
    text = path.read_text(encoding="utf-8")
    kept = [ln for ln in text.splitlines() if not ln.startswith("Generated :")]
    return hashlib.sha256("\n".join(kept).encode("utf-8")).hexdigest().upper()


def _data_available():
    return all(p.exists() for p in (config.CANDLE_2018, config.SHORT_HUNT, config.BTC_DIR))


def test_backtest_output_matches_baseline():
    if not _data_available():
        import pytest
        pytest.skip("data folders not found — golden-master regression cannot run here")

    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"   # work around cp1252 console crash
    subprocess.run(
        [sys.executable, "portfolio_backtest_full.py"],
        cwd=str(ROOT), env=env, check=True,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    for fname, expected in BASELINE.items():
        got = _sha256_bytes(ROOT / fname)
        assert got == expected, f"{fname}: {got} != baseline {expected}"

    got_report = _sha256_report_no_timestamp(ROOT / "portfolio_report.txt")
    assert got_report == REPORT_NO_TS_BASELINE, (
        f"portfolio_report.txt (no timestamp): {got_report} != baseline "
        f"{REPORT_NO_TS_BASELINE}"
    )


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
