"""
generate_setup_templates.py — author the MT5 chart templates (.tpl) for the LOCKED book so that
EVERY deployed EA's risk%/RR comes straight from the Python source of truth (no hand-typed values).

Why this exists: the EA .mq5 *defaults* are parity-verified by tests/test_ea_source_parity.py, but the
.tpl TEMPLATES are what MT5 actually applies on deploy — and a template can silently override the EA's
correct default (we found EURUSD_FailedNR7's template baking RiskPercent=1.0 over the locked 0.70). This
generator bakes risk% from module_meta.MODULE_RISK_PCT and RR from portfolio_backtest_full.py, so the
template is correct by construction. tests/test_template_parity.py then guards it mechanically.

Run:  python VPS_Migration_Package/generate_setup_templates.py
Out:  VPS_Migration_Package/MQL5/Profiles/Templates/<EA>.tpl   (UTF-16LE, CRLF — MT5 native)
"""
import re, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.strategy.module_meta import MODULE_RISK_PCT

PBF = ROOT / "portfolio_backtest_full.py"
TPLDIR = ROOT / "VPS_Migration_Package" / "MQL5" / "Profiles" / "Templates"
BASE   = TPLDIR.parent / "Templates" / "_base_skeleton.tpl"   # written below if missing

def pbf_rr(module):
    txt = PBF.read_text(encoding="utf-8", errors="ignore")
    m = re.search(rf'([0-9]+\.[0-9]+)\s*,\s*\d+\s*,\s*sym\s*,\s*"{re.escape(module)}"', txt, re.DOTALL)
    return float(m.group(1)) if m else None

def R(module):  # risk% from source
    v = MODULE_RISK_PCT.get(module)
    if v is None: raise KeyError(f"MODULE_RISK_PCT missing {module}")
    return v

# ── SPEC: (tpl_name, ea_name, symbol, period_minutes, [(input_name, value), ...]) ──────────────
# value strings are derived from source where possible. period: 60=H1, 15=M15.
SPEC = [
    ("US500_H1D1_PDL_Sweep_EA",        "US500_H1D1_PDL_Sweep_EA",        "US500",  60,
        [("M1_RiskPercent", R("US500_PDL_Sweep")), ("M1_RewardR", pbf_rr("US500_PDL_Sweep")),
         ("M2_RiskPercent", R("US500_NR7_Short")), ("M2_RewardR", pbf_rr("US500_NR7_Short"))]),
    ("XAUUSD_H1D1_Inside_Breakout_EA", "XAUUSD_H1D1_Inside_Breakout_EA", "XAUUSD.ecn", 60,
        [("M1_RiskPercent", R("XAUUSD_InsideBreakout")), ("M1_RewardR", pbf_rr("XAUUSD_InsideBreakout")),
         ("M2_RiskPercent", R("XAUUSD_EMA20_Reclaim")), ("M2_RewardR", pbf_rr("XAUUSD_EMA20_Reclaim"))]),
    ("EURUSD_FailedNR7_Short_EA",      "EURUSD_FailedNR7_Short_EA",      "EURUSD.ecn", 60,
        [("RiskPercent", R("EURUSD_FailedNR7_Short")), ("RewardR", pbf_rr("EURUSD_FailedNR7_Short"))]),
    ("EURUSD_MR_DipFade_Long_EA",      "EURUSD_MR_DipFade_Long_EA",      "EURUSD.ecn", 60,
        [("RiskPercent", R("EURUSD_MR_DipFade_Long")), ("RewardR", pbf_rr("EURUSD_MR_DipFade_Long"))]),
    ("USDCHF_MR_StretchFade_Short_EA", "USDCHF_MR_StretchFade_Short_EA", "USDCHF.ecn", 60,
        [("RiskPercent", R("USDCHF_MR_StretchFade_Short")), ("RewardR", pbf_rr("USDCHF_MR_StretchFade_Short"))]),
    ("USTEC_Reclaim_NR7_EA",           "USTEC_Reclaim_NR7_EA",           "UT100",  60,
        [("M1_RiskPercent", R("USTEC_D1EMA50_Reclaim")), ("M1_RewardR", pbf_rr("USTEC_D1EMA50_Reclaim")),
         ("M2_RiskPercent", R("USTEC_NR7_Short")), ("M2_RewardR", pbf_rr("USTEC_NR7_Short"))]),
    ("JPY_ThreePair_LongShort_Portfolio_EA", "JPY_ThreePair_LongShort_Portfolio_EA", "USDJPY.ecn", 60,
        [("AUD_Long_RiskPercent", R("AUDJPY_Long")), ("AUD_Short_RiskPercent", R("AUDJPY_Short")),
         ("USD_Long_RiskPercent", R("USDJPY_Long")), ("USD_Short_RiskPercent", R("USDJPY_Short"))]),
    ("BTC_H1_D1_Stacked_Portfolio_EA", "BTC_H1_D1_Stacked_Portfolio_EA", "BTCUSD", 60,
        [("Risk_Momentum", R("BTC_Momentum_Long")), ("Risk_D1Bear", R("BTC_D1Bear_Short")),
         ("Risk_H4PDH2", R("BTC_H4PDH2_Short"))]),
    ("Indices_ORB_USTEC",              "Indices_ORB_Session_Breakout_EA", "UT100", 15,
        [("ORB_RiskPercent", R("USTEC_ORB_Long")), ("ORB_RewardR", 5.0)]),
    ("Indices_ORB_US500",              "Indices_ORB_Session_Breakout_EA", "US500", 15,
        [("ORB_RiskPercent", R("US500_ORB_Long")), ("ORB_RewardR", 5.0)]),
    ("WTI_Donchian55_Short_EA",        "WTI_Donchian55_Short_EA",        "USOUSD", 60,
        [("RiskPercent", R("WTI_Donchian55_Short")), ("RewardR", 2.0)]),
    ("Equity_Friday_Long_US500",       "Equity_Friday_Long_EA",          "US500",  60,
        [("RiskPercent", R("EQ_Friday_Long"))]),
    ("Equity_Friday_Long_USTEC",       "Equity_Friday_Long_EA",          "UT100",  60,
        [("RiskPercent", R("EQ_Friday_Long"))]),
    ("Carry_Long_EA",                  "Carry_Long_EA",                  "AUDJPY.ecn", 60,
        [("RiskPercentPerPair", R("Carry_Long"))]),
    ("RV_Spread_USTEC_US500_EA",       "RV_Spread_USTEC_US500_EA",       "UT100",  60,
        [("RiskPercent", R("RV_Spread_MR"))]),
    ("RV_Spread_XAUWTI_EA",            "RV_Spread_XAUWTI_EA",            "XAUUSD.ecn", 60,
        [("RiskPercent", R("RV_Spread_XAUWTI"))]),
]

def fmt(v):
    if isinstance(v, float):
        return ("%f" % v).rstrip("0").rstrip(".") if v != int(v) else str(int(v))
    return str(v)

def expert_block(ea, inputs):
    lines = ["<expert>", f"name={ea}", f"path=Experts\\{ea}.ex5", "expertmode=1", "<inputs>"]
    for k, v in inputs:
        if v is None:
            raise ValueError(f"{ea}: input {k} resolved to None (source lookup failed)")
        lines.append(f"{k}={fmt(v)}")
    lines += ["</inputs>", "</expert>"]
    return "\r\n".join(lines)

def load_skeleton():
    """Return (head, tail) split around the <expert> block from a known-good base template."""
    # Prefer an existing EA template in the terminal as the structural base.
    cand = [
        pathlib.Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Profiles\Templates\EURUSD_FailedNR7_Short_EA.tpl"),
    ]
    src = next((c for c in cand if c.exists()), None)
    if src is None:
        raise FileNotFoundError("no base skeleton template found")
    raw = src.read_bytes()
    txt = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8")
    txt = txt.replace("\r\n", "\n")
    head, _, rest = txt.partition("<expert>")
    _, _, tail = rest.partition("</expert>")
    return head.rstrip("\n"), tail.lstrip("\n")

def patch_header(head, symbol, period_min):
    head = re.sub(r"(?m)^symbol=.*$", f"symbol={symbol}", head, count=1)
    head = re.sub(r"(?m)^period_type=.*$", "period_type=0", head, count=1)
    head = re.sub(r"(?m)^period_size=.*$", f"period_size={period_min}", head, count=1)
    return head

def main():
    head0, tail0 = load_skeleton()
    TPLDIR.mkdir(parents=True, exist_ok=True)
    written = []
    for tpl_name, ea, symbol, period_min, inputs in SPEC:
        head = patch_header(head0, symbol, period_min)
        body = head + "\n" + expert_block(ea, inputs) + "\n\n" + tail0
        body = body.replace("\r\n", "\n").replace("\n", "\r\n")
        out = TPLDIR / f"{tpl_name}.tpl"
        out.write_bytes(b"\xff\xfe" + body.encode("utf-16-le"))
        baked = ", ".join(f"{k}={fmt(v)}" for k, v in inputs)
        written.append((tpl_name, ea, symbol, "M15" if period_min == 15 else "H1", baked))
    print(f"Wrote {len(written)} templates to {TPLDIR}\n")
    print(f"  {'template':34s} {'symbol':10s} {'tf':4s} inputs")
    print("  " + "-" * 100)
    for tpl_name, ea, symbol, tf, baked in written:
        print(f"  {tpl_name:34s} {symbol:10s} {tf:4s} {baked}")

if __name__ == "__main__":
    main()
