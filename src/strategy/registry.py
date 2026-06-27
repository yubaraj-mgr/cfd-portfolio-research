"""
Strategy registry — name -> strategy module.

Each strategy module exposes: NAME, SYMBOL, SIDE (+1/-1), RR, MAX_HOLD,
stop_dist_fn(row), and build(h_raw, d_raw) -> DataFrame with `signal` and
`stop_dist` columns.

Only ONE module is wired up for now (per the "start with one simple module"
plan). Adding another live module = add a file in src/strategy/ and register it
here; nothing else changes.
"""

from src.strategy import eurusd_failed_nr7
from src.strategy import eurusd_mr_dipfade
from src.strategy import usdjpy_mr_dipfade
from src.strategy import usdchf_mr_stretch

STRATEGIES = {
    eurusd_failed_nr7.NAME: eurusd_failed_nr7,
    eurusd_mr_dipfade.NAME: eurusd_mr_dipfade,
    usdjpy_mr_dipfade.NAME: usdjpy_mr_dipfade,
    usdchf_mr_stretch.NAME: usdchf_mr_stretch,
}


def get_strategy(name):
    return STRATEGIES[name]


def list_strategies():
    return sorted(STRATEGIES)
