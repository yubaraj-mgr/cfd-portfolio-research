"""
commodity_rv_hunt.py -- drought hunt 2, commodity RV family (new pairs for the proven RV recipe).
Pairs: BRENT-WTI, COPPER-XAUUSD. (PLATINUM-XAU: on-disk data starts 2021-11 -> cannot cover the
drought -> DATA-INSUFFICIENT, not tested.)

Honest recipe (see commodity_rv_FINDINGS.md, pre-registered):
- daily closes; rolling beta / mean / std all EXCLUDE the current bar (shift 1);
- market-on-close, shift=0 (exec_shift=1 is a documented lookahead trap);
- fade |z| >= entry, exit z-cross-0 / |z|>=3.5 / 40d timeout;
- costs: real per-leg bid/ask (SPREAD col, 2024+ median) + BlackBull swap per CALENDAR night
  (positive swaps clipped to 0 = overcharge), both stressed 1x/2x/3x.
ASCII-only output (cp1252 console).
"""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
CMD = ROOT / "research/diversifier/commodity_deep_data"
DUK = ROOT / "research/dukascopy/data"
OUT = ROOT / "research/drought_hunt2"

D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")   # drought
C0, C1 = pd.Timestamp("2011-01-01"), pd.Timestamp("2013-01-01")   # chop check
M0 = pd.Timestamp("2018-01-01")                                   # modern

# per-leg cost model (price units). spread = measured 2024+ median from the SPREAD col;
# swap = blackbull_universe.csv points * point, per lot=1 contract unit, per night;
# positive swap clipped to 0 (overcharge when uncertain).
META = {
    "BRENT":  dict(spread=0.050, swap_long=-9.87 * 0.001,    swap_short=-0.42 * 0.001),
    "WTI":    dict(spread=0.050, swap_long=-2.42 * 0.001,    swap_short=-4.78 * 0.001),
    "COPPER": dict(spread=0.0040, swap_long=-299.74 * 0.0001, swap_short=-78.08 * 0.0001),
    "XAUUSD": dict(spread=0.20,  swap_long=-63.88 * 0.01,    swap_short=0.0),  # +24.68 clipped
}


def cdaily(name):
    df = pd.read_csv(CMD / f"{name}_Daily.csv")
    df["dt"] = pd.to_datetime(df["DATE"] + " " + df["TIME"], format="%Y.%m.%d %H:%M:%S")
    return df.set_index("dt")["CLOSE"].astype(float).sort_index()


def gdaily():
    df = pd.read_csv(DUK / "XAUUSD.a_Daily.csv")
    df["dt"] = pd.to_datetime(df["DATE"] + " " + df["TIME"], format="%Y.%m.%d %H:%M:%S")
    return df.set_index("dt")["CLOSE"].astype(float).sort_index()


def night_cost(sa, sb, side, beta):
    """$ cost per calendar night for 1 unit A vs beta units B (>=0). side=+1: long A short B."""
    ua = side                     # units of A (sign)
    ub = -side * beta             # units of B (sign)
    ca = -(META[sa]["swap_long"] if ua > 0 else META[sa]["swap_short"]) * abs(1.0)
    cb = -(META[sb]["swap_long"] if ub > 0 else META[sb]["swap_short"]) * abs(beta)
    return max(ca, 0.0) + max(cb, 0.0)


def run_pair(sa, sb, a, b, win, entry, zstop=3.5, hold=40):
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    beta = (df["a"].rolling(win).cov(df["b"]) / df["b"].rolling(win).var()).shift(1)
    sp = df["a"] - beta * df["b"]
    mu = sp.rolling(win).mean().shift(1)
    sd = sp.rolling(win).std().shift(1)
    z = (sp - mu) / sd
    idx = df.index
    trades = []
    pos = None
    for i in range(win + 2, len(df)):
        zi = z.iloc[i]
        if not np.isfinite(zi):
            continue
        if pos is None:
            if zi >= entry:
                pos = (-1, i, sp.iloc[i], sd.iloc[i], beta.iloc[i])
            elif zi <= -entry:
                pos = (+1, i, sp.iloc[i], sd.iloc[i], beta.iloc[i])
        else:
            side, ei, sp0, sd0, b0 = pos
            held = i - ei
            if (side == 1 and zi >= 0) or (side == -1 and zi <= 0) or abs(zi) >= zstop or held >= hold:
                move = (sp.iloc[i] - sp0) * side
                nights = max((idx[i].normalize() - idx[ei].normalize()).days, 0)
                spr_cost = META[sa]["spread"] + abs(b0) * META[sb]["spread"]
                swp_cost = night_cost(sa, sb, side, abs(b0)) * nights
                risk = max(sd0, 1e-9)
                trades.append(dict(dt_entry=idx[ei], dt_exit=idx[i], side=side,
                                   move=move, risk=risk, spr=spr_cost, swp=swp_cost))
                pos = None
    return pd.DataFrame(trades)


def netR(t, k):
    return (t["move"] - k * (t["spr"] + t["swp"])) / t["risk"]


def block_str(t, r):
    lo, hi = t.dt_exit.min(), t.dt_exit.max()
    edges = pd.date_range(lo, hi, periods=4)
    outs = []
    for j in range(3):
        m = (t.dt_exit >= edges[j]) & (t.dt_exit <= edges[j + 1])
        outs.append(f"B{j+1} {edges[j].year}-{edges[j+1].year}: {r[m].sum():+.1f}R (n={int(m.sum())})")
    return " | ".join(outs), [float(r[(t.dt_exit >= edges[j]) & (t.dt_exit <= edges[j+1])].sum()) for j in range(3)]


def main():
    book = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv",
                       parse_dates=["exit_dt"])
    bm = book.set_index("exit_dt")["r_net"].resample("ME").sum()

    pairs = [("BRENT", "WTI", cdaily("BRENT"), cdaily("WTI")),
             ("COPPER", "XAUUSD", cdaily("COPPER"), gdaily())]

    rows = []
    trades_cache = {}
    for sa, sb, a, b in pairs:
        for win in (20, 40, 60):
            for entry in (2.0, 2.5, 3.0):
                t = run_pair(sa, sb, a, b, win, entry)
                key = (sa, sb, win, entry)
                trades_cache[key] = t
                if len(t) < 10:
                    rows.append(dict(pair=f"{sa}-{sb}", win=win, entry=entry, n=len(t)))
                    continue
                r1, r2, r3 = netR(t, 1), netR(t, 2), netR(t, 3)
                dr = r1[(t.dt_exit >= D0) & (t.dt_exit < D1)]
                dr2 = r2[(t.dt_exit >= D0) & (t.dt_exit < D1)]
                ch = r1[(t.dt_exit >= C0) & (t.dt_exit < C1)]
                mo = r1[t.dt_exit >= M0]
                mr = pd.Series(r1.values, index=t.dt_exit).resample("ME").sum()
                j = pd.concat([bm.rename("x"), mr.rename("y")], axis=1).dropna()
                corr = float(j["x"].corr(j["y"])) if len(j) > 6 else np.nan
                bs, bvals = block_str(t, r1)
                Ls = float(r1[t.side == 1].sum()); Ss = float(r1[t.side == -1].sum())
                swp_share = float((t.swp / t.risk).sum())
                rows.append(dict(pair=f"{sa}-{sb}", win=win, entry=entry, n=len(t),
                                 win_pct=round(float((r1 > 0).mean() * 100), 1),
                                 full=round(float(r1.sum()), 1),
                                 full2x=round(float(r2.sum()), 1), full3x=round(float(r3.sum()), 1),
                                 drought=round(float(dr.sum()), 1), drought2x=round(float(dr2.sum()), 1),
                                 nD=len(dr), chop1112=round(float(ch.sum()), 1),
                                 modern=round(float(mo.sum()), 1), corr=round(corr, 2),
                                 longR=round(Ls, 1), shortR=round(Ss, 1),
                                 swapR_paid=round(swp_share, 1), blocks=bs,
                                 minblock=round(min(bvals), 1)))
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "commodity_rv_results.csv", index=False)
    pd.set_option("display.width", 250)
    cols = ["pair", "win", "entry", "n", "win_pct", "full", "full2x", "full3x",
            "drought", "drought2x", "chop1112", "modern", "corr", "longR", "shortR",
            "swapR_paid", "minblock"]
    print("=" * 150)
    print("COMMODITY RV HUNT -- honest recipe (stats exclude current bar), real spread + BB swap, 1x/2x/3x")
    print("=" * 150)
    print(res[cols].to_string(index=False))
    print()
    for _, r in res.dropna(subset=["full"]).iterrows():
        if r.n >= 30 and r.drought > 0 and r.drought2x > -2 and r.modern > -2 and r.full > 0 and r.full2x > 0:
            print(f"GATE-CANDIDATE: {r.pair} win={r.win} z>={r.entry}  blocks: {r.blocks}")

    # save trade lists for any candidate for downstream inspection
    for key, t in trades_cache.items():
        sa, sb, win, entry = key
        if len(t) < 30:
            continue
        r1 = netR(t, 1)
        o = pd.DataFrame(dict(dt_entry=t.dt_entry, dt_exit=t.dt_exit,
                              symbol=f"{sa}-{sb}",
                              side=np.where(t.side == 1, "long_spread", "short_spread"),
                              r_net=r1.round(4)))
        o.to_csv(OUT / f"_scan_trades_{sa}_{sb}_w{win}_z{entry}.csv", index=False)


if __name__ == "__main__":
    main()
