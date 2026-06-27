"""
Run the FULL CURRENT portfolio (strategy logic UNCHANGED) on Dukascopy data —
a second-broker robustness check + DEEPER history (Dukascopy: gold 2004, indices 2011,
FX ~2003 vs IC Markets 2018). Reuses portfolio_backtest_full.main() verbatim; only the
data folder and the OUTPUT folder are redirected, so the canonical IC Markets results
(portfolio_trades.csv etc. in the project root) are NEVER touched.

Outputs -> research/dukascopy/output/  (portfolio_trades.csv, portfolio_report.txt, ...)

CAVEATS (read before comparing):
  - SERVER TIME may differ from IC Markets (UTC+2/+3). Session-timed modules (ORB 16-17h,
    JPY Asia/NY hours) can misalign if Dukascopy's server tz differs -> interpret those
    modules with care; non-session modules (EMA reclaim, NR7, breakouts, MR, gold) are the
    clean robustness signal.
  - COST model is IC Markets' (SPREAD_PRICE); Dukascopy spreads differ slightly.
  - Indices/BTC are CFDs with different underlying adjustments than IC Markets.
This is a robustness + deeper-history probe, NOT a byte-identical reproduction.

Run:  PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python research/dukascopy/run_dukascopy_portfolio.py
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import portfolio_backtest_full as pbf  # noqa: E402

DATA = ROOT / "research" / "dukascopy" / "data"
OUTP = ROOT / "research" / "dukascopy" / "output"
OUTP.mkdir(parents=True, exist_ok=True)

# Redirect data IN and reports OUT (canonical project-root files stay untouched).
pbf.CANDLE_2018 = DATA
pbf.SHORT_HUNT = DATA
pbf.BTC_DIR = DATA
pbf.OUT_DIR = OUTP

sys.argv = [sys.argv[0]]   # no module-filter args -> full book, out_suffix=""
pbf.main()
