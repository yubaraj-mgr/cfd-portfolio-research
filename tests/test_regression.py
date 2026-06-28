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
# RE-BASELINED 2026-06-28 — DROUGHT REBALANCE of MODULE_RISK_PCT (sizing only, no
# logic/trade-list change). Bumped USTEC_ORB_Long + US500_ORB_Long 0.25->0.50 and
# AUDJPY_Long 0.42->0.70 (under-sized drought-winners); trimmed US500_NR7_Short
# 0.17->0.085 and USTEC_NR7_Short 0.10->0.05 (weak + drought-toxic shorts). See
# research/dukascopy/experiment1_rebalance.py. trades.csv hash is UNCHANGED (no
# risk_pct column -> trade list identical, R-stats identical PF 1.55 / SumR 6332R /
# N 15,449); only equity.csv + report change. IC-book MaxDD -30.2% -> -30.4%
# (recent era unchanged by design; the benefit is the deep-history drought tail
# -73% -> -56%, which the IC-only backtest does not contain).
# Prior re-baseline 2026-06-27: ORB-integrated book (PF 1.55, N 15,449).
BASELINE = {
    "portfolio_trades.csv": "7F14FEED77F315CDFA9064CCFBDCB11F9F834A3BFD67177E2C099AF05B84F61C",
    "portfolio_equity.csv": "A5A55E753A04B1FA75318204E6FC35AD26307E70008C8A0EB03D433560729F87",
}
# Canonical UTF-8 normalization of the report with the per-run "Generated :" line
# removed (the box-drawing chars are BOM-less UTF-8).
REPORT_NO_TS_BASELINE = "286FBF46B1C797C6B6AC34E588B3D482EEA7475E5405422DF839C72C451C5712"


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
        print("SKIP test_backtest_output_matches_baseline: data folders not found")
        return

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
