"""
test_template_parity.py — DRIFT GUARD for the MT5 chart TEMPLATES (.tpl) used to deploy the book.

Sibling of test_ea_source_parity.py. That guard checks the EA .mq5 *defaults*; this one checks the
.tpl files that MT5 actually applies on deploy — because a template can silently override a correct EA
default (we found EURUSD_FailedNR7's template baking RiskPercent=1.0 over the locked 0.70). Every baked
risk%/RR in a deploy template must equal the Python source of truth.

Source of truth:
  RISK -> src.strategy.module_meta.MODULE_RISK_PCT[module]
  RR   -> RR arg of the module's sim(...) call in portfolio_backtest_full.py  (curve sleeves: fixed literal)

Regenerate templates after any source change:  python VPS_Migration_Package/generate_setup_templates.py
"""
import re, sys, pathlib, pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TPLDIR = ROOT / "VPS_Migration_Package" / "MQL5" / "Profiles" / "Templates"
PBF = ROOT / "portfolio_backtest_full.py"
TOL = 1e-6

# (tpl_file, baked_input, kind, source_module_or_literal)  — kind: "risk" | "rr" | "lit"
CHECKS = [
    ("US500_H1D1_PDL_Sweep_EA.tpl",        "M1_RiskPercent", "risk", "US500_PDL_Sweep"),
    ("US500_H1D1_PDL_Sweep_EA.tpl",        "M1_RewardR",     "rr",   "US500_PDL_Sweep"),
    ("US500_H1D1_PDL_Sweep_EA.tpl",        "M2_RiskPercent", "risk", "US500_NR7_Short"),
    ("US500_H1D1_PDL_Sweep_EA.tpl",        "M2_RewardR",     "rr",   "US500_NR7_Short"),
    ("XAUUSD_H1D1_Inside_Breakout_EA.tpl", "M1_RiskPercent", "risk", "XAUUSD_InsideBreakout"),
    ("XAUUSD_H1D1_Inside_Breakout_EA.tpl", "M1_RewardR",     "rr",   "XAUUSD_InsideBreakout"),
    ("XAUUSD_H1D1_Inside_Breakout_EA.tpl", "M2_RiskPercent", "risk", "XAUUSD_EMA20_Reclaim"),
    ("XAUUSD_H1D1_Inside_Breakout_EA.tpl", "M2_RewardR",     "rr",   "XAUUSD_EMA20_Reclaim"),
    ("EURUSD_FailedNR7_Short_EA.tpl",      "RiskPercent",    "risk", "EURUSD_FailedNR7_Short"),
    ("EURUSD_FailedNR7_Short_EA.tpl",      "RewardR",        "rr",   "EURUSD_FailedNR7_Short"),
    ("EURUSD_MR_DipFade_Long_EA.tpl",      "RiskPercent",    "risk", "EURUSD_MR_DipFade_Long"),
    ("EURUSD_MR_DipFade_Long_EA.tpl",      "RewardR",        "rr",   "EURUSD_MR_DipFade_Long"),
    ("USDCHF_MR_StretchFade_Short_EA.tpl", "RiskPercent",    "risk", "USDCHF_MR_StretchFade_Short"),
    ("USDCHF_MR_StretchFade_Short_EA.tpl", "RewardR",        "rr",   "USDCHF_MR_StretchFade_Short"),
    ("USTEC_Reclaim_NR7_EA.tpl",           "M1_RiskPercent", "risk", "USTEC_D1EMA50_Reclaim"),
    ("USTEC_Reclaim_NR7_EA.tpl",           "M1_RewardR",     "rr",   "USTEC_D1EMA50_Reclaim"),
    ("USTEC_Reclaim_NR7_EA.tpl",           "M2_RiskPercent", "risk", "USTEC_NR7_Short"),
    ("USTEC_Reclaim_NR7_EA.tpl",           "M2_RewardR",     "rr",   "USTEC_NR7_Short"),
    ("JPY_ThreePair_LongShort_Portfolio_EA.tpl", "AUD_Long_RiskPercent",  "risk", "AUDJPY_Long"),
    ("JPY_ThreePair_LongShort_Portfolio_EA.tpl", "AUD_Short_RiskPercent", "risk", "AUDJPY_Short"),
    ("JPY_ThreePair_LongShort_Portfolio_EA.tpl", "USD_Long_RiskPercent",  "risk", "USDJPY_Long"),
    ("JPY_ThreePair_LongShort_Portfolio_EA.tpl", "USD_Short_RiskPercent", "risk", "USDJPY_Short"),
    ("BTC_H1_D1_Stacked_Portfolio_EA.tpl", "Risk_Momentum",  "risk", "BTC_Momentum_Long"),
    ("BTC_H1_D1_Stacked_Portfolio_EA.tpl", "Risk_D1Bear",    "risk", "BTC_D1Bear_Short"),
    ("BTC_H1_D1_Stacked_Portfolio_EA.tpl", "Risk_H4PDH2",    "risk", "BTC_H4PDH2_Short"),
    ("Indices_ORB_USTEC.tpl",              "ORB_RiskPercent","risk", "USTEC_ORB_Long"),
    ("Indices_ORB_USTEC.tpl",              "ORB_RewardR",    "lit",  5.0),
    ("Indices_ORB_US500.tpl",              "ORB_RiskPercent","risk", "US500_ORB_Long"),
    ("Indices_ORB_US500.tpl",              "ORB_RewardR",    "lit",  5.0),
    ("WTI_Donchian55_Short_EA.tpl",        "RiskPercent",    "risk", "WTI_Donchian55_Short"),
    ("WTI_Donchian55_Short_EA.tpl",        "RewardR",        "lit",  2.0),
    ("Equity_Friday_Long_US500.tpl",       "RiskPercent",    "risk", "EQ_Friday_Long"),
    ("Equity_Friday_Long_USTEC.tpl",       "RiskPercent",    "risk", "EQ_Friday_Long"),
    ("Carry_Long_EA.tpl",                  "RiskPercentPerPair", "risk", "Carry_Long"),
    ("RV_Spread_USTEC_US500_EA.tpl",       "RiskPercent",    "risk", "RV_Spread_MR"),
    ("RV_Spread_XAUWTI_EA.tpl",            "RiskPercent",    "risk", "RV_Spread_XAUWTI"),
]


def tpl_input(tpl_file, name):
    p = TPLDIR / tpl_file
    raw = p.read_bytes()
    txt = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8")
    txt = txt.replace("\r\n", "\n")
    m = re.search(rf"(?m)^{re.escape(name)}=([0-9]+\.?[0-9]*)\s*$", txt)
    return float(m.group(1)) if m else None


def pbf_rr(module):
    txt = PBF.read_text(encoding="utf-8", errors="ignore")
    m = re.search(rf'([0-9]+\.[0-9]+)\s*,\s*\d+\s*,\s*sym\s*,\s*"{re.escape(module)}"', txt, re.DOTALL)
    return float(m.group(1)) if m else None


def source_value(kind, key):
    from src.strategy.module_meta import MODULE_RISK_PCT
    if kind == "risk": return MODULE_RISK_PCT.get(key)
    if kind == "rr":   return pbf_rr(key)
    if kind == "lit":  return float(key)
    raise ValueError(kind)


@pytest.mark.parametrize("tpl,inp,kind,key", CHECKS,
                         ids=[f"{c[0].split('.')[0]}:{c[1]}" for c in CHECKS])
def test_template_matches_source(tpl, inp, kind, key):
    ea_val = tpl_input(tpl, inp)
    src_val = source_value(kind, key)
    assert ea_val is not None, f"{tpl}: baked input '{inp}' not found (regenerate templates)"
    assert src_val is not None, f"source for {kind} '{key}' not found"
    assert abs(ea_val - src_val) <= TOL, f"TEMPLATE DRIFT {tpl} {inp}: tpl={ea_val} vs source={src_val}"


if __name__ == "__main__":
    print("=" * 92)
    print("TEMPLATE  vs  SOURCE-OF-TRUTH  PARITY  (deploy .tpl inputs)")
    print("=" * 92)
    print(f"  {'template':34s} {'input':22s} {'tpl':>7} {'source':>7}  status")
    print("  " + "-" * 86)
    drift = 0
    for tpl, inp, kind, key in CHECKS:
        ev, sv = tpl_input(tpl, inp), source_value(kind, key)
        ok = ev is not None and sv is not None and abs(ev - sv) <= TOL
        if not ok: drift += 1
        es = "—" if ev is None else f"{ev:g}"; ss = "—" if sv is None else f"{sv:g}"
        print(f"  {tpl.split('.')[0]:34s} {inp:22s} {es:>7} {ss:>7}  {'OK' if ok else 'DRIFT <<<'}")
    print("  " + "-" * 86)
    print(f"  {len(CHECKS)} checks, {drift} drift(s).", "ALL IN SYNC." if not drift else "DRIFT DETECTED.")
    raise SystemExit(1 if drift else 0)
