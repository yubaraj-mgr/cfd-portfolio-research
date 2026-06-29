"""
test_ea_source_parity.py — DETERMINISTIC drift guard: live MQL5 EA inputs vs Python source-of-truth.

This is the mechanical check the 31-agent audit (2026-06-29) effectively performed by hand — except
here it is a zero-judgment diff that runs in the test suite, so EA-vs-source drift can NEVER silently
reach live capital again. It would have caught BOTH bugs the audit found:
  - US500_NR7_Short EA risk 0.17 vs source 0.085  (2x live position-size error)
  - XAUUSD_EMA20_Reclaim EA RR 7.0 vs source 8.8  (stale take-profit)

Sources of truth (read live, nothing hand-copied):
  - RISK %  -> src.strategy.module_meta.MODULE_RISK_PCT[module]   (already RISK_SCALE-adjusted)
  - REWARD  -> the RR argument of the module's sim(...) call in portfolio_backtest_full.py
               (regex: `<RR>, <hold>, sym, "<MODULE>"`, robust to multi-line + varying hold int)

To extend: add a row to CHECKS. (ea_file, ea_input_name, kind, module_key)
Run standalone for the full table:  python tests/test_ea_source_parity.py
"""
import re
import sys
import pathlib
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EADIR = ROOT / "VPS_Migration_Package" / "MQL5" / "Experts"
PBF = ROOT / "portfolio_backtest_full.py"
TOL = 1e-6

# (EA file, EA input name, kind, source module key) — the deployment EAs carrying risk/RR inputs.
CHECKS = [
    ("US500_H1D1_PDL_Sweep_EA.mq5",        "M1_RiskPercent",       "risk", "US500_PDL_Sweep"),
    ("US500_H1D1_PDL_Sweep_EA.mq5",        "M1_RewardR",           "rr",   "US500_PDL_Sweep"),
    ("US500_H1D1_PDL_Sweep_EA.mq5",        "M2_RiskPercent",       "risk", "US500_NR7_Short"),
    ("US500_H1D1_PDL_Sweep_EA.mq5",        "M2_RewardR",           "rr",   "US500_NR7_Short"),
    ("XAUUSD_H1D1_Inside_Breakout_EA.mq5", "M1_RiskPercent",       "risk", "XAUUSD_InsideBreakout"),
    ("XAUUSD_H1D1_Inside_Breakout_EA.mq5", "M1_RewardR",           "rr",   "XAUUSD_InsideBreakout"),
    ("XAUUSD_H1D1_Inside_Breakout_EA.mq5", "M2_RiskPercent",       "risk", "XAUUSD_EMA20_Reclaim"),
    ("XAUUSD_H1D1_Inside_Breakout_EA.mq5", "M2_RewardR",           "rr",   "XAUUSD_EMA20_Reclaim"),
    ("EURUSD_FailedNR7_Short_EA.mq5",      "RiskPercent",          "risk", "EURUSD_FailedNR7_Short"),
    ("EURUSD_FailedNR7_Short_EA.mq5",      "RewardR",              "rr",   "EURUSD_FailedNR7_Short"),
    ("BTC_H1_D1_Stacked_Portfolio_EA.mq5", "RiskPercentPerModule", "risk", "BTC_EMA50_Long"),
    ("RV_Spread_XAUWTI_EA.mq5",            "RiskPercent",          "risk", "RV_Spread_XAUWTI"),
]


def ea_input(ea_file, name):
    """Read `input double <name> = <value>;` from an EA file. Returns float or None."""
    txt = (EADIR / ea_file).read_text(encoding="utf-8", errors="ignore")
    m = re.search(rf"input\s+double\s+{re.escape(name)}\s*=\s*([0-9]+\.?[0-9]*)", txt)
    return float(m.group(1)) if m else None


def pbf_rr(module):
    """Extract the RR arg of a module's sim(...) call from pbf: `<RR>, <hold>, sym, "<MODULE>"`."""
    txt = PBF.read_text(encoding="utf-8", errors="ignore")
    m = re.search(rf'([0-9]+\.[0-9]+)\s*,\s*\d+\s*,\s*sym\s*,\s*"{re.escape(module)}"', txt, re.DOTALL)
    return float(m.group(1)) if m else None


def _source_value(kind, module):
    from src.strategy.module_meta import MODULE_RISK_PCT
    if kind == "risk":
        return MODULE_RISK_PCT.get(module)
    if kind == "rr":
        return pbf_rr(module)
    raise ValueError(kind)


def build_rows():
    rows = []
    for ea_file, inp, kind, module in CHECKS:
        ea_val = ea_input(ea_file, inp)
        src_val = _source_value(kind, module)
        ok = (ea_val is not None and src_val is not None and abs(ea_val - src_val) <= TOL)
        rows.append((ea_file, inp, kind, module, ea_val, src_val, ok))
    return rows


@pytest.mark.parametrize("ea_file,inp,kind,module", [(c[0], c[1], c[2], c[3]) for c in CHECKS],
                         ids=[f"{c[0].split('.')[0]}:{c[1]}" for c in CHECKS])
def test_ea_matches_source(ea_file, inp, kind, module):
    ea_val = ea_input(ea_file, inp)
    src_val = _source_value(kind, module)
    assert ea_val is not None, f"{ea_file}: input '{inp}' not found"
    assert src_val is not None, f"source for {kind} '{module}' not found (module_meta / pbf)"
    assert abs(ea_val - src_val) <= TOL, (
        f"DRIFT {ea_file} {inp} ({kind} {module}): EA={ea_val} vs source={src_val}")


if __name__ == "__main__":
    rows = build_rows()
    print("=" * 96)
    print("EA  vs  SOURCE-OF-TRUTH  PARITY  (risk -> MODULE_RISK_PCT ; rr -> pbf sim() arg)")
    print("=" * 96)
    print(f"  {'EA':<38} {'input':<16} {'kind':<5} {'EA':>7} {'source':>7}  status")
    print("  " + "-" * 90)
    drift = 0
    for ea_file, inp, kind, module, ea_val, src_val, ok in rows:
        if not ok:
            drift += 1
        ea_s = "—" if ea_val is None else f"{ea_val:g}"
        sv_s = "—" if src_val is None else f"{src_val:g}"
        print(f"  {ea_file:<38} {inp:<16} {kind:<5} {ea_s:>7} {sv_s:>7}  {'OK' if ok else 'DRIFT <<<'}")
    print("  " + "-" * 90)
    print(f"  {len(rows)} checks, {drift} drift(s).", "ALL IN SYNC." if drift == 0 else "DRIFT DETECTED.")
    raise SystemExit(1 if drift else 0)
