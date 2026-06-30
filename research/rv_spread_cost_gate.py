"""
rv_spread_cost_gate.py — THE COST GATE for the relative-value spread EA.
Pulls the REAL live broker spread on BOTH legs (USTEC + US500) from the running
MT5 terminal, combines them into the spread's transaction cost (in spread-price
units, beta-weighted exactly like the strategy), then re-runs the validated edge
at that REAL cost. This is the 2-leg analogue of the gold/crude real-spread test.

Run with MT5 RUNNING + logged into the LIVE broker:
    PYTHONUTF8=1 python research/rv_spread_cost_gate.py
"""
import sys, pathlib, importlib.util
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.execution.logging_setup import setup_logging
from src.execution.mt5_client import MT5Client
H = importlib.util.spec_from_file_location("dh", ROOT / "research/dukascopy/drought_hunt_helpers.py")
HH = importlib.util.module_from_spec(H); H.loader.exec_module(HH)

WIN, ENTRY, STOP, HOLD = 20, 2.5, 3.5, 40
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
RESEARCH_COST = 2.0


def bdaily(sym):
    return HH.load_h1(sym).set_index("dt")["close"].resample("1D").last().dropna()


def spread_series(a, b, win):
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    beta = df["a"].rolling(win).cov(df["b"]) / df["b"].rolling(win).var()
    sp = df["a"] - beta * df["b"]
    z = (sp - sp.rolling(win).mean()) / sp.rolling(win).std()
    return df.index, sp.values, z.values, sp.rolling(win).std().values, beta


def run_at_cost(a, b, cost):
    idx, sp, z, sd, _ = spread_series(a, b, WIN)
    out = []; i = WIN + 1; n = len(sp); pos = None
    while i < n:
        if pos is None:
            if z[i] >= ENTRY: pos = (-1, i)
            elif z[i] <= -ENTRY: pos = (+1, i)
        else:
            side, ei = pos; zi = z[i]; held = i - ei
            if (side == 1 and zi >= 0) or (side == -1 and zi <= 0) or abs(zi) >= STOP or (HOLD > 0 and held >= HOLD):
                r = (sp[i] - sp[ei]) * side / max(sd[ei], 1e-9) - cost / max(sd[ei], 1e-9)
                out.append((idx[i], r)); pos = None
        i += 1
    t = pd.DataFrame(out, columns=["exit_dt", "r"])
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    dr = t[(t.exit_dt >= D0) & (t.exit_dt < D1)]["r"]
    return len(t), float((t.r > 0).mean() * 100), float(t.r.sum()), float(dr.sum())


def leg_spread(c, candidates):
    """Return (symbol, point, avg_spread_pts, cur_spread_pts, avg_price, cur_price, price_level)."""
    import time
    mt5 = c.mt5
    for sym in candidates:
        try:
            si = c.symbol_info(sym)
        except Exception:
            continue
        rates = None
        for _ in range(6):                            # demo downloads history on demand -> retry
            rates = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_H1, 1, 1500)  # ~2 months of H1
            if rates is not None and len(rates) >= 50:
                break
            time.sleep(1.0)
        if rates is None or len(rates) < 50:
            continue
        sp_pts = np.array([r["spread"] for r in rates], dtype=float)
        avg_pts = float(np.median(sp_pts))            # median = robust to news spikes
        tick = mt5.symbol_info_tick(sym)
        cur_pts = (tick.ask - tick.bid) / si.point if si.point > 0 else float(si.spread)
        return sym, si.point, avg_pts, cur_pts, avg_pts * si.point, (tick.ask - tick.bid), float(tick.bid)
    return None


def main():
    logger, _ = setup_logging("rv_spread_cost_gate")
    c = MT5Client(logger); acct = c.connect()
    print(f"connected: {acct.server} ({acct.company})  login={acct.login}  mode={acct.trade_mode}\n")

    # MEX Atlantic live names appended for back-compat (UT100 = Nasdaq-100, US500 = S&P 500
    # cash; *U6 = the dated futures variants). Pre-switch IC names kept ahead of them.
    A = leg_spread(c, ["USTEC.a", "USTEC", "USATECH.IDX", "NAS100.a", "NAS100", "UT100", "NAS100U6"])
    B = leg_spread(c, ["US500.a", "US500", "USA500.IDX", "SPX500.a", "SPX500", "US500U6"])
    if A is None or B is None:
        print("ERROR: could not resolve both legs on this terminal. A=", A, " B=", B)
        c.shutdown(); return
    print(f"  Leg A {A[0]:8} point={A[1]:<8} spread median={A[2]:.1f}pts (= {A[4]:.3f} price)  live={A[5]:.3f} price")
    print(f"  Leg B {B[0]:8} point={B[1]:<8} spread median={B[2]:.1f}pts (= {B[4]:.3f} price)  live={B[5]:.3f} price")

    # current rolling-20d beta from the broker's own daily closes (for the leg-B weight)
    mt5 = c.mt5
    da = mt5.copy_rates_from_pos(A[0], mt5.TIMEFRAME_D1, 1, 40)
    db = mt5.copy_rates_from_pos(B[0], mt5.TIMEFRAME_D1, 1, 40)
    ca = pd.Series([r["close"] for r in da]); cb = pd.Series([r["close"] for r in db])
    m = min(len(ca), len(cb))
    beta_now = float(np.cov(ca[-m:], cb[-m:])[0, 1] / np.var(cb[-m:]))
    print(f"  current rolling beta (leg-B weight): {beta_now:.3f}\n")

    # cost of the spread round-trip in spread-PRICE units = A-leg full spread + beta * B-leg full spread
    cost_med = A[4] + beta_now * B[4]
    cost_live = A[5] + beta_now * B[5]
    print(f"  >> REAL 2-leg cost (median spreads) = {A[4]:.3f} + {beta_now:.3f}*{B[4]:.3f} = {cost_med:.3f} price units")
    print(f"  >> REAL 2-leg cost (live snapshot)  = {cost_live:.3f} price units   (research assumed {RESEARCH_COST})\n")

    # re-run the edge at: research cost, real-median, live, and a 1.5x safety pad
    a, b = bdaily("USTEC.a"), bdaily("US500.a")
    print(f"  {'cost (price)':>14} {'trades':>7} {'win%':>7} {'full R':>9} {'drought R':>10}   verdict")
    print("  " + "-" * 70)
    rows = [("research", RESEARCH_COST), ("real median", cost_med), ("live snapshot", cost_live),
            ("1.5x safety", cost_med * 1.5), ("2.0x safety", cost_med * 2.0)]
    base_full = None
    for label, cost in rows:
        n, win, full, dro = run_at_cost(a, b, cost)
        if label == "research": base_full = full
        verd = "PASS" if (full > 0 and dro >= 0) else ("THIN" if full > 0 else "FAIL")
        print(f"  {label:>14} {cost:6.3f} {n:7d} {win:6.1f}% {full:+8.1f}R {dro:+9.1f}R   {verd}")
    print("  " + "-" * 70)
    n, win, full, dro = run_at_cost(a, b, cost_med)
    keep = full / base_full * 100 if base_full else 0
    print(f"\n  At your REAL median cost: {full:+.1f}R full ({keep:.0f}% of the +{base_full:.0f}R the research showed),")
    print(f"  {win:.0f}% win, {dro:+.1f}R through the drought.")
    print("  VERDICT:", "SURVIVES real cost — deploy candidate confirmed." if full > 0 and dro >= 0
          else ("THIN — positive but fragile; size tiny or skip." if full > 0 else "FAILS on cost — do NOT deploy (gold-style)."))
    c.shutdown()


if __name__ == "__main__":
    main()
