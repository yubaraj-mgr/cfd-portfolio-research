"""
DIVERSIFICATION CAMPAIGN — Phase 0 (reusable screener) + Phase 1 (range/MR scan).
See DIVERSIFICATION_PLAN.md.

Goal: find a RANGE / mean-reversion edge that fires when our trend book BLEEDS — i.e.
one that is NEGATIVELY (or ~0) correlated with the whole book and LOWERS drawdown.
We select by the CORRELATION gate FIRST, then expectancy (the inversion that matters).

Research only — rebuilds the IDEA through the SOURCE OF TRUTH (pbf.sim + pbf.apply_costs,
real per-symbol costs). Live book untouched. The gate functions at the top are written
to be lifted into research/diversifier/screen.py for any future candidate (Phase 0).
"""

import sys
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import portfolio_backtest_full as pbf  # noqa: E402  (source of truth)
from src.strategy.module_meta import MODULE_RISK_PCT  # noqa: E402
from src.research.psr import (  # noqa: E402
    per_trade_sharpe, skew_kurt, deflated_sharpe_from_moments,
)

DATA_DIR = pathlib.Path(
    r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal"
    r"\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018"
)
OUT = ROOT / "research" / "diversifier"
SYMBOLS = ["USTEC.a", "US500.a", "XAUUSD.a", "EURUSD.a", "USDJPY.a", "USDCHF.a"]
TRAIN_END = pd.Timestamp("2023-01-01")
TEST_END = pd.Timestamp("2025-01-01")
BASE_CAP, BASE_RISK = 3000, 1.0


# ─────────────────────────── reusable GATE functions (Phase 0) ───────────────────────────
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
    # RSI(14) — simple rolling mean of gains/losses (matches the lab)
    ch = df["close"].diff()
    gain = ch.clip(lower=0).rolling(14, min_periods=14).mean()
    loss = (-ch.clip(upper=0)).rolling(14, min_periods=14).mean()
    df["rsi14"] = 100 - 100 / (1 + gain / loss.replace(0, np.nan))
    df["ema20"] = df["close"].ewm(span=20, adjust=False, min_periods=20).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    # FLAT/range regime proxy (causal, H1-only): ema50 barely moved over ~2 days
    df["trend_strength"] = (df["ema50"] - df["ema50"].shift(48)).abs() / df["atr14"]
    df["shock"] = (df["close"] - df["open"]) / df["atr14"]
    dn = df["close"] < df["close"].shift(1)
    up = df["close"] > df["close"].shift(1)
    df["dn3"] = dn & dn.shift(1) & dn.shift(2)
    df["up3"] = up & up.shift(1) & up.shift(2)
    return df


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
                tr=float(tr.mean()) if len(tr) else np.nan,
                te=float(te.mean()) if len(te) else np.nan,
                fw=float(fw.mean()) if len(fw) else np.nan,
                surv=surv, sharpe=per_trade_sharpe(r.values), skew=sk, kurt=ku)


def monthly_r(trades):
    t = trades.dropna(subset=["r_net"]).copy()
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    return t.set_index("exit_dt")["r_net"].resample("ME").sum()


def corr_vs_book(cand, book_monthly):
    ms = monthly_r(cand)
    j = pd.concat([book_monthly.rename("book"), ms.rename("c")], axis=1).dropna()
    return (float(j["book"].corr(j["c"])) if len(j) > 6 else np.nan), len(j)


def book_stats(trades_df):
    eq = pbf.portfolio_equity(trades_df, BASE_CAP, BASE_RISK)
    st = pbf.compute_stats(trades_df, eq, BASE_CAP)
    return st


def portfolio_impact(cand, book, risks=(0.10, 0.25, 0.50)):
    out = []
    base = book_stats(book.copy())
    for rp in risks:
        s = cand.copy(); s["risk_pct"] = rp
        st = book_stats(pd.concat([book, s], ignore_index=True))
        out.append((rp, st["profit_factor"], st["max_dd_pct"]))
    return base, out


# ─────────────────────────── Phase 1: range/MR candidate signals ───────────────────────────
def entry_signals(df, flat_thr=1.0):
    """All FADE shapes, gated to the FLAT/range regime (where our trend book bleeds)."""
    flat = df["trend_strength"] < flat_thr
    return {
        ("rsi", +1): flat & (df["rsi14"] <= 30),
        ("rsi", -1): flat & (df["rsi14"] >= 70),
        ("stretch", +1): flat & (df["close"] < df["ema20"] - 2 * df["atr14"]),
        ("stretch", -1): flat & (df["close"] > df["ema20"] + 2 * df["atr14"]),
        ("shock", +1): flat & (df["shock"] <= -1.5),
        ("shock", -1): flat & (df["shock"] >= 1.5),
        ("consec", +1): flat & df["dn3"].fillna(False),
        ("consec", -1): flat & df["up3"].fillna(False),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    book = pd.read_csv(ROOT / "portfolio_trades.csv")
    book["entry_dt"] = pd.to_datetime(book["entry_dt"]); book["exit_dt"] = pd.to_datetime(book["exit_dt"])
    book["risk_pct"] = book["module"].map(MODULE_RISK_PCT).fillna(BASE_RISK)
    bm = monthly_r(book)

    # ── Phase 0.3: where does the book BLEED? (worst monthly-R) ──
    worst = bm.sort_values().head(6)
    print("=== WHERE THE BOOK BLEEDS — worst 6 months (Sum R) ===")
    for dt, v in worst.items():
        print(f"  {dt.date()}  {v:+.1f} R")
    print("  (a diversifier must make money in months like these → we want corr ≤ 0.)\n")

    # ── Phase 1: scan range/MR fades across assets, pool by (shape, side, RR) ──
    RRS = [1.5, 2.5]
    HOLD, STOP_MULT = 24, 1.0
    pooled = {}
    for symbol in SYMBOLS:
        df = load_h1(symbol)
        sigs = entry_signals(df)
        for (shape, side), mask in sigs.items():
            for rr in RRS:
                sfn = lambda r, m=STOP_MULT: m * r["atr14"]
                trades = pbf.sim(df, mask.fillna(False), side, sfn, rr, HOLD,
                                 symbol, f"MR_{shape}_{'L' if side == 1 else 'S'}",
                                 allow_overlap=False)
                if not trades:
                    continue
                t = pd.DataFrame(pbf.apply_costs(trades))
                t["entry_dt"] = pd.to_datetime(t["entry_dt"])
                pooled.setdefault((shape, side, rr), []).append(t)
        print(f"  scanned {symbol}", flush=True)

    rows, cand_store = [], {}
    for (shape, side, rr), frames in pooled.items():
        if len(frames) < 4:
            continue
        allt = pd.concat(frames, ignore_index=True)
        if len(allt) < 50:
            continue
        st = block_stats(allt)
        corr, nm = corr_vs_book(allt, bm)
        st.update(shape=shape, side=("L" if side == 1 else "S"), rr=rr, corr=corr, corr_months=nm)
        rows.append(st)
        cand_store[(shape, side, rr)] = allt

    res = pd.DataFrame(rows)
    n_trials = len(res)
    sr_std = float(res["sharpe"].dropna().std(ddof=1)) if n_trials > 1 else 0.0
    res["dsr"] = res.apply(lambda r: deflated_sharpe_from_moments(
        r["sharpe"], r["n"], r["skew"], r["kurt"], n_trials, sr_std)[0], axis=1)
    # PRIMARY SELECTOR = correlation (most negative first), then forward avgR
    res = res.sort_values(["corr", "fw"], ascending=[True, False])
    res.round(3).to_csv(OUT / "mr_diversifier_scan.csv", index=False)

    print("\n=== RANGE/MR CANDIDATES — sorted by corr-to-book (most negative = best diversifier) ===")
    cols = ["shape", "side", "rr", "n", "win", "avgR", "tr", "te", "fw", "surv", "dsr", "corr"]
    print(res[cols].round(3).to_string(index=False))
    print(f"\nconfigs: {n_trials} | 3-block survivors: {int(res['surv'].sum())} "
          f"| corr<0: {int((res['corr'] < 0).sum())} | corr<0 AND survivor: "
          f"{int(((res['corr'] < 0) & res['surv']).sum())}")

    # ── Gate 6: portfolio impact on the best diversifier candidates (survivor & corr<0) ──
    cands = res[(res["surv"]) & (res["corr"] < 0.10)].sort_values("corr").head(3)
    if len(cands) == 0:
        print("\nNo survivor with corr<0.10 — no range diversifier here. (Honest null result.)")
    else:
        base = book_stats(book.copy())
        print(f"\nBaseline book: PF={base['profit_factor']:.2f}  MaxDD={base['max_dd_pct']:.1f}%")
        print("\n=== PORTFOLIO IMPACT of top diversifier candidates ===")
        for _, c in cands.iterrows():
            allt = cand_store[(c["shape"], 1 if c["side"] == "L" else -1, c["rr"])]
            _, impact = portfolio_impact(allt, book)
            print(f"\n  {c['shape']}_{c['side']} RR{c['rr']}  (corr {c['corr']:+.3f}, "
                  f"avgR {c['avgR']:.3f}, DSR {c['dsr']:.2f}, n {int(c['n'])})")
            print(f"    {'risk%':>6} {'PF':>6} {'MaxDD%':>8}")
            for rp, pf, dd in impact:
                arrow = "↓DD GOOD" if dd > base["max_dd_pct"] else "↑DD worse"
                print(f"    {rp:>6.2f} {pf:>6.2f} {dd:>8.1f}   {arrow}")
    print("\nSaved mr_diversifier_scan.csv. Verdict guide: a real range diversifier = survivor +")
    print("corr ≤ 0 + MaxDD moves DOWN as risk rises. If MaxDD rises (like squeeze) → redundant, reject.")


if __name__ == "__main__":
    main()
