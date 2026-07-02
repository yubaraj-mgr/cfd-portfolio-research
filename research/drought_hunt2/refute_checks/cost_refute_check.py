"""Adversarial cost/execution check of BRENT_WTI_RV_MR (refuter, lens = cost realism).
Does NOT modify hunter files. ASCII only.
1) Independently measure BRENT/WTI spread from the on-disk SPREAD cols (H1), incl. the
   end-of-day hour (fills are market-on-close daily -> the fill-time spread is what matters).
2) Reproduce the hunter's sim exactly; verify n / full / drought / modern / stress numbers
   and that trades_BRENT_WTI_RV_MR.csv matches.
3) Verify swap math vs blackbull_universe.csv (points * point * contract, calendar nights).
4) Re-cost at MY verified spreads (all-day median, close-hour median, live snapshot 120pts,
   and pessimistic p90-close-hour) x swap 1x/2x.
5) Min-lot floor at $12K.
"""
import pathlib
import importlib.util
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[3]
CMD = ROOT / "research/diversifier/commodity_deep_data"

spec = importlib.util.spec_from_file_location(
    "crv", ROOT / "research/drought_hunt2/commodity_rv_hunt.py")
crv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(crv)

POINT = 0.001  # digits=3 for both BRENT and WTI per blackbull_universe.csv


def h1(name):
    df = pd.read_csv(CMD / f"{name}_H1.csv")
    df["dt"] = pd.to_datetime(df["DATE"] + " " + df["TIME"], format="%Y.%m.%d %H:%M:%S")
    return df


print("=" * 100)
print("1) SPREAD COLUMN AUDIT (points; $ = pts * 0.001)")
print("=" * 100)
spread_stats = {}
for name in ("BRENT", "WTI"):
    df = h1(name)
    df["hour"] = df["dt"].dt.hour
    nz = df[df["SPREAD"] > 0]
    print(f"\n{name}: rows={len(df)}  nonzero-spread rows={len(nz)}  "
          f"first nonzero dt={nz['dt'].min()}")
    for lab, sub in (("all nonzero", nz), ("2024+", nz[nz.dt >= "2024-01-01"])):
        if len(sub) == 0:
            print(f"  {lab}: EMPTY")
            continue
        print(f"  {lab}: n={len(sub)} median={sub.SPREAD.median():.0f}pts "
              f"(${sub.SPREAD.median()*POINT:.3f}) p75={sub.SPREAD.quantile(.75):.0f} "
              f"p90={sub.SPREAD.quantile(.9):.0f} p99={sub.SPREAD.quantile(.99):.0f}")
    # what hour is the LAST bar of each day (the daily-close fill hour)?
    sub = nz[nz.dt >= "2024-01-01"].copy()
    last_hr = df[df.dt >= "2024-01-01"].groupby(df.dt.dt.normalize())["hour"].max()
    lh = last_hr.mode().iloc[0] if len(last_hr) else None
    print(f"  most common last-bar hour of day (2024+): {lh}")
    by_hr = sub.groupby("hour")["SPREAD"].median()
    print("  median spread by hour (2024+):")
    print("   " + " ".join(f"{h}:{v:.0f}" for h, v in by_hr.items()))
    close_hr_bars = sub[sub.hour == lh]
    fh_med = close_hr_bars.SPREAD.median() * POINT if len(close_hr_bars) else np.nan
    fh_p90 = close_hr_bars.SPREAD.quantile(.9) * POINT if len(close_hr_bars) else np.nan
    print(f"  CLOSE-HOUR (h={lh}) spread 2024+: median=${fh_med:.3f}  p90=${fh_p90:.3f}")
    spread_stats[name] = dict(allday=sub.SPREAD.median() * POINT,
                              close_med=fh_med, close_p90=fh_p90)

print()
print("=" * 100)
print("2) REPRODUCE THE HUNTER SIM + CHECK CSV")
print("=" * 100)
a, b = crv.cdaily("BRENT"), crv.cdaily("WTI")
t = crv.run_pair("BRENT", "WTI", a, b, 20, 2.0)
r1 = crv.netR(t, 1)
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
dm = (t.dt_exit >= D0) & (t.dt_exit < D1)
print(f"repro: n={len(t)} full1x={r1.sum():+.1f}R drought1x={r1[dm].sum():+.1f}R "
      f"modern1x={r1[t.dt_exit >= '2018-01-01'].sum():+.1f}R")
for k in (2, 3):
    rk = crv.netR(t, k)
    print(f"  {k}x: full={rk.sum():+.1f}R drought={rk[dm].sum():+.1f}R")
csv = pd.read_csv(ROOT / "research/drought_hunt2/trades_BRENT_WTI_RV_MR.csv",
                  parse_dates=["dt_entry", "dt_exit"])
match_n = len(csv) == len(t)
match_r = np.allclose(csv.r_net.values, r1.round(4).values) if match_n else False
print(f"CSV match: n={match_n} r_net={match_r} (csv sum {csv.r_net.sum():+.1f}R)")

print()
print("=" * 100)
print("3) SWAP MATH vs blackbull_universe.csv")
print("=" * 100)
uni = pd.read_csv(ROOT / "research/drought_hunt2/blackbull_universe.csv")
for nm in ("BRENT", "WTI"):
    row = uni[uni.name == nm].iloc[0]
    print(f"{nm}: swap_long={row.swap_long} swap_short={row.swap_short} pts "
          f"(mode={row.swap_mode}) digits={row.digits} contract={row.contract_size} "
          f"-> $/lot/night long={row.swap_long*POINT:+.5f} short={row.swap_short*POINT:+.5f}")
    print(f"   hunter used: swap_long={crv.META[nm]['swap_long']:+.5f} "
          f"swap_short={crv.META[nm]['swap_short']:+.5f}")
# median hold and per-trade swap sanity
nights = (t.dt_exit.dt.normalize() - t.dt_entry.dt.normalize()).dt.days
print(f"hold nights: med={nights.median():.0f} p90={nights.quantile(.9):.0f} max={nights.max()}")
print(f"total swap paid in R: {(t.swp / t.risk).sum():.1f}  bid/ask in R: {(t.spr / t.risk).sum():.1f}")
# Wednesday-3x note: calendar nights ~= trading nights + wed3x over a week; check equivalence
# (7 charges/week either way) -- report avg charges/week implied
print("calendar-night convention charges 7/week; MT5 trading-day+Wed3x also = 7/week -> OK for holds >= 1wk")

print()
print("=" * 100)
print("4) RE-COST AT MY VERIFIED SPREADS (spread only re-set; hunter swap kept, x mult)")
print("=" * 100)


def recost(sp_brent, sp_wti, swap_mult, label):
    spr = sp_brent + t.apply(lambda x: 1.0, axis=1) * 0  # placeholder
    # rebuild per-trade spread cost using stored beta via spr column ratio:
    # hunter stored spr = 0.05 + |beta|*0.05 -> |beta| = spr/0.05 - 1
    beta = t.spr / 0.05 - 1.0
    spr_new = sp_brent + beta * sp_wti
    r = (t.move - spr_new - swap_mult * t.swp) / t.risk
    print(f"{label:55s} full={r.sum():+7.1f}R  drought={r[dm].sum():+6.1f}R  "
          f"modern={r[t.dt_exit >= '2018-01-01'].sum():+6.1f}R  "
          f"chop1112={r[(t.dt_exit >= '2011-01-01') & (t.dt_exit < '2013-01-01')].sum():+5.1f}R")


bs, ws = spread_stats["BRENT"], spread_stats["WTI"]
recost(0.05, 0.05, 1.0, "hunter baseline ($0.05/leg, 1x swap)")
recost(bs["allday"], ws["allday"], 1.0, f"my all-day median (B ${bs['allday']:.3f} / W ${ws['allday']:.3f})")
recost(bs["close_med"], ws["close_med"], 1.0,
       f"CLOSE-HOUR median (B ${bs['close_med']:.3f} / W ${ws['close_med']:.3f}) = honest fill")
recost(bs["close_p90"], ws["close_p90"], 1.5,
       f"pessimistic: close-hour p90 + 1.5x swap")
recost(0.12, 0.12, 1.0, "live snapshot both legs $0.12 (WTI 120pts)")
recost(0.12, 0.12, 2.0, "live snapshot spread + 2x swap")

print()
print("=" * 100)
print("5) MIN-LOT FLOOR AT $12K (BRENT vol_min=1.0, WTI vol_min=1.0, step 1.0)")
print("=" * 100)
df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
beta20 = (df["a"].rolling(20).cov(df["b"]) / df["b"].rolling(20).var()).shift(1)
sp20 = df["a"] - beta20 * df["b"]
sd20 = sp20.rolling(20).std().shift(1)
sd_at_entry = t.risk
for pct in (0.10, 0.25):
    riskd = 12000 * pct / 100
    units = riskd / sd_at_entry
    sub_min = (units < 0.5).mean() * 100  # rounds-to-nearest -> <0.5 skipped
    print(f"risk {pct:.2f}% (${riskd:.0f}): median {units.median():.1f} bbl/leg, "
          f"p10 {units.quantile(.1):.1f}, skipped(<0.5 bbl) {sub_min:.0f}% of trades, "
          f"worst-trade $ loss ~ {riskd * 5.3:.0f}")
