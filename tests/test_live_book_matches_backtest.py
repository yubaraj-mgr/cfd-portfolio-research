"""
Live book == deployed/backtest book.

Two guards against live-vs-backtest drift:
  1. The engine sizes every module from the risk-tuned MODULE_RISK_PCT (the same
     map the backtest + sleeves use) — NOT the stale reports/risk_allocation.csv.
  2. portfolio_live.evaluate() never emits a CUT module (the leave-one-out prune
     set), even though build_btc_trades()/gbpjpy_long() still generate some.
"""

import logging
import pathlib
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.strategy.module_meta import MODULE_RISK_PCT, CUT_MODULES
from src.strategy import portfolio_live


def test_engine_risk_equals_calibrated_map():
    from src.execution.portfolio_engine import LivePortfolioEngine
    eng = LivePortfolioEngine(client=None, logger=logging.getLogger("t"),
                              mode="dry-run", risk_map={"AUDJPY_Long": 0.249})  # stale CSV value
    # the calibrated map wins over the stale CSV for every module it covers
    for m, rk in MODULE_RISK_PCT.items():
        assert eng.risk_for(m) == rk, f"{m}: engine {eng.risk_for(m)} != calibrated {rk}"
    # AUDJPY_Long must come from the calibrated map (0.35), NOT the injected CSV 0.249
    assert eng.risk_for("AUDJPY_Long") == MODULE_RISK_PCT["AUDJPY_Long"] == 0.35


def _write_h1(path, symbol):
    rows = pd.DataFrame({
        "DATE": ["2024.01.01"] * 3,
        "TIME": ["08:00:00", "09:00:00", "10:00:00"],
        "OPEN": [1.05, 1.05, 1.05], "HIGH": [1.06, 1.06, 1.06],
        "LOW": [1.04, 1.04, 1.04], "CLOSE": [1.05, 1.05, 1.05],
    })
    rows.to_csv(path / f"{symbol}_H1.csv", index=False)


def test_evaluate_filters_cut_modules(tmp_path, monkeypatch):
    _write_h1(tmp_path, "EURUSD.a")
    cut = sorted(CUT_MODULES)[0]

    def _trade(module):
        df = portfolio_live.pbf.load_h1("EURUSD.a")   # patched loader -> registers synth bar
        synth = df["dt"].iloc[-1]
        return [dict(symbol="EURUSD.a", module=module, side="long", stop_dist=0.001,
                     sl=1.04, tp=1.10, entry_px=1.05, entry_dt=synth)]

    monkeypatch.setattr(portfolio_live, "BUILDERS",
                        [lambda: _trade(cut), lambda: _trade("AUDJPY_Long")])
    sigs = portfolio_live.evaluate(tmp_path)
    mods = {s["module"] for s in sigs}
    assert cut not in mods, f"CUT module {cut} leaked into live signals"
    assert "AUDJPY_Long" in mods, "non-cut module was wrongly dropped"


if __name__ == "__main__":
    test_engine_risk_equals_calibrated_map()
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
