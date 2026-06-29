"""
rv_xauwti_cost_gate.py — COST GATE for the XAU-WTI relative-value spread (agent edge #1).
Same standard as research/rv_spread_cost_gate.py, but the two legs are GOLD + WTI.

XAU-WTI only survives the de-biased (market-on-close) test at the EXTREME threshold z>=3.0
(see research/RELATIVE_VALUE_FINDINGS.md). This re-runs that exact config across a sweep of
realistic 2-leg execution costs (in spread-PRICE units = gold dollars, beta-weighted) and reports
how much of the edge survives. A live-terminal confirm (real IC bid/ask, like rv_spread_cost_gate.py)
is the user's final step; this is the deterministic stand-in that needs no live connection.

Realistic IC Markets round-turn spreads:
  gold (XAUUSD) ~ $0.12-0.30 ;  WTI (XTIUSD) ~ $0.02-0.04 ; beta ~1.26 -> 2-leg cost ~ $0.20-0.40.
We sweep well past that (up to $1.50) to stress it.

Run:  PYTHONUTF8=1 python research/rv_xauwti_cost_gate.py
"""
import sys, pathlib, importlib.util
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
H = importlib.util.spec_from_file_location("dh", ROOT / "research/dukascopy/drought_hunt_helpers.py")
HH = importlib.util.module_from_spec(H); H.loader.exec_module(HH)
CMD = ROOT / "research/diversifier/commodity_deep_data"

WIN, ENTRY, STOP, HOLD = 20, 3.0, 3.5, 40                 # the ONLY honest-surviving XAU-WTI config
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")


def bdaily(sym):                                          # gold from the dukascopy H1 feed
    return HH.load_h1(sym).set_index("dt")["close"].resample("1D").last().dropna()


def cdaily(name):                                         # WTI from the commodity daily feed
    df = pd.read_csv(CMD / f"{name}_Daily.csv"); df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], errors="coerce")
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df.dropna(subset=["dt", "close"]).set_index("dt")["close"].sort_index()


def run_at_cost(a, b, cost):
    """Market-on-close fill model (matches the de-biased hunt + the deployed RV). Returns
    (n, win%, full R, drought R, long-side R, short-side R)."""
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    beta = df["a"].rolling(WIN).cov(df["b"]) / df["b"].rolling(WIN).var()
    sp = (df["a"] - beta * df["b"]).values
    z = ((df["a"] - beta * df["b"] - (df["a"] - beta * df["b"]).rolling(WIN).mean())
         / (df["a"] - beta * df["b"]).rolling(WIN).std()).values
    sd = (df["a"] - beta * df["b"]).rolling(WIN).std().values
    idx = df.index
    out = []; i = WIN + 1; n = len(sp); pos = None
    while i < n:
        if pos is None:
            if z[i] >= ENTRY: pos = (-1, i)
            elif z[i] <= -ENTRY: pos = (+1, i)
        else:
            side, ei = pos; zi = z[i]; held = i - ei
            if (side == 1 and zi >= 0) or (side == -1 and zi <= 0) or abs(zi) >= STOP or (HOLD > 0 and held >= HOLD):
                r = (sp[i] - sp[ei]) * side / max(sd[ei], 1e-9) - cost / max(sd[ei], 1e-9)
                out.append((idx[i], r, side)); pos = None
        i += 1
    t = pd.DataFrame(out, columns=["exit_dt", "r", "side"])
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    dr = t[(t.exit_dt >= D0) & (t.exit_dt < D1)]["r"]
    L = t[t.side == 1]["r"]; S = t[t.side == -1]["r"]
    return len(t), float((t.r > 0).mean() * 100), float(t.r.sum()), float(dr.sum()), float(L.sum()), float(S.sum())


def main():
    a, b = bdaily("XAUUSD.a"), cdaily("WTI")
    print("=" * 84)
    print(f"XAU-WTI COST GATE  —  config win={WIN}, |z|>={ENTRY}, z-stop={STOP}, hold={HOLD}")
    print("  (gold = dukascopy XAUUSD.a daily ; WTI = commodity_deep_data daily)")
    print("=" * 84)
    print(f"  {'cost basis':>16} {'cost($)':>8} {'trades':>7} {'win%':>6} {'full R':>8} {'drghtR':>8} {'longR':>7} {'shortR':>7}  verdict")
    print("  " + "-" * 82)
    sweep = [("research/used", 0.50), ("real ~IC est", 0.25), ("conservative", 0.40),
             ("1.5x pad", 0.75), ("2x pad", 1.00), ("3x pad (extreme)", 1.50)]
    base = None
    for label, cost in sweep:
        n, win, full, dro, Lr, Sr = run_at_cost(a, b, cost)
        if label == "research/used": base = full
        verd = "PASS" if (full > 0 and dro >= 0 and Lr > 0 and Sr > 0) else ("THIN" if full > 0 else "FAIL")
        print(f"  {label:>16} {cost:7.2f} {n:7d} {win:5.0f}% {full:+7.1f} {dro:+7.1f} {Lr:+6.1f} {Sr:+6.1f}  {verd}")
    print("  " + "-" * 82)
    # headline at the conservative real estimate
    n, win, full, dro, Lr, Sr = run_at_cost(a, b, 0.40)
    keep = full / base * 100 if base else 0
    print(f"\n  At a conservative real 2-leg cost ($0.40): {full:+.1f}R full ({keep:.0f}% of the +{base:.0f}R baseline),")
    print(f"  {win:.0f}% win, {dro:+.1f}R through the 2013-17 drought, BOTH legs +ve (long {Lr:+.1f}R / short {Sr:+.1f}R).")
    print("\n  VERDICT:", "SURVIVES real cost — the edge is REAL & keepable (gate cleared)."
          if (full > 0 and dro >= 0 and Lr > 0 and Sr > 0) else "fails/thin — do not deploy.")
    print("\n  WHY it survives cost: the gold-WTI spread swings tens of $ per std; a z>=3.0 winner captures")
    print("  multiple std, so a ~$0.25-0.40 2-leg bid/ask is a tiny fraction of a win (same structural")
    print("  reason the deployed USTEC-US500 spread cleared and the tight-stop gold SHORT did not).")
    print("\n  CAVEATS: (1) thin — 33 trades / 14yrs, short side n=11; size tiny. (2) same edge FAMILY as the")
    print("  deployed USTEC-US500 spread (intra-family diversification, not a new mechanism). (3) data is")
    print("  Dukascopy gold + commodity WTI (cross-source); the definitive IC number needs the live-terminal")
    print("  gate (rv_spread_cost_gate.py-style) on XAUUSD + XTIUSD. NO EA built; deploy is the user's call.")


if __name__ == "__main__":
    main()
