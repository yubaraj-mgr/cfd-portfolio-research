"""
DROUGHT CONFIRM — two highest-value follow-ups, both run honestly:

PART A — GOLD SHORT on REAL IC `.a` DATA (2018-2026). The drought benefit was shown on
  Dukascopy; IC has no drought, so the IC question is: does the module behave consistently
  (positive/neutral, low/neg corr) and NOT hurt the live book's -30% drawdown or its crash
  protection? This is the deploy gate.

PART B — STRUCTURAL FIX: a trend filter on the index NR7 SHORTS so they stop shorting a
  confirmed melt-up (the -348R of the -427R drought bleed). The HARD test: does filtering the
  uptrend-shorts shrink the drought loss WITHOUT giving up the 2020/2022 crash protection those
  shorts exist for? (Filtering losers usually fails here — we test it, we don't assume.)

Engine: the parity-validated fast_sim (drought_hunt_helpers). Scoring: drought_lib.scorecard.
Research only.
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
import importlib.util
def _imp(name, rel):
    s = importlib.util.spec_from_file_location(name, ROOT / rel); m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m); return m
dl = _imp("dl", "research/dukascopy/drought_lib.py")
H  = _imp("dh", "research/dukascopy/drought_hunt_helpers.py")

D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
CRASH = [2008, 2020, 2022]


def load_h1_path(path):
    """same indicators as H.load_h1, but from an arbitrary file (IC feed)."""
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], errors="coerce")
    for c in ["open", "high", "low", "close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["dt"]).sort_values("dt").reset_index(drop=True)
    pc = df["close"].shift(1)
    df["tr"] = pd.concat([(df.high - df.low).abs(), (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    df["don_lo20"] = df["low"].rolling(20).min().shift(1)
    df["ema200"] = df["close"].ewm(span=200, adjust=False, min_periods=200).mean()
    return df


def monthly_r(t):
    t = t.dropna(subset=["r_net"]).copy(); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    return t.set_index("exit_dt")["r_net"].resample("ME").sum()


# ════════════════════════ PART A — GOLD SHORT on IC DATA ════════════════════════
print("=" * 96)
print("PART A — GOLD SHORT (don_break_S20, 1xATR, RR3) on REAL IC gold data 2018-2026")
print("=" * 96)
df = load_h1_path(ROOT / "data" / "mt5_broker" / "XAUUSD.a_H1.csv")
o, h, l, c, atr, dt = (df["open"].values, df["high"].values, df["low"].values,
                       df["close"].values, df["atr14"].values, df["dt"].values)
sig = (df["close"] < df["don_lo20"]).fillna(False).values
tr = pd.DataFrame(pbf.apply_costs(H.fast_sim(o, h, l, c, atr, sig, dt, -1, 1.0, 3.0, 0,
                                             "XAUUSD.a", "GOLD_SHORT_don_break_S20")))
tr["entry_dt"] = pd.to_datetime(tr["entry_dt"]); tr["exit_dt"] = pd.to_datetime(tr["exit_dt"])
r = tr["r_net"]
print(f"  IC-era: n={len(tr)}  win={ (r>0).mean()*100:.1f}%  avgR={r.mean():+.3f}  SumR={r.sum():+.1f}")
ty = tr.copy(); ty["y"] = ty.exit_dt.dt.year
print("  per-year SumR: " + "  ".join(f"{y}:{g.r_net.sum():+.1f}" for y, g in ty.groupby("y")))

IC = dl.load("IC")
icm = monthly_r(IC); cm = monthly_r(tr)
j = pd.concat([icm.rename("b"), cm.rename("c")], axis=1).dropna()
print(f"  corr to live IC book (monthly R): {j['b'].corr(j['c']):+.3f}")

# IC portfolio impact: add the gold short to the IC book, watch IC drawdown + return
cand = tr.copy(); cand["symbol"] = "XAUUSD.a"; cand["module"] = "GOLD_SHORT_don_break_S20"
base = dl.simulate(IC)[0]; base_dd = dl._dd_pct(base["equity"].values, dl.INITIAL); base_ret = base["equity"].iloc[-1] / dl.INITIAL
print(f"\n  IC book baseline:        DD={base_dd:6.1f}%   ret=x{base_ret:8.1f}")
for rp in [0.10, 0.25, 0.50]:
    cc = cand.copy(); cc["base_risk"] = rp
    merged = pd.concat([IC, cc[IC.columns.intersection(cc.columns)]], ignore_index=True).sort_values("entry_dt").reset_index(drop=True)
    cv = dl.simulate(merged)[0]; dd = dl._dd_pct(cv["equity"].values, dl.INITIAL); ret = cv["equity"].iloc[-1] / dl.INITIAL
    print(f"  + gold short @{rp:.2f}%:     DD={dd:6.1f}%   ret=x{ret:8.1f}")


# ════════════════════════ PART B — TREND FILTER on index NR7 shorts ════════════════════════
print("\n" + "=" * 96)
print("PART B — TREND FILTER on index NR7 SHORTS (don't short a confirmed melt-up)")
print("=" * 96)
DEEP = dl.load("DEEP")
NR7 = ["US500_NR7_Short", "USTEC_NR7_Short"]

# build daily regime per index
reg = {}
for sym in ["US500.a", "USTEC.a"]:
    d = pd.read_csv(H.DATA / f"{sym}_Daily.csv")
    d.columns = [x.strip("<>").lower() for x in d.columns]
    d["dt"] = pd.to_datetime(d["date"] + " " + d["time"], errors="coerce")
    d["close"] = pd.to_numeric(d["close"], errors="coerce")
    d = d.dropna(subset=["dt"]).sort_values("dt").reset_index(drop=True)
    d["ema200"] = d["close"].ewm(span=200, adjust=False, min_periods=200).mean()
    d["ema50"] = d["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    d["ema50_slope"] = d["ema50"] - d["ema50"].shift(20)
    reg[sym] = d[["dt", "close", "ema200", "ema50_slope"]]

def tag(trades):
    out = []
    for sym, g in trades.groupby("symbol"):
        g = g.sort_values("entry_dt")
        m = pd.merge_asof(g, reg[sym].sort_values("dt"), left_on="entry_dt", right_on="dt", direction="backward")
        out.append(m)
    return pd.concat(out, ignore_index=True)

nr7_tr = tag(DEEP[DEEP.module.isin(NR7)].copy())
nr7_tr["above200"] = nr7_tr["close"] > nr7_tr["ema200"]
nr7_tr["meltup"]   = (nr7_tr["close"] > nr7_tr["ema200"]) & (nr7_tr["ema50_slope"] > 0)
nr7_tr["y"] = nr7_tr.exit_dt.dt.year

def slice_sumr(mask, years=None, drought=False):
    s = nr7_tr[mask]
    if drought: s = s[(s.exit_dt >= D0) & (s.exit_dt < D1)]
    if years:   s = s[s.y.isin(years)]
    return s["r_net"].sum(), len(s)

print(f"  index NR7 shorts: {len(nr7_tr)} trades total")
for name, keepmask in [("F0 baseline (no filter)", pd.Series(True, index=nr7_tr.index)),
                       ("F1 skip if close>EMA200", ~nr7_tr["above200"]),
                       ("F2 skip if confirmed melt-up", ~nr7_tr["meltup"])]:
    dr, ndr = slice_sumr(keepmask & ((nr7_tr.exit_dt >= D0) & (nr7_tr.exit_dt < D1)))
    cr, ncr = slice_sumr(keepmask & nr7_tr.y.isin(CRASH))
    fr, nfr = slice_sumr(keepmask)
    skipped = (~keepmask).sum()
    print(f"  {name:30} kept={int(keepmask.sum()):4d} skip={int(skipped):4d} | "
          f"drought SumR={dr:+7.1f}(n{ndr})  crash SumR={cr:+6.1f}(n{ncr})  full SumR={fr:+7.1f}")

# portfolio impact: rebuild DEEP with the F2-filtered NR7 shorts, scorecard
print()
keep_ids = set(nr7_tr[~nr7_tr["meltup"]].entry_dt.astype(str) + "|" + nr7_tr[~nr7_tr["meltup"]].symbol)
def filt_deep(meltcol):
    keep = nr7_tr[~nr7_tr[meltcol]]
    key_keep = set(zip(keep.entry_dt, keep.symbol, keep.module))
    nonnr7 = DEEP[~DEEP.module.isin(NR7)]
    nr7keep = DEEP[DEEP.module.isin(NR7)].copy()
    nr7keep = nr7keep[[(e, s, m) in key_keep for e, s, m in zip(nr7keep.entry_dt, nr7keep.symbol, nr7keep.module)]]
    return pd.concat([nonnr7, nr7keep], ignore_index=True).sort_values("entry_dt").reset_index(drop=True)

IC2 = dl.load("IC")
dl.scorecard("DEEP baseline", DEEP, IC2)
dl.scorecard("DEEP + F1 (skip>EMA200)", filt_deep("above200"), IC2)
dl.scorecard("DEEP + F2 (skip melt-up)", filt_deep("meltup"), IC2)
print("\nKEY: want drought SumR up toward 0 AND crash SumR preserved. If crash protection drops, the")
print("     filter trades drought relief for crash risk -- a bad deal on a fat-tailed book.")
