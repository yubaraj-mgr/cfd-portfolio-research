"""
LIVE ROSTER GUARD — the module set the live adapter EMITS == the intended live book.

The gap this closes (found 2026-07-14 while auditing the live-vs-backtest split):
src/strategy/portfolio_live.py::BUILDERS is an 11-module book expressed as 6 hand-
written lambda lines. NOTHING asserted that the roster is complete. Deleting one line
(e.g. the audjpy_long lambda, or the ORB lambda that carries the mini's BIGGEST weight
at 1.00%) would silently stop trading that module and EVERY existing test would still
pass — the engine would just never see the signal again. On a fat-tailed book where a
few 1:7 runners carry all the P&L, a dropped entry is real money.

HOW THE EMITTED SET IS DERIVED (no fabricated map, no MT5, no real data):
every builder labels its trades by passing `module` to pbf.sim(h, sig, side, stop_fn,
rr, max_hold, symbol, MODULE, ...). So we stub the four data loaders with tiny synthetic
OHLC frames, spy on pbf.sim, and run the roster's builders. What each builder passes to
sim IS its module label — derived by executing the builder's own labelling code, so the
dynamic names come out honestly too:
  * build_orb_indices_trades builds "US500_ORB_Long" from an f-string over its `syms`
    arg (the live lambda passes syms=("US500.a",) — USTEC_ORB_Long is CUT),
  * build_structure_trades reads the 5 names out of pbf.STRUCT_SPECS.
A hardcoded builder->modules table in this test would be a copy of pbf that could drift;
this cannot. Stubbed sim returns [] -> no simulation, no signals needed, ~instant.

We call the builders DIRECTLY, not through evaluate(): evaluate() deliberately swallows
builder exceptions (_report_builder_failure keeps the engine alive), which would turn a
broken builder into a silently-empty roster. Here a raising builder must fail loudly.

NOT a golden-master test: it reads pbf, never runs pbf.main().
"""

import pathlib
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import portfolio_backtest_full as pbf
from src.strategy import portfolio_live
from src.strategy.module_meta import CUT_MODULES, MODULE_META, MODULE_RISK_PCT

# The deployed live book = MINI v5, ALL 11/11 modules (mini flip 2026-07-04).
LIVE_BOOK_SIZE = 11


def _intended_book() -> set:
    """The book the desk INTENDS to trade live: risk-mapped, not cut, non-zero weight."""
    return {m for m, r in MODULE_RISK_PCT.items() if m not in CUT_MODULES and r > 0}


def _bars(n: int, minutes: int, start: str = "2024-01-02") -> pd.DataFrame:
    """A fresh synthetic OHLC frame in loader shape (dt/open/high/low/close). Builders
    MUTATE their frame (h["atr14"] = ...), so every call must get its own copy."""
    dt = pd.date_range(start, periods=n, freq=f"{minutes}min")
    px = 100.0 + np.sin(np.arange(n) / 7.0)
    return pd.DataFrame({"dt": dt, "open": px, "high": px + 0.5,
                         "low": px - 0.5, "close": px})


def _emitted_book(monkeypatch) -> set:
    """Run the live BUILDERS roster on stub data and return the module labels the
    builders hand to sim() — i.e. the modules the live adapter can actually emit."""
    seen = []

    def spy_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module, **kw):
        seen.append(module)
        return []          # no trades: we only want the label, not a simulation

    monkeypatch.setattr(pbf, "sim", spy_sim)
    monkeypatch.setattr(pbf, "load_h1",  lambda s: _bars(600, 60))
    monkeypatch.setattr(pbf, "load_d1",  lambda s: _bars(400, 1440, "2023-06-01"))
    monkeypatch.setattr(pbf, "load_h4",  lambda s: _bars(300, 240))
    monkeypatch.setattr(pbf, "load_m15", lambda s: _bars(600, 15))

    for i, build in enumerate(portfolio_live.BUILDERS):
        build()            # a builder that raises here is a WIRING BUG -> loud failure
        assert seen, f"BUILDERS[{i}] emitted no module at all"
    return set(seen)


def test_live_roster_emits_exactly_the_intended_book(monkeypatch):
    emitted = _emitted_book(monkeypatch)
    intended = _intended_book()

    missing = intended - emitted          # in the book, but NOTHING generates its signal
    extra = emitted - intended            # traded live, but not in the intended book
    assert not missing, (
        f"live book modules with NO builder in portfolio_live.BUILDERS -> they would "
        f"NEVER trade live: {sorted(missing)}")
    assert not extra, (
        f"BUILDERS emits modules that are CUT or zero-weight -> the engine would trade "
        f"a module the book does not want: {sorted(extra)}")
    assert emitted == intended
    assert len(emitted) == LIVE_BOOK_SIZE, (
        f"live book must be the 11 MINI v5 modules, got {len(emitted)}: {sorted(emitted)}")


def test_live_roster_emits_no_cut_module(monkeypatch):
    # Defence in depth: evaluate() also filters CUT_MODULES, but a CUT builder wired back
    # into BUILDERS is a bug even when that filter catches it (it means the cut decision
    # and the roster disagree). Every emitted module must also be a known module.
    emitted = _emitted_book(monkeypatch)
    assert not (emitted & CUT_MODULES), sorted(emitted & CUT_MODULES)
    assert not (emitted - set(MODULE_META)), \
        f"builder emits a module absent from MODULE_META (no magic/meta): " \
        f"{sorted(emitted - set(MODULE_META))}"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
