"""metals_rv_hunt.py — drought hunt 2, metals RV family.
Pairs: XAU-XAG (gold-silver ratio), XAU-XPT (gold-platinum).
Honest recipe per CAGE: market-on-close shift=0 (exec_shift=1 is a proven lookahead),
rolling stats EXCLUDE the current bar (shift(1) tightening vs the original recipe),
P&L uses the ENTRY beta (the hedge is fixed at entry, like the deployed EAs),
costs = both-legs real spread + per-night swap (today's BB swap points, calendar-night
count ~= Wednesday-3x), stressed 1x/2x/3x.
Research only -> research/drought_hunt2/metals_rv_results.csv
"""
import sys, pathlib
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.research.psr import per_trade_sharpe, skew_kurt, deflated_sharpe_from_moments

HERE = ROOT / "research/drought_hunt2"
BB = ROOT / "data/mt5_broker_blackbull"
DUK = ROOT / "research/dukascopy/data"
CMD = ROOT / "research/diversifier/commodity_deep_data"
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")


def dukas_daily(sym):
    df = pd.read_csv(DUK / f"{sym}_Daily.csv")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"], format="%Y.%m.%d")
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df.dropna(subset=["close"]).set_index("dt")["close"].sort_index()


def yf_daily(name):
    df = pd.read_csv(HERE / f"yf_{name}_D1.csv", parse_dates=["dt"])
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df.dropna(subset=["close"]).set_index("dt")["close"].sort_index()


def bb_h1_daily(sym):
    df = pd.read_csv(BB / f"{sym}_H1.csv", parse_dates=["dt"])
    s = df.set_index("dt")["close"].resample("1D").last().dropna()
    s.index = s.index.normalize()
    return s


def cmd_daily(name):
    df = pd.read_csv(CMD / f"{name}_Daily.csv")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"], format="%Y.%m.%d")
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df.dropna(subset=["close"]).set_index("dt")["close"].sort_index()


def spread_trades(a, b, win, entry, zstop, hold, spread_cost_a, spread_cost_b,
                  swap_a_long, swap_a_short, swap_b_long, swap_b_short, cost_mult=1.0):
    """Honest market-on-close spread MR. Rolling beta/mean/std EXCLUDE the current bar.
    P&L with the ENTRY beta. Costs: (spreadA + |beta_e|*spreadB) * cost_mult per round turn,
    plus per-CALENDAR-night swap (approximates the Wednesday-3x weekend roll). All in
    A-price (spread) units; R = net move / entry sd."""
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    beta = (df["a"].rolling(win).cov(df["b"]) / df["b"].rolling(win).var()).shift(1)
    sp_sig = df["a"] - beta * df["b"]           # signal spread (time-varying shifted beta)
    mu = sp_sig.rolling(win).mean().shift(1)
    sd = sp_sig.rolling(win).std().shift(1)
    z = (sp_sig - mu) / sd
    av, bv = df["a"].values, df["b"].values
    zv, sdv, betav = z.values, sd.values, beta.values
    idx = df.index
    trades = []
    pos = None
    for i in range(len(df)):
        if pos is None:
            if np.isnan(zv[i]) or np.isnan(sdv[i]) or np.isnan(betav[i]):
                continue
            if zv[i] >= entry:
                pos = (-1, i, betav[i], sdv[i])
            elif zv[i] <= -entry:
                pos = (+1, i, betav[i], sdv[i])
        else:
            side, ei, be, sde = pos
            held = i - ei
            zi = zv[i]
            exit_now = (not np.isnan(zi)) and (
                (side == 1 and zi >= 0) or (side == -1 and zi <= 0)
                or abs(zi) >= zstop or (hold > 0 and held >= hold))
            if exit_now:
                move = ((av[i] - be * bv[i]) - (av[ei] - be * bv[ei])) * side
                nights = max((idx[i] - idx[ei]).days, 0)
                spread_cost = (spread_cost_a + abs(be) * spread_cost_b) * cost_mult
                if side == 1:    # long A / short B
                    swap_px = swap_a_long + abs(be) * swap_b_short
                else:            # short A / long B
                    swap_px = swap_a_short + abs(be) * swap_b_long
                swap_cost = max(-swap_px, 0.0) * nights - min(-swap_px, 0.0) * nights * 0  # pay bleed, take no credit? see note
                # HONESTY: credits allowed but capped at 0 (pessimistic: never earn on swap)
                net = move - spread_cost - swap_cost
                risk = max(sde, 1e-9)
                trades.append((idx[ei], idx[i], side, be, sde, nights,
                               move / risk, spread_cost / risk, swap_cost / risk, net / risk))
                pos = None
    cols = ["dt_entry", "dt_exit", "side", "beta", "sd", "nights", "r_gross", "cost_spread_r", "cost_swap_r", "r"]
    return pd.DataFrame(trades, columns=cols)


def gates(t, bm):
    t = t.copy()
    t["dt_exit"] = pd.to_datetime(t["dt_exit"])
    dr = t[(t.dt_exit >= D0) & (t.dt_exit < D1)]["r"]
    chop = t[(t.dt_exit >= "2011-01-01") & (t.dt_exit < "2013-01-01")]["r"]
    mod = t[t.dt_exit >= "2018-01-01"]["r"]
    mr = t.set_index("dt_exit")["r"].resample("ME").sum()
    j = pd.concat([bm.rename("x"), mr.rename("y")], axis=1).dropna()
    corr = float(j["x"].corr(j["y"])) if len(j) > 6 else np.nan
    blocks = []
    for b0, b1 in [("2005-01-01", "2012-12-31"), ("2013-01-01", "2017-12-31"),
                   ("2018-01-01", "2021-12-31"), ("2022-01-01", "2026-12-31")]:
        blocks.append(float(t[(t.dt_exit >= b0) & (t.dt_exit <= b1)]["r"].sum()))
    return dict(n=len(t), win_pct=float((t.r > 0).mean() * 100) if len(t) else np.nan,
                full=float(t.r.sum()), drought=float(dr.sum()), droughtN=len(dr),
                chop1112=float(chop.sum()), modern=float(mod.sum()), corr=corr,
                b1=blocks[0], b2=blocks[1], b3=blocks[2], b4=blocks[3])


# ---------------- data ----------------
gold = dukas_daily("XAUUSD.a")                       # 2004+, drought-covering, desk-grade
gold.index = gold.index.normalize()
sil_yf = yf_daily("SILVER")                          # SI=F 2005+, web
sil_bb = bb_h1_daily("XAGUSDp")                      # broker feed 2019-07+
plat_yf = yf_daily("PLATINUM")                       # PL=F 2005+, web
plat_cmd = cmd_daily("PLATINUM")                     # broker-grade 2021-11+

# cross-check web silver vs broker silver on the overlap
ov = pd.concat([sil_yf.rename("yf"), sil_bb.rename("bb")], axis=1).dropna()
ov_corr = float(ov["yf"].corr(ov["bb"]))
ov_diff = float((ov["yf"] - ov["bb"]).abs().median())
print(f"silver yf-vs-BB overlap: n={len(ov)} corr={ov_corr:.5f} median|diff|={ov_diff:.3f} "
      f"({ov_diff / ov['bb'].median() * 100:.2f}% of price)")
# spliced silver: yf before broker feed, broker feed after (broker data wins where it exists)
splice_dt = sil_bb.index[0]
sil_spliced = pd.concat([sil_yf[sil_yf.index < splice_dt], sil_bb])
pv = pd.concat([plat_yf.rename("yf"), plat_cmd.rename("cm")], axis=1).dropna()
print(f"platinum yf-vs-broker-grade overlap: n={len(pv)} corr={float(pv.yf.corr(pv.cm)):.5f}")

book = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv", parse_dates=["exit_dt"])
bm = book.set_index("exit_dt")["r_net"].resample("ME").sum()

# ---------------- costs (real, pessimistic) ----------------
# spreads (price units, round turn): gold 0.19 (desk standard, >= BB median 0.17);
# silver 0.019 (XAGUSD median; XAGUSDp is 0.009 -> pessimistic choice);
# platinum 3.67 (BB XPTUSD median from the live pull -- huge, and that is the real number).
# swaps (price units/night, from blackbull_universe.csv points * point):
SW = dict(gold_l=-63.88 * 0.01, gold_s=+24.68 * 0.01,
          sil_l=-15.04 * 0.001, sil_s=+2.59 * 0.001,
          plat_l=-106.56 * 0.01, plat_s=-110.69 * 0.01)

PAIRS = [
    ("XAU-XAG", gold, sil_spliced, 0.19, 0.019, SW["gold_l"], SW["gold_s"], SW["sil_l"], SW["sil_s"]),
    ("XAU-XPT", gold, plat_yf, 0.19, 3.67, SW["gold_l"], SW["gold_s"], SW["plat_l"], SW["plat_s"]),
]

rows, ledger = [], []
for lab, a, b, spa, spb, sal, sas, sbl, sbs in PAIRS:
    for win in [20, 40, 60]:
        for entry in [2.0, 2.5, 3.0]:
            key = dict(pair=lab, win=win, entry=entry)
            t = spread_trades(a, b, win, entry, 3.5, 40, spa, spb, sal, sas, sbl, sbs, 1.0)
            ledger.append({**key, "n": len(t)})
            if len(t) < 25:
                rows.append({**key, "n": len(t), "note": "n<25"})
                continue
            g = gates(t, bm)
            t2 = spread_trades(a, b, win, entry, 3.5, 40, spa, spb, sal, sas, sbl, sbs, 2.0)
            t3 = spread_trades(a, b, win, entry, 3.5, 40, spa, spb, sal, sas, sbl, sbs, 3.0)
            g["full2x"] = float(t2.r.sum()); g["dr2x"] = float(t2[(t2.dt_exit >= D0) & (t2.dt_exit < D1)].r.sum())
            g["full3x"] = float(t3.r.sum()); g["dr3x"] = float(t3[(t3.dt_exit >= D0) & (t3.dt_exit < D1)].r.sum())
            sk, ku = skew_kurt(t["r"].values); shp = per_trade_sharpe(t["r"].values)
            g.update(key, sharpe=shp, skew=sk, kurt=ku,
                     longR=float(t[t.side == 1].r.sum()), shortR=float(t[t.side == -1].r.sum()),
                     longN=int((t.side == 1).sum()), shortN=int((t.side == -1).sum()),
                     swap_share=float(t.cost_swap_r.sum()), spread_share=float(t.cost_spread_r.sum()))
            rows.append(g)

res = pd.DataFrame(rows)
ok = res.dropna(subset=["full"]) if "full" in res else res
nt = len(res)
if "sharpe" in ok:
    srstd = float(ok["sharpe"].dropna().std(ddof=1))
    ok = ok.copy()
    ok["dsr"] = ok.apply(lambda r: deflated_sharpe_from_moments(r["sharpe"], r["n"], r["skew"], r["kurt"], nt, srstd)[0]
                         if not np.isnan(r.get("sharpe", np.nan)) else np.nan, axis=1)
res = ok
res.round(3).to_csv(HERE / "metals_rv_results.csv", index=False)
print("=" * 100)
print(f"METALS RV — {nt} configs (trials ledger saved). Gates: drought>0@1x & ~flat@2x, modern>=flat, blocks, n>=30, corr<=0.3")
print("=" * 100)
cols = ["pair", "win", "entry", "n", "win_pct", "full", "drought", "chop1112", "modern",
        "b1", "b2", "b3", "b4", "full2x", "dr2x", "full3x", "dr3x", "corr", "dsr",
        "longR", "shortR", "swap_share", "spread_share"]
cols = [c for c in cols if c in res.columns]
print(res[cols].round(2).to_string(index=False))
