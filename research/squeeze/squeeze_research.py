"""
Volatility-SQUEEZE breakout — deep validation (idea A1 from TRADINGVIEW_HUNT_REPORT.md,
the LazyBear "Squeeze Momentum" trigger).

RESEARCH ONLY — reuses the SOURCE OF TRUTH (`pbf.sim` + `pbf.apply_costs`); rebuilds the
*idea*, not the Pine code; touches NO live logic. TradingView's own numbers are ignored.

The edge-research protocol (falsification-first):
  - Signal on CLOSED bar, entry next-bar OPEN (pbf.sim handles this), SL-wins tiebreak.
  - Real costs via pbf.apply_costs (per-symbol spread+commission in R).
  - 3-block forward holdout: train<=2022 / test 2023-24 / forward>=2025 (forward untouched).
  - DSR (Deflated Sharpe) across ALL configs scanned = multiple-testing correction.
  - Multi-asset (regime-luck / does-it-travel) + later correlation vs the live book.

The squeeze (LazyBear):
  squeeze ON  = Bollinger(20,2) is INSIDE Keltner(20,1.5)  (loBB>loKC and upBB<upKC) -> low vol coil
  squeeze FIRES = the bar it turns OFF (BB exits KC) -> trade the SIGN of a linreg momentum histogram.
"""

import sys
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import portfolio_backtest_full as pbf  # noqa: E402  (source of truth)
from src.research.psr import (  # noqa: E402
    per_trade_sharpe, skew_kurt, psr, deflated_sharpe_from_moments,
)

DATA_DIR = pathlib.Path(
    r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal"
    r"\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018"
)
OUT = ROOT / "research" / "squeeze"
SYMBOLS = ["USTEC.a", "US500.a", "XAUUSD.a", "EURUSD.a", "USDJPY.a", "USDCHF.a"]

# Standard LazyBear lengths fixed at 20; we sweep the parameters that matter for an edge.
BB_LEN = KC_LEN = 20
BB_MULT = 2.0
KC_MULTS = [1.0, 1.5, 2.0]      # squeeze tightness
STOP_MULTS = [1.0, 1.5]         # ATR stop
RRS = [2.0, 3.0, 5.0]
HOLDS = [24, 48]                # H1 bars (1-2 trading days)

TRAIN_END = pd.Timestamp("2023-01-01")   # train <= 2022
TEST_END = pd.Timestamp("2025-01-01")    # test 2023-24 ; forward >= 2025


def load_h1(symbol):
    df = pd.read_csv(DATA_DIR / f"{symbol}_H1.csv")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    if "time" in df.columns:
        df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], format="%Y.%m.%d %H:%M:%S")
    else:
        df["dt"] = pd.to_datetime(df["date"], format="%Y.%m.%d")
    for c in ["open", "high", "low", "close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values("dt").reset_index(drop=True)
    pc = df["close"].shift(1)
    df["tr"] = pd.concat([(df.high - df.low).abs(), (df.high - pc).abs(),
                          (df.low - pc).abs()], axis=1).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    return df


def _linreg_end(w):
    """Pine ta.linreg(src,len,0): regression-line value at the current (newest) bar."""
    L = len(w)
    x = np.arange(L)
    xbar = (L - 1) / 2.0
    sxx = ((x - xbar) ** 2).sum()
    slope = ((x - xbar) * (w - w.mean())).sum() / sxx
    return w.mean() + slope * (L - 1 - xbar)


def add_squeeze(df):
    """Momentum histogram only depends on KC_LEN (fixed) -> compute once per symbol."""
    c = df["close"]
    highest = df["high"].rolling(KC_LEN).max()
    lowest = df["low"].rolling(KC_LEN).min()
    m = c - (((highest + lowest) / 2.0) + c.rolling(KC_LEN).mean()) / 2.0
    df["sqz_val"] = m.rolling(KC_LEN).apply(_linreg_end, raw=True)
    return df


def fire_mask(df, kc_mult):
    basis = df["close"].rolling(BB_LEN).mean()
    dev = BB_MULT * df["close"].rolling(BB_LEN).std(ddof=0)   # Pine stdev = population
    up_bb, lo_bb = basis + dev, basis - dev
    kc_mid = df["close"].rolling(KC_LEN).mean()
    rangema = df["tr"].rolling(KC_LEN).mean()
    up_kc, lo_kc = kc_mid + rangema * kc_mult, kc_mid - rangema * kc_mult
    on = (lo_bb > lo_kc) & (up_bb < up_kc)
    off = (lo_bb < lo_kc) & (up_bb > up_kc)
    fired = off & on.shift(1).fillna(False)          # ON -> OFF transition (squeeze releases)
    return fired.fillna(False)


def run_config(df, symbol, kc_mult, stop_mult, rr, hold):
    fired = fire_mask(df, kc_mult)
    val = df["sqz_val"]
    long_sig = fired & (val > 0)
    short_sig = fired & (val < 0)
    sfn = lambda r, m=stop_mult: m * r["atr14"]
    trades = []
    trades += pbf.sim(df, long_sig, +1, sfn, rr, hold, symbol, "SQZ_long", allow_overlap=False)
    trades += pbf.sim(df, short_sig, -1, sfn, rr, hold, symbol, "SQZ_short", allow_overlap=False)
    if not trades:
        return None
    t = pd.DataFrame(pbf.apply_costs(trades))
    t["entry_dt"] = pd.to_datetime(t["entry_dt"])
    return t


def block_stats(t):
    r = t["r_net"]
    tr = t[t.entry_dt < TRAIN_END]["r_net"]
    te = t[(t.entry_dt >= TRAIN_END) & (t.entry_dt < TEST_END)]["r_net"]
    fw = t[t.entry_dt >= TEST_END]["r_net"]
    surv = (len(tr) >= 30 and len(te) >= 15 and len(fw) >= 8
            and tr.mean() > 0 and te.mean() > 0 and fw.mean() > 0)
    sk, ku = skew_kurt(r.values)
    return dict(n=len(r), avgR=float(r.mean()), sumR=float(r.sum()),
                win=float((r > 0).mean() * 100),
                ntr=len(tr), nte=len(te), nfw=len(fw),
                tr=float(tr.mean()) if len(tr) else np.nan,
                te=float(te.mean()) if len(te) else np.nan,
                fw=float(fw.mean()) if len(fw) else np.nan,
                surv=surv, sharpe=per_trade_sharpe(r.values), skew=sk, kurt=ku)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    pooled = {}   # (kc,stop,rr,hold) -> list of trade frames across symbols
    for symbol in SYMBOLS:
        df = add_squeeze(load_h1(symbol))
        for kc in KC_MULTS:
            for stop in STOP_MULTS:
                for rr in RRS:
                    for hold in HOLDS:
                        t = run_config(df, symbol, kc, stop, rr, hold)
                        if t is None or len(t) < 30:
                            continue
                        st = block_stats(t)
                        st.update(symbol=symbol, kc=kc, stop=stop, rr=rr, hold=hold)
                        rows.append(st)
                        pooled.setdefault((kc, stop, rr, hold), []).append(t)
        print(f"  scanned {symbol}", flush=True)

    res = pd.DataFrame(rows)
    # DSR across ALL per-symbol configs scanned (multiple-testing correction).
    n_trials = len(res)
    sr_std = float(res["sharpe"].dropna().std(ddof=1)) if n_trials > 1 else 0.0
    res["dsr"], res["dsr_bench"] = zip(*res.apply(
        lambda r: deflated_sharpe_from_moments(r["sharpe"], r["n"], r["skew"], r["kurt"],
                                               n_trials, sr_std), axis=1))
    res = res.sort_values(["surv", "fw"], ascending=False)
    res.to_csv(OUT / "squeeze_scan.csv", index=False)

    show = ["symbol", "kc", "stop", "rr", "hold", "n", "win", "avgR",
            "tr", "te", "fw", "surv", "sharpe", "psr_dsr"]
    res["psr_dsr"] = res["dsr"].round(3)
    print("\n=== PER-SYMBOL CONFIG SCAN (sorted survivors first, then forward avgR) ===")
    print(res.head(25)[["symbol", "kc", "stop", "rr", "hold", "n", "win", "avgR",
                        "tr", "te", "fw", "surv", "psr_dsr"]].round(3).to_string(index=False))
    print(f"\nconfigs scanned: {n_trials} | survivors (3-block +ve): {int(res['surv'].sum())}"
          f" | DSR>=0.90: {int((res['dsr'] >= 0.90).sum())}")

    # ── Pooled across assets (does the SAME config travel? = regime-luck check) ──
    pool_rows = []
    for cfg, frames in pooled.items():
        if len(frames) < 4:    # need most assets present
            continue
        allt = pd.concat(frames, ignore_index=True)
        st = block_stats(allt)
        st.update(kc=cfg[0], stop=cfg[1], rr=cfg[2], hold=cfg[3], n_assets=len(frames))
        pool_rows.append(st)
    pool = pd.DataFrame(pool_rows).sort_values(["surv", "fw"], ascending=False)
    pool.to_csv(OUT / "squeeze_pooled.csv", index=False)
    print("\n=== POOLED ACROSS ALL ASSETS (same config on every symbol) ===")
    if len(pool):
        print(pool.head(12)[["kc", "stop", "rr", "hold", "n_assets", "n", "win", "avgR",
                            "tr", "te", "fw", "surv"]].round(3).to_string(index=False))
        best = pool.iloc[0]
        print(f"\nbest pooled config: kc{best['kc']} stop{best['stop']} RR{best['rr']} "
              f"hold{best['hold']} -> n={int(best['n'])} avgR={best['avgR']:.3f} "
              f"train {best['tr']:.3f} / test {best['te']:.3f} / fwd {best['fw']:.3f} "
              f"survivor={best['surv']}")
    print("\nSaved squeeze_scan.csv + squeeze_pooled.csv")
    print("HONEST READ: a survivor flag is necessary not sufficient — judge train as the all-weather")
    print("truth, demand a smooth plateau (not a boundary-pinned kc/stop), and that it TRAVELS across")
    print("assets. Next gate = correlation/redundancy vs the live book + portfolio impact.")


if __name__ == "__main__":
    main()
