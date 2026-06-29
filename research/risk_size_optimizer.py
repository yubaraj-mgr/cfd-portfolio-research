"""
Brute-force per-module risk-size optimizer (RESEARCH — read-only, does not touch the
live book). Replicates portfolio_backtest_full.portfolio_equity exactly (lot fixed at
entry, concurrent trades don't re-compound mid-flight, P&L credited at exit), then:

  1. VALIDATES the simulator against the known headline with current weights.
  2. Per-module marginal sweep  — best risk% for EACH strategy holding others fixed.
  3. Joint coordinate-ascent    — the full brute force over all 21 weights together.
  4. Global scale dial          — overall risk multiplier (the "0.5x" question).

Anti-overfit discipline: optimize on TRAIN (exits 2018-2022), LOCK weights, evaluate
on TEST (exits 2023-2026) which the optimizer never saw. Objective is risk-ADJUSTED
(MAR = CAGR / MaxDD), not raw return.
"""
import csv
import sys
import pathlib
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.strategy.module_meta import MODULE_RISK_PCT  # noqa: E402

INIT = 3000.0
TRADES = ROOT / "portfolio_trades.csv"


def load():
    rows = []
    with open(TRADES, newline="") as f:
        for r in csv.DictReader(f):
            rows.append((
                r["module"],
                datetime.strptime(r["entry_dt"], "%Y-%m-%d %H:%M:%S"),
                datetime.strptime(r["exit_dt"], "%Y-%m-%d %H:%M:%S"),
                float(r["r_net"]),
            ))
    return rows


ALL = load()
MODULES = sorted({r[0] for r in ALL})
MIDX = {m: i for i, m in enumerate(MODULES)}
N = len(MODULES)
CUR = [MODULE_RISK_PCT.get(m, 1.0) for m in MODULES]   # current weights, module order


def make_engine(trade_list):
    """Pre-sort the entry/exit event timeline once; reused for every weight eval."""
    ev = []
    for ti, (m, edt, xdt, rn) in enumerate(trade_list):
        ev.append((edt, 0, ti, 1))   # entry: key 0 (sorts before exit at same tick)
        ev.append((xdt, 1, ti, 0))   # exit:  key 1
    ev.sort(key=lambda x: (x[0], x[1]))
    seq = [(ti, is_e) for (_, _, ti, is_e) in ev]
    mi = [MIDX[trade_list[ti][0]] for ti in range(len(trade_list))]
    rn = [trade_list[ti][3] for ti in range(len(trade_list))]
    exits = [t[2] for t in trade_list]
    yrs = (max(exits) - min(exits)).days / 365.25
    return seq, mi, rn, yrs, len(trade_list)


def sim(engine, w):
    """Return (final_equity, max_drawdown_frac, cagr_pct, MAR)."""
    seq, mi, rn, yrs, n = engine
    equity = INIT
    entry_eq = [0.0] * n
    peak = INIT
    maxdd = 0.0
    for ti, is_e in seq:
        if is_e:
            entry_eq[ti] = equity
        else:
            equity += entry_eq[ti] * w[mi[ti]] * 0.01 * rn[ti]
            if equity > peak:
                peak = equity
            if equity <= 0:
                return 0.0, 1.0, -100.0, 0.0
            dd = (peak - equity) / peak
            if dd > maxdd:
                maxdd = dd
    cagr = ((equity / INIT) ** (1.0 / yrs) - 1.0) * 100.0 if equity > 0 and yrs > 0 else -100.0
    mar = cagr / (maxdd * 100.0) if maxdd > 0 else 0.0
    return equity, maxdd, cagr, mar


def split(trade_list, lo, hi):
    return [t for t in trade_list if lo <= t[2].year <= hi]


def fmt_eq(x):
    for u, d in (("T", 1e12), ("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(x) >= d:
            return f"${x/d:,.1f}{u}"
    return f"${x:,.0f}"


# ── build train / test / full engines ────────────────────────────────
TRAIN = split(ALL, 2018, 2022)
TEST = split(ALL, 2023, 2026)
eng_full = make_engine(ALL)
eng_tr = make_engine(TRAIN)
eng_te = make_engine(TEST)

print("=" * 72)
print("STEP 1 — VALIDATE simulator vs known headline (current weights, FULL period)")
print("=" * 72)
fe, dd, cagr, mar = sim(eng_full, CUR)
print(f"  Final equity : {fmt_eq(fe)}   (report: $68.27B)")
print(f"  Max DD       : -{dd*100:.1f}%        (report: -30.4%)")
print(f"  CAGR         : {cagr:.1f}%      (report: 641.2%)")
print(f"  MAR (CAGR/DD): {mar:.2f}")
print(f"  Trades: full {len(ALL)} | train {len(TRAIN)} | test {len(TEST)}")

# baselines on each block with CURRENT weights
b_tr = sim(eng_tr, CUR)
b_te = sim(eng_te, CUR)
print(f"\n  CURRENT weights  TRAIN: CAGR {b_tr[2]:7.1f}%  DD -{b_tr[1]*100:4.1f}%  MAR {b_tr[3]:.2f}")
print(f"  CURRENT weights  TEST : CAGR {b_te[2]:7.1f}%  DD -{b_te[1]*100:4.1f}%  MAR {b_te[3]:.2f}")

# ── matched-DD objective: compare every mix at the SAME drawdown ─────
GRID = [0.02, 0.05, 0.08, 0.10, 0.15, 0.20, 0.25, 0.35, 0.50, 0.68, 0.85, 1.00, 1.25, 1.50]
TARGET_DD = 0.288  # current TRAIN drawdown — hold all mixes to this on train


def cagr_at_dd(eng, rel_w, target, lo=0.005, hi=10.0, iters=24):
    """Scale rel_w by a global k so DD == target; return (cagr, dd, k)."""
    for _ in range(iters):
        mid = (lo + hi) / 2
        _, dd, _, _ = sim(eng, [c * mid for c in rel_w])
        if dd < target:
            lo = mid
        else:
            hi = mid
    k = (lo + hi) / 2
    _, dd, cg, _ = sim(eng, [c * mid for c in rel_w])
    return cg, dd, k


# ── STEP 2 — per-module marginal sweep at MATCHED DD ─────────────────
print("\n" + "=" * 72)
print(f"STEP 2 — PER-MODULE best risk% at FIXED {TARGET_DD*100:.1f}% TRAIN DD (leverage-neutral)")
print("  (each row: hold others fixed, find this module's mix weight that maximises")
print("   CAGR after the whole book is rescaled back to the same drawdown)")
print("=" * 72)
print(f"  {'MODULE':<30}{'cur%':>6}{'best%':>7}{'CAGR@DD':>10}")
base_cg, _, _ = cagr_at_dd(eng_tr, CUR, TARGET_DD)
print(f"  {'(current mix baseline)':<30}{'':>6}{'':>7}{base_cg:>9.0f}%")
for m in MODULES:
    i = MIDX[m]
    best_w, best_cg = CUR[i], -1
    w = CUR[:]
    for g in GRID:
        w[i] = g
        cg, _, _ = cagr_at_dd(eng_tr, w, TARGET_DD)
        if cg > best_cg:
            best_cg, best_w = cg, g
    flag = "  UP" if best_w > CUR[i] * 1.3 else ("  DOWN" if best_w < CUR[i] * 0.77 else "")
    print(f"  {m:<30}{CUR[i]:>6.2f}{best_w:>7.2f}{best_cg:>9.0f}%{flag}")

# ── STEP 3 — joint coordinate ascent at MATCHED DD ───────────────────
print("\n" + "=" * 72)
print(f"STEP 3 — JOINT coordinate-ascent: max CAGR at FIXED {TARGET_DD*100:.1f}% TRAIN DD")
print("=" * 72)
w = CUR[:]
for it in range(4):
    improved = False
    for i in range(N):
        base = w[i]
        best_w, best_cg = base, cagr_at_dd(eng_tr, w, TARGET_DD)[0]
        for g in GRID:
            w[i] = g
            cg = cagr_at_dd(eng_tr, w, TARGET_DD)[0]
            if cg > best_cg * 1.001:
                best_cg, best_w = cg, g
        w[i] = best_w
        if best_w != base:
            improved = True
    cg_i, dd_i, k_i = cagr_at_dd(eng_tr, w, TARGET_DD)
    print(f"  pass {it+1}: CAGR@{TARGET_DD*100:.0f}%DD {cg_i:8.0f}%  (vs current {base_cg:.0f}%)  scale k={k_i:.2f}")
    if not improved:
        break
OPT = w[:]

# ── STEP 4 — LOCK mix, evaluate OOS at each block's own matched DD ────
print("\n" + "=" * 72)
print("STEP 4 — OUT-OF-SAMPLE: lock the optimized MIX, re-test on 2023-2026 (unseen)")
print("  Every mix rescaled to the SAME drawdown on each block → pure mix comparison.")
print("=" * 72)
BLEND = [0.5 * CUR[i] + 0.5 * OPT[i] for i in range(N)]


def cmp_block(tag, eng, target):
    cg_c, dd_c, _ = cagr_at_dd(eng, CUR, target)
    cg_o, dd_o, _ = cagr_at_dd(eng, OPT, target)
    cg_b, dd_b, _ = cagr_at_dd(eng, BLEND, target)
    lift_o = (cg_o / cg_c - 1) * 100
    lift_b = (cg_b / cg_c - 1) * 100
    print(f"  {tag} (all held to -{target*100:.1f}% DD):")
    print(f"     current  CAGR {cg_c:8.0f}%")
    print(f"     optimized CAGR {cg_o:8.0f}%   ({lift_o:+.0f}% vs current)")
    print(f"     blend    CAGR {cg_b:8.0f}%   ({lift_b:+.0f}% vs current)")


cmp_block("TRAIN 2018-2022 (SEEN)", eng_tr, 0.288)
cmp_block("TEST  2023-2026 (UNSEEN — the honest test)", eng_te, 0.304)
cmp_block("FULL  2018-2026", eng_full, 0.304)

# ── STEP 5 — global scale dial ───────────────────────────────────────
print("\n" + "=" * 72)
print("STEP 5 — GLOBAL RISK DIAL (multiply ALL current weights, full period)")
print("=" * 72)
print(f"  {'mult':>5}{'FinalEq':>14}{'CAGR%':>9}{'MaxDD%':>9}{'MAR':>7}")
for mult in (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0):
    ww = [c * mult for c in CUR]
    fe, dd, cg, mr = sim(eng_full, ww)
    print(f"  {mult:>5.2f}{fmt_eq(fe):>14}{cg:>9.1f}{-dd*100:>9.1f}{mr:>7.2f}")

# ── dump optimized weights table ─────────────────────────────────────
print("\n" + "=" * 72)
print("OPTIMIZED weights (joint) vs current — for inspection")
print("=" * 72)
print(f"  {'MODULE':<30}{'cur%':>7}{'opt%':>7}{'x':>6}")
for m in MODULES:
    i = MIDX[m]
    x = OPT[i] / CUR[i] if CUR[i] else 0
    print(f"  {m:<30}{CUR[i]:>7.2f}{OPT[i]:>7.2f}{x:>6.1f}")
