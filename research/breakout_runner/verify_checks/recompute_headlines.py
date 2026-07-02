# Independent verifier: recompute headline numbers claimed in RESULTS_A.md /
# RESULTS_PORTFOLIO.md from the raw trades CSVs in out/ ONLY. No engine imports.
# ASCII-only output (cp1252 console).
import os
import pandas as pd
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "out")

SYMS = ["XAUUSD", "BTCUSD", "NAS100", "US500", "USOIL", "USDJPY", "GBPJPY", "EURUSD"]

# Claims from RESULTS_A.md section 1 (CM2 conservative, 0.25% risk)
CLAIM_A = {
    # sym: (n, win%, avgW, avgL, expR, totalR, PF, maxDD_R, maxDD_pct)
    "XAUUSD": (540, 23.5, 2.19, -0.62, 0.042, 22.86, 1.09, -42.96, -10.32),
    "BTCUSD": (233, 19.7, 2.76, -0.52, 0.129, 30.08, 1.31, -11.79, -2.47),
    "NAS100": (600, 23.2, 2.23, -0.67, 0.002, 1.01, 1.00, -32.32, -7.73),
    "US500":  (623, 22.9, 2.19, -0.70, -0.037, -22.78, 0.93, -40.27, -9.71),
    "USOIL":  (599, 21.5, 2.22, -0.93, -0.250, -149.75, 0.66, -157.42, -32.84),
    "USDJPY": (230, 23.9, 1.83, -0.54, 0.025, 5.80, 1.06, -15.21, -3.76),
    "GBPJPY": (465, 23.0, 2.00, -0.57, 0.024, 10.99, 1.05, -17.89, -4.38),
    "EURUSD": (580, 22.6, 2.11, -0.61, 0.001, 0.40, 1.00, -32.60, -7.90),
}

# Claims: cost ladder total R per symbol (CM0, CM1noswap, CM1, CM2, CM3) sec 2
CLAIM_LADDER = {
    "XAUUSD": (55.13, 39.17, 32.10, 22.86, -2.34),
    "BTCUSD": (40.55, 35.25, 32.73, 30.08, 22.14),
    "NAS100": (52.94, 41.20, 25.58, 1.01, -35.31),
    "US500":  (57.67, 38.26, 37.35, -22.78, -102.32),
    "USOIL":  (58.14, 5.19, 3.84, -149.75, -356.30),
    "USDJPY": (14.16, 5.60, 6.51, 5.80, 3.69),
    "GBPJPY": (37.85, 15.94, 16.14, 10.99, -4.45),
    "EURUSD": (39.80, 8.24, 5.14, 0.40, -13.80),
}

# Claims: exit reason counts from RESULTS_A sec 4 per symbol
CLAIM_EXITS = {
    "XAUUSD": {"fakeout_exit": 181, "stop": 142, "runner_trail": 86, "be_stop": 70, "time_stop": 61},
    "BTCUSD": {"fakeout_exit": 102, "stop": 41, "runner_trail": 38, "be_stop": 34, "time_stop": 15, "partial+runner": 3},
    "NAS100": {"stop": 186, "fakeout_exit": 167, "runner_trail": 104, "be_stop": 79, "time_stop": 62, "partial+runner": 2},
    "US500":  {"fakeout_exit": 194, "stop": 176, "runner_trail": 106, "be_stop": 78, "time_stop": 69},
    "USOIL":  {"fakeout_exit": 195, "stop": 172, "runner_trail": 107, "be_stop": 81, "time_stop": 43, "partial+runner": 1},
    "USDJPY": {"fakeout_exit": 92, "stop": 42, "be_stop": 35, "time_stop": 31, "runner_trail": 30},
    "GBPJPY": {"fakeout_exit": 188, "stop": 86, "runner_trail": 72, "be_stop": 65, "time_stop": 54},
    "EURUSD": {"fakeout_exit": 220, "stop": 132, "runner_trail": 95, "be_stop": 88, "time_stop": 43, "partial+runner": 2},
}

# Portfolio claims (RESULTS_PORTFOLIO.md)
CLAIM_PORT = {
    "n": 3278,
    "totalR": {"r_gross": 267.2, "r_cm1": 97.1, "r_cm1_noswap": 121.6, "r_cm2": -131.1, "r_cm3": -469.5},
    "expR_cm2": -0.040,
    "win_cm2": 22.5,
    "avgW_cm2": 2.16,
    "avgL_cm2": -0.68,
    "PF": {"r_gross": 1.19, "r_cm1": 1.06, "r_cm1_noswap": 1.08, "r_cm2": 0.92, "r_cm3": 0.76},
    "maxDD_R": {"r_gross": -48.0, "r_cm1": -71.1, "r_cm1_noswap": -66.4, "r_cm2": -153.6, "r_cm3": -475.1},
    "maxDD_pct_cm2": -32.93,
    "final_equity": 8460.0,
    "streak_win": 6, "streak_loss": 31,
    "exits": {"fakeout_exit": 1133, "stop": 833, "runner_trail": 526, "be_stop": 450, "time_stop": 328, "partial+runner": 8},
    # per-symbol inside portfolio: trades, R gross, R CM2
    "by_sym": {
        "USOIL": (525, 37.6, -145.9), "US500": (508, 45.1, -24.4), "NAS100": (508, 34.6, -10.3),
        "EURUSD": (506, 29.1, -5.4), "XAUUSD": (441, 42.3, 15.3), "GBPJPY": (403, 24.8, 1.7),
        "USDJPY": (189, 9.0, 2.1), "BTCUSD": (198, 44.7, 35.8),
    },
    "long": (2140, 23.4, -74.1, 0.93, 193.6, 1.21),
    "short": (1138, 20.7, -57.0, 0.91, 73.6, 1.15),
}

mismatches = []


def flag(msg):
    mismatches.append(msg)
    print("  MISMATCH: " + msg)


def ok(msg):
    print("  ok: " + msg)


def close(a, b, tol):
    return abs(a - b) <= tol


def stats(r):
    n = len(r)
    wins = r[r > 0]
    losses = r[r < 0]
    winrate = 100.0 * len(wins) / n
    tot = r.sum()
    pf = wins.sum() / abs(losses.sum()) if losses.sum() != 0 else np.inf
    cum = r.cumsum()
    dd = (cum - cum.cummax()).min()
    avgw = wins.mean() if len(wins) else np.nan
    avgl = losses.mean() if len(losses) else np.nan
    return n, winrate, avgw, avgl, r.mean(), tot, pf, dd


def check_sym(sym):
    print("\n=== %s (per-symbol A, CM2 0.25pct) ===" % sym)
    f = os.path.join(OUT, "trades_%s_A_CM2_0.25pct.csv" % sym)
    df = pd.read_csv(f, parse_dates=["dt_signal", "dt_entry", "dt_exit"])
    r = df["r_cm2"]
    n, wr, aw, al, ex, tot, pf, dd = stats(r)
    cn, cwr, caw, cal, cex, ctot, cpf, cdd, cddp = CLAIM_A[sym]
    if n != cn: flag("%s n: claimed %d recomputed %d" % (sym, cn, n))
    else: ok("n=%d" % n)
    if not close(wr, cwr, 0.06): flag("%s win%%: claimed %.1f recomputed %.2f" % (sym, cwr, wr))
    else: ok("win%%=%.2f" % wr)
    if not close(aw, caw, 0.006): flag("%s avgW: claimed %.2f recomputed %.3f" % (sym, caw, aw))
    else: ok("avgW=%.3f" % aw)
    if not close(al, cal, 0.006): flag("%s avgL: claimed %.2f recomputed %.3f" % (sym, cal, al))
    else: ok("avgL=%.3f" % al)
    if not close(ex, cex, 0.0006): flag("%s expR: claimed %.3f recomputed %.4f" % (sym, cex, ex))
    else: ok("expR=%.4f" % ex)
    if not close(tot, ctot, 0.006): flag("%s totalR: claimed %.2f recomputed %.3f" % (sym, ctot, tot))
    else: ok("totalR=%.3f" % tot)
    if not close(pf, cpf, 0.006): flag("%s PF: claimed %.2f recomputed %.3f" % (sym, cpf, pf))
    else: ok("PF=%.3f" % pf)
    if not close(dd, cdd, 0.006): flag("%s maxDD_R: claimed %.2f recomputed %.3f" % (sym, cdd, dd))
    else: ok("maxDD_R=%.3f" % dd)
    # maxDD% from equity path
    eq = pd.concat([pd.Series([df["equity_at_entry"].iloc[0]]), df["equity_after"]])
    ddp = 100.0 * (eq / eq.cummax() - 1).min()
    if not close(ddp, cddp, 0.06): flag("%s maxDD%%: claimed %.2f recomputed %.3f" % (sym, cddp, ddp))
    else: ok("maxDD%%=%.3f" % ddp)

    # cost ladder totals (same trade path, other r columns)
    cols = ["r_gross", "r_cm1_noswap", "r_cm1", "r_cm2", "r_cm3"]
    claimed = CLAIM_LADDER[sym]
    for c, cl in zip(cols, claimed):
        got = df[c].sum()
        if not close(got, cl, 0.006):
            flag("%s ladder %s totalR: claimed %.2f recomputed %.3f" % (sym, c, cl, got))
    ok("cost ladder totals checked (CM0/CM1ns/CM1/CM2/CM3)")

    # exit reason mix
    got = df["exit_reason"].value_counts().to_dict()
    exp_ = CLAIM_EXITS[sym]
    allk = set(got) | set(exp_)
    bad = [k for k in allk if got.get(k, 0) != exp_.get(k, 0)]
    if bad:
        flag("%s exit reasons differ: claimed %s got %s" % (sym, exp_, got))
    else:
        ok("exit reasons match: %s" % got)

    # ---- distribution sanity ----
    # R bounds: losses beyond -1 only via costs (spread+comm+swap) or gap fills.
    worst = r.min(); best = r.max()
    print("  r_cm2 range: [%.3f, %.3f]; n(r<-1.5)=%d; n(r<-3)=%d; n(r>15)=%d" %
          (worst, best, (r < -1.5).sum(), (r < -3).sum(), (r > 15).sum()))
    if worst < -5:
        flag("%s has r_cm2 < -5 (%.2f) — beyond any plausible gap+cost" % (sym, worst))
    if best > 40:
        flag("%s has r_cm2 > 40 (%.2f) — implausible runner" % (sym, best))
    # gross loss should never be much beyond -1 without a gap; count and eyeball
    gl = df["r_gross"]
    n_gap = (gl < -1.0000001).sum()
    print("  gross r < -1 (gap losses): %d (worst gross %.3f)" % (n_gap, gl.min()))

    # duplicates / overlaps
    dup = df.duplicated(subset=["dt_entry"]).sum()
    if dup: flag("%s duplicate dt_entry rows: %d" % (sym, dup))
    d2 = df.sort_values("dt_entry")
    overl = (d2["dt_entry"].values[1:] < d2["dt_exit"].values[:-1]).sum()
    if overl: flag("%s overlapping trades (entry before prior exit): %d" % (sym, overl))
    else: ok("no duplicate entries, no overlapping trades")

    # rule-23 pause: after 3 consecutive losers (r_gross<0), next signal must be
    # >= 20h after the 3rd loser's exit (necessary condition: bars >= 1h apart;
    # first permitted signal candle is e+21 where e = exit bar; dt_exit is at most
    # exit-bar close = open+1h, so dt_signal_next - dt_exit >= 20h must hold).
    dfs = df.sort_values("dt_entry").reset_index(drop=True)
    lose = (dfs["r_gross"] < 0).values
    viol = 0
    n_after_streak = 0
    for i in range(3, len(dfs)):
        if lose[i-3] and lose[i-2] and lose[i-1]:
            n_after_streak += 1
            gap_h = (dfs["dt_signal"].iloc[i] - dfs["dt_exit"].iloc[i-1]).total_seconds() / 3600.0
            if gap_h < 20.0 - 1e-9:
                viol += 1
    # also confirm 3-loss streaks exist at all (else the rule is vacuous)
    streak3 = sum(1 for i in range(2, len(dfs)) if lose[i] and lose[i-1] and lose[i-2])
    print("  3-loss streak occurrences: %d; trades following a 3-loss streak: %d; pause violations: %d" %
          (streak3, n_after_streak, viol))
    if viol:
        flag("%s rule-23 pause violations: %d trades entered <20h after 3rd consecutive loser exit" % (sym, viol))
    if streak3 == 0:
        flag("%s has NO 3-loss streaks at all (implausible at ~22%% win rate)" % sym)
    return df


def check_portfolio():
    print("\n=== PORTFOLIO (A, CM2 0.25pct) ===")
    f = os.path.join(OUT, "trades_PORTFOLIO_A_CM2_0.25pct.csv")
    df = pd.read_csv(f, parse_dates=["dt_signal", "dt_entry", "dt_exit"])
    C = CLAIM_PORT
    n = len(df)
    if n != C["n"]: flag("portfolio n: claimed %d recomputed %d" % (C["n"], n))
    else: ok("n=%d" % n)
    for col, cl in C["totalR"].items():
        got = df[col].sum()
        if not close(got, cl, 0.06): flag("portfolio totalR %s: claimed %.1f recomputed %.2f" % (col, cl, got))
    ok("total R by cost model checked")
    r = df["r_cm2"]
    wins = r[r > 0]; losses = r[r < 0]
    wr = 100.0 * len(wins) / n
    if not close(wr, C["win_cm2"], 0.06): flag("portfolio win%% cm2: claimed %.1f recomputed %.2f" % (C["win_cm2"], wr))
    else: ok("win%%=%.2f" % wr)
    if not close(r.mean(), C["expR_cm2"], 0.0006): flag("portfolio expR cm2: claimed %.3f recomputed %.4f" % (C["expR_cm2"], r.mean()))
    else: ok("expR=%.4f" % r.mean())
    if not close(wins.mean(), C["avgW_cm2"], 0.006): flag("portfolio avgW cm2: claimed %.2f recomputed %.3f" % (C["avgW_cm2"], wins.mean()))
    if not close(losses.mean(), C["avgL_cm2"], 0.006): flag("portfolio avgL cm2: claimed %.2f recomputed %.3f" % (C["avgL_cm2"], losses.mean()))
    for col, cl in C["PF"].items():
        rr = df[col]; pf = rr[rr > 0].sum() / abs(rr[rr < 0].sum())
        if not close(pf, cl, 0.006): flag("portfolio PF %s: claimed %.2f recomputed %.3f" % (col, cl, pf))
    ok("PF by cost model checked")
    for col, cl in C["maxDD_R"].items():
        cum = df[col].cumsum(); dd = (cum - cum.cummax()).min()
        if not close(dd, cl, 0.06): flag("portfolio maxDD_R %s: claimed %.1f recomputed %.2f" % (col, cl, dd))
    ok("maxDD R by cost model checked")
    eq = pd.concat([pd.Series([df["equity_at_entry"].iloc[0]]), df["equity_after"]])
    ddp = 100.0 * (eq / eq.cummax() - 1).min()
    fin = df["equity_after"].iloc[-1]
    if not close(ddp, C["maxDD_pct_cm2"], 0.06): flag("portfolio maxDD%%: claimed %.2f recomputed %.3f" % (C["maxDD_pct_cm2"], ddp))
    else: ok("maxDD%%=%.3f" % ddp)
    if not close(fin, C["final_equity"], 5.0): flag("portfolio final equity: claimed %.0f recomputed %.2f" % (C["final_equity"], fin))
    else: ok("final equity=%.2f" % fin)
    # streaks on cm2
    w = (r > 0).astype(int).values
    mx_w = mx_l = cw = clo = 0
    for x in w:
        if x: cw += 1; clo = 0
        else: clo += 1; cw = 0
        mx_w = max(mx_w, cw); mx_l = max(mx_l, clo)
    if mx_w != C["streak_win"] or mx_l != C["streak_loss"]:
        flag("portfolio streaks: claimed %d/%d recomputed %d/%d" % (C["streak_win"], C["streak_loss"], mx_w, mx_l))
    else:
        ok("streaks %d win / %d loss" % (mx_w, mx_l))
    # exit reasons
    got = df["exit_reason"].value_counts().to_dict()
    exp_ = C["exits"]
    bad = [k for k in set(got) | set(exp_) if got.get(k, 0) != exp_.get(k, 0)]
    if bad: flag("portfolio exit reasons differ: claimed %s got %s" % (exp_, got))
    else: ok("exit reasons match: %s" % got)
    # per-symbol table
    for sym, (cn, cg, c2) in C["by_sym"].items():
        sub = df[df["symbol"] == sym]
        if len(sub) != cn: flag("portfolio %s trades: claimed %d recomputed %d" % (sym, cn, len(sub)))
        if not close(sub["r_gross"].sum(), cg, 0.06): flag("portfolio %s R gross: claimed %.1f recomputed %.2f" % (sym, cg, sub["r_gross"].sum()))
        if not close(sub["r_cm2"].sum(), c2, 0.06): flag("portfolio %s R cm2: claimed %.1f recomputed %.2f" % (sym, c2, sub["r_cm2"].sum()))
    ok("per-symbol trades/Rgross/Rcm2 table checked")
    # long/short split
    for side, (cn, cwr, c2, cpf2, cg, cpfg) in [("long", C["long"]), ("short", C["short"])]:
        sub = df[df["side"] == side]; rr = sub["r_cm2"]
        pf2 = rr[rr > 0].sum() / abs(rr[rr < 0].sum())
        gg = sub["r_gross"]; pfg = gg[gg > 0].sum() / abs(gg[gg < 0].sum())
        wr_ = 100.0 * (rr > 0).sum() / len(sub)
        if len(sub) != cn: flag("portfolio %s n: claimed %d recomputed %d" % (side, cn, len(sub)))
        if not close(wr_, cwr, 0.06): flag("portfolio %s win%%: claimed %.1f recomputed %.2f" % (side, cwr, wr_))
        if not close(rr.sum(), c2, 0.06): flag("portfolio %s R cm2: claimed %.1f recomputed %.2f" % (side, c2, rr.sum()))
        if not close(pf2, cpf2, 0.006): flag("portfolio %s PF cm2: claimed %.2f recomputed %.3f" % (side, cpf2, pf2))
        if not close(gg.sum(), cg, 0.06): flag("portfolio %s R gross: claimed %.1f recomputed %.2f" % (side, cg, gg.sum()))
        if not close(pfg, cpfg, 0.006): flag("portfolio %s PF gross: claimed %.2f recomputed %.3f" % (side, cpfg, pfg))
    ok("long/short split checked")
    # concurrency: max 2 open, 1 per symbol
    ev = []
    for _, t in df.iterrows():
        ev.append((t["dt_entry"], 1, t["symbol"]))
        ev.append((t["dt_exit"], -1, t["symbol"]))
    ev.sort(key=lambda x: (x[0], x[1]))  # exits before entries at same ts
    open_ct = 0; mx = 0; open_syms = {}
    sym_viol = 0
    for ts, d, s in ev:
        if d == 1:
            if open_syms.get(s, 0) > 0: sym_viol += 1
            open_syms[s] = open_syms.get(s, 0) + 1
        else:
            open_syms[s] -= 1
        open_ct += d; mx = max(mx, open_ct)
    print("  max concurrent open: %d; same-symbol overlap violations: %d" % (mx, sym_viol))
    if mx > 2: flag("portfolio max concurrent open = %d (> cap 2)" % mx)
    if sym_viol: flag("portfolio same-symbol concurrent trades: %d" % sym_viol)
    # dup entries same symbol+time
    dup = df.duplicated(subset=["symbol", "dt_entry"]).sum()
    if dup: flag("portfolio duplicate (symbol,dt_entry): %d" % dup)
    # avg duration claim: 14.8h
    dur = (df["dt_exit"] - df["dt_entry"]).dt.total_seconds() / 3600.0
    print("  avg duration %.2fh (claimed 14.8), median %.1fh (claimed 5), avg bars_held %.2f (claimed 9.5)" %
          (dur.mean(), dur.median(), df["bars_held"].mean() + 1 if False else df["bars_held"].mean()))
    if not close(dur.mean(), 14.8, 0.1): flag("portfolio avg duration: claimed 14.8h recomputed %.2fh" % dur.mean())
    # r bounds
    r2 = df["r_cm2"]
    print("  r_cm2 range: [%.3f, %.3f]; n(r<-3)=%d; n(r>15)=%d" % (r2.min(), r2.max(), (r2 < -3).sum(), (r2 > 15).sum()))
    if r2.min() < -5: flag("portfolio r_cm2 < -5 (%.2f)" % r2.min())
    if r2.max() > 40: flag("portfolio r_cm2 > 40 (%.2f)" % r2.max())
    # yearly R cm2 spot-check vs claimed table
    yr = df.groupby(df["dt_exit"].dt.year)["r_cm2"].sum()
    claimed_yr = {2018: -22.9, 2019: -81.5, 2020: 19.3, 2021: 7.0, 2022: -13.8, 2023: -3.9, 2024: -19.0, 2025: 0.1, 2026: -16.4}
    for y, cl in claimed_yr.items():
        got = yr.get(y, 0.0)
        if not close(got, cl, 0.06):
            flag("portfolio yearly R %d: claimed %.1f recomputed %.2f" % (y, cl, got))
    ok("yearly R (CM2) table checked")


def main():
    pd.set_option("display.width", 200)
    for s in SYMS:
        check_sym(s)
    check_portfolio()
    print("\n==================== SUMMARY ====================")
    if mismatches:
        print("MISMATCHES FOUND: %d" % len(mismatches))
        for m in mismatches:
            print(" - " + m)
    else:
        print("ALL CHECKS PASSED — no mismatches.")


if __name__ == "__main__":
    main()
