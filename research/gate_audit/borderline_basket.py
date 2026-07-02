"""GATE AUDIT — BORDERLINE BASKET (key: borderline-basket).
Assemble every near-miss of the last month that is POSITIVE at its honest booked cost but
failed >=1 non-existence gate (scale / n / drought-shape / regime concentration / deployability),
combine at equal risk, compute joint performance + mutual correlation + book correlation.

Sleeves (booking = the DESK'S honest cost, not the optimistic one):
  1. BRK   Breakout Runner v1.0 portfolio A @ CM1 (real measured spread+swap). CM2 shown as stress.
  2. FOMC  Pre-FOMC drift US500+USTEC (0.5x each; pessimistic spread+swap, on-disk trades).
  3. NG    NatGas Sep-Nov winter-build long (web 2000-26, 1x real cost, on-disk trades).
  4. CORN  Corn post-pollination short Jul-Sep (web, 1x, on-disk trades).
  5. JPN   JPN225 EMA50-reclaim RR3 D1 (1x 80-pt real BB spread + swap, on-disk trades).
  6. VIXF  VIX spike-fade short k2 t2 — DELAYED t+2 open entry (the tradeable booking),
           1x spread + backwardation carry. Regenerated via fast_sim (no CSV was saved).

Excluded one-gate failures (documented in FINDINGS): BRENT-WTI RV (-24.5R at honest fixed-lot),
gold short (real-spread PF 0.96 = negative), NR7 vol filter (overlay, not a sleeve),
TOM USTEC (sibling-inconsistent, t=0.71), London Breakout (train-negative recency).

Writes: research/gate_audit/borderline_basket_monthly.csv + _stats.txt. ASCII-only prints.
"""
import pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research" / "dukascopy"))
from drought_hunt_helpers import fast_sim

H2 = ROOT / "research" / "drought_hunt2"
OUT = ROOT / "research" / "gate_audit"

# ---------------- sleeve loaders -> DataFrame(exit_dt, r) at equal 1R-per-trade risk ----------
def sl_breakout(col="r_cm1"):
    df = pd.read_csv(ROOT / "research" / "breakout_runner" / "out" / "trades_PORTFOLIO_A_CM2_0.25pct.csv",
                     parse_dates=["dt_exit"])
    return pd.DataFrame({"exit_dt": df["dt_exit"], "r": df[col]})

def sl_fomc():
    a = pd.read_csv(H2 / "trades_FOMC_US500.csv", parse_dates=["dt_exit"])
    b = pd.read_csv(H2 / "trades_FOMC_USTEC.csv", parse_dates=["dt_exit"])
    # one EVENT sleeve: 0.5R per symbol per event -> equal total risk per event
    df = pd.concat([a, b], ignore_index=True)
    return pd.DataFrame({"exit_dt": df["dt_exit"], "r": df["r_net"] * 0.5})

def sl_csv(name):
    df = pd.read_csv(H2 / name, parse_dates=["dt_exit"])
    return pd.DataFrame({"exit_dt": df["dt_exit"], "r": df["r_net"]})

def sl_jpn():
    df = pd.read_csv(H2 / "tmp" / "JPN225_EMA50REC_RR3_1x.csv", parse_dates=["exit_dt"])
    return pd.DataFrame({"exit_dt": df["exit_dt"], "r": df["r_net"]})

def sl_vix_fade_delayed():
    vix = pd.read_csv(H2 / "vix_spot_daily.csv", parse_dates=["dt"])
    vix = vix[["dt", "open", "high", "low", "close"]].dropna().sort_values("dt").reset_index(drop=True)
    pc = vix["close"].shift(1)
    vix["tr"] = pd.concat([(vix.high - vix.low).abs(), (vix.high - pc).abs(),
                           (vix.low - pc).abs()], axis=1).max(axis=1)
    vix["atr14"] = vix["tr"].rolling(14, min_periods=14).mean()
    vix["sma10"] = vix["close"].rolling(10).mean()
    o, h, l, c = vix["open"].values, vix["high"].values, vix["low"].values, vix["close"].values
    atr, dts = vix["atr14"].values, vix["dt"].values
    sig = (vix["close"] > 1.25 * vix["sma10"]).fillna(False).values
    sig2 = np.roll(sig, 1); sig2[0] = False          # DELAYED t+2 open (tradeable booking)
    trades = fast_sim(o, h, l, c, atr, sig2, dts, -1, 2.0, 2.0, 15, "VIX", "F4d")
    df = pd.DataFrame(trades)
    df["entry_dt"] = pd.to_datetime(df["entry_dt"]); df["exit_dt"] = pd.to_datetime(df["exit_dt"])
    SPREAD_1X, ROLL_NIGHT = 0.17, 0.0556 * 7 / 5
    df["spread_r"] = SPREAD_1X / df["stop_dist"]
    nights = df["hold_h"].clip(lower=0)
    df["swap_r"] = np.where(df["entry_px"] >= 25.0, ROLL_NIGHT * nights / df["stop_dist"], 0.0)
    df["r_net"] = df["r"] - df["spread_r"] - df["swap_r"]
    return pd.DataFrame({"exit_dt": df["exit_dt"], "r": df["r_net"]})

SLEEVES = {
    "BRK":  sl_breakout("r_cm1"),
    "FOMC": sl_fomc(),
    "NG":   sl_csv("_raw_S1_NG_winter_long_web.csv"),
    "CORN": sl_csv("_raw_S6_ZC_postpoll_short_web.csv"),
    "JPN":  sl_jpn(),
    "VIXF": sl_vix_fade_delayed(),
}
BRK_CM2 = sl_breakout("r_cm2")   # stress booking

def wsum(df, a, b):
    m = (df["exit_dt"] >= a) & (df["exit_dt"] <= b)
    return df.loc[m, "r"].sum(), int(m.sum())

lines = []
def P(s=""):
    print(s); lines.append(s)

P("=" * 100)
P("PER-SLEEVE STATS (equal 1R per trade; honest booking)")
P("=" * 100)
P(f"{'sleeve':6} {'n':>5} {'sumR':>8} {'avgR':>7} {'t':>6} {'wr':>5} {'from':>8} {'to':>8} "
  f"{'tr/yr':>6} {'drought13-17':>13} {'modern18-26':>12}")
monthly = {}
meta = {}
for name, df in SLEEVES.items():
    df = df.dropna().sort_values("exit_dt")
    n = len(df); s = df["r"].sum(); avg = df["r"].mean()
    t = avg / (df["r"].std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
    wr = (df["r"] > 0).mean()
    a, b = df["exit_dt"].min(), df["exit_dt"].max()
    yrs = max((b - a).days / 365.25, 0.5)
    dr, drn = wsum(df, "2013-01-01", "2017-12-31")
    mo, mon = wsum(df, "2018-01-01", "2026-12-31")
    P(f"{name:6} {n:>5} {s:>+8.1f} {avg:>+7.3f} {t:>6.2f} {wr:>5.2f} {str(a)[:7]:>8} {str(b)[:7]:>8} "
      f"{n/yrs:>6.1f} {dr:>+9.1f}({drn:>3}) {mo:>+8.1f}({mon:>3})")
    m = df.set_index("exit_dt")["r"].resample("MS").sum()
    m = m.reindex(pd.date_range(m.index.min(), m.index.max(), freq="MS"), fill_value=0.0)
    monthly[name] = m
    meta[name] = dict(n=n, sum=s, avg=avg, t=t, start=a, end=b, tpy=n / yrs, std_m=m.std(ddof=1))

s2 = BRK_CM2["r"].sum()
P(f"(stress) BRK @CM2 booking: sumR {s2:+.1f} (the desk's conservative cost model)")

# ---------------- pairwise monthly correlations (overlapping active months) -------------------
P("")
P("=" * 100)
P("PAIRWISE MONTHLY-R CORRELATIONS (overlap of active windows, zero-filled inside each window)")
P("=" * 100)
names = list(monthly)
P("        " + "".join(f"{x:>8}" for x in names))
for i, x in enumerate(names):
    row = f"{x:8}"
    for j, y in enumerate(names):
        if j < i:
            row += " " * 8; continue
        a = max(monthly[x].index.min(), monthly[y].index.min())
        b = min(monthly[x].index.max(), monthly[y].index.max())
        mx, my = monthly[x].loc[a:b], monthly[y].loc[a:b]
        cc = mx.corr(my) if len(mx) > 11 else np.nan
        row += f"{cc:>8.2f}" if np.isfinite(cc) else f"{'n/a':>8}"
    P(row)

# ---------------- baskets --------------------------------------------------------------------
idx = pd.date_range(min(m.index.min() for m in monthly.values()),
                    max(m.index.max() for m in monthly.values()), freq="MS")
M = pd.DataFrame({k: m.reindex(idx) for k, m in monthly.items()})  # NaN outside active window

def basket_stats(w, tag, window=None):
    B = (M * pd.Series(w)).sum(axis=1, min_count=1).dropna()
    if window:
        B = B.loc[window[0]:window[1]]
    n_act = (M.notna() @ np.ones(len(names))).loc[B.index]
    tot = B.sum(); mu, sd = B.mean(), B.std(ddof=1)
    t = mu / (sd / np.sqrt(len(B)))
    cum = B.cumsum(); dd = (cum - cum.cummax()).min()
    ann_sharpe = mu / sd * np.sqrt(12)
    dr = B.loc["2013-01-01":"2017-12-31"].sum()
    mo = B.loc["2018-01-01":"2026-12-31"].sum()
    yrs = len(B) / 12
    P(f"{tag}: months={len(B)} totalR={tot:+.1f} ({tot/yrs:+.2f}R/yr) t={t:+.2f} "
      f"Sharpe(ann)={ann_sharpe:+.2f} maxDD={dd:+.1f}R drought={dr:+.1f} modern={mo:+.1f}")
    return B

P("")
P("=" * 100)
P("BASKET A: EQUAL PER-TRADE RISK (1R every trade, every sleeve) — raw sum")
P("=" * 100)
w_eq = {k: 1.0 for k in names}
B_eq = basket_stats(w_eq, "A full-history")
basket_stats(w_eq, "A common 2018-01..2026-06", ("2018-01-01", "2026-06-30"))
basket_stats(w_eq, "A drought 2013-01..2017-12", ("2013-01-01", "2017-12-31"))
P("NOTE: sleeve monthly-R stds are wildly unequal -> A is dominated by BRK "
  + str({k: round(v["std_m"], 2) for k, v in meta.items()}))

P("")
P("=" * 100)
P("BASKET B: EQUAL-RISK (vol parity) — per-trade risk scaled so each sleeve's monthly-R std")
P("matches the BRK sleeve's (cap 3.0x to keep per-trade sizes sane). In-sample weights, declared.")
P("=" * 100)
ref = meta["BRK"]["std_m"]
w_vp = {k: min(ref / meta[k]["std_m"], 3.0) for k in names}
P("weights (R per trade): " + str({k: round(v, 2) for k, v in w_vp.items()}))
B_vp = basket_stats(w_vp, "B full-history")
basket_stats(w_vp, "B common 2018-01..2026-06", ("2018-01-01", "2026-06-30"))
basket_stats(w_vp, "B drought 2013-01..2017-12", ("2013-01-01", "2017-12-31"))

P("")
P("BASKET B ex-BRK (the 5 thin sleeves alone, vol-parity):")
w_x = dict(w_vp); w_x["BRK"] = 0.0
B_x = basket_stats(w_x, "B ex-BRK full")
basket_stats(w_x, "B ex-BRK drought", ("2013-01-01", "2017-12-31"))
basket_stats(w_x, "B ex-BRK modern", ("2018-01-01", "2026-06-30"))

P("")
P("BASKET B with BRK @CM2 (conservative cost stress):")
m2 = BRK_CM2.set_index("exit_dt")["r"].resample("MS").sum()
m2 = m2.reindex(pd.date_range(m2.index.min(), m2.index.max(), freq="MS"), fill_value=0.0)
M2 = M.copy(); M2["BRK"] = m2.reindex(idx)
Msave, globals()["M"] = M, M2
M = M2
basket_stats(w_vp, "B full @CM2")
M = Msave

# ---------------- correlation to the honest deep book + book impact ---------------------------
P("")
P("=" * 100)
P("VS THE HONEST DEEP BOOK (research/dukascopy/output/portfolio_trades.csv, monthly r_net)")
P("=" * 100)
book = pd.read_csv(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv",
                   parse_dates=["exit_dt"])
bm = book.set_index("exit_dt")["r_net"].resample("MS").sum()
for tag, B in [("basket A", B_eq), ("basket B", B_vp), ("basket B ex-BRK", B_x)]:
    al = pd.concat([bm, B], axis=1, keys=["book", "bk"]).dropna()
    P(f"corr(book, {tag}) on {len(al)} joint months: {al['book'].corr(al['bk']):+.3f}")

# book impact: add basket B scaled to 10% / 25% of book monthly std, 2011-09..2026-06
al = pd.concat([bm, B_vp], axis=1, keys=["book", "bk"]).dropna()
sb, sk = al["book"].std(ddof=1), al["bk"].std(ddof=1)
for frac in (0.10, 0.25):
    lam = frac * sb / sk
    mix = al["book"] + lam * al["bk"]
    def sh(x): return x.mean() / x.std(ddof=1) * np.sqrt(12)
    def mdd(x): c = x.cumsum(); return (c - c.cummax()).min()
    P(f"book + {frac:.0%}-vol basket B (lambda={lam:.2f}): Sharpe {sh(al['book']):+.2f} -> {sh(mix):+.2f}, "
      f"maxDD(monthly R) {mdd(al['book']):+.1f} -> {mdd(mix):+.1f} on {len(al)} months")

# drought window book impact
ald = al.loc["2013-01-01":"2017-12-31"]
lam = 0.25 * sb / sk
P(f"drought 2013-17: book {ald['book'].sum():+.1f}R, basketB adds {lam * ald['bk'].sum():+.1f}R at 25%-vol scale")

# ---------------- persist --------------------------------------------------------------------
outM = M.copy(); outM["basket_A"] = B_eq.reindex(idx); outM["basket_B_volparity"] = B_vp.reindex(idx)
outM.to_csv(OUT / "borderline_basket_monthly.csv")
(OUT / "borderline_basket_stats.txt").write_text("\n".join(lines), encoding="ascii", errors="replace")
P("")
P("saved: borderline_basket_monthly.csv + borderline_basket_stats.txt")
