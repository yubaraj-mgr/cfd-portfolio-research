"""Commodity seasonality hunt — honest engine per CAGE.md.
Pre-registered windows only (see commodity_seasonality_FINDINGS.md). Daily bars.
Entry: OPEN of first trading day on/after window start (calendar-deterministic, no lookahead).
Exit: OPEN of first trading day on/after window end, or 4xATR20 disaster stop (gap-filled at
open, entry-bar checked). R = stop distance. Costs: real BB spread (1x/2x/3x stress), BB swap
(negative charged per calendar night, positive credited ZERO), no commission (non-.f CFDs, noted).
ASCII-only prints."""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEEP = ROOT / "research" / "diversifier" / "commodity_deep_data"
WEB = ROOT / "research" / "drought_hunt2" / "webdata"
OUT = ROOT / "research" / "drought_hunt2"

# BB specs verified live 2026-07-02 (seas_pull_data.py output)
# spread_px = median H1 spread pts * point ; swap_px_night = charged-only (negative side of trade)
SPECS = {
    #            spread_px, swapL_pts, swapS_pts, point, contract
    "NATGAS":  dict(spread=0.010, swapL=0.41, swapS=-1.28, point=0.001, contract=10000.0),
    "HeatingOil": dict(spread=0.0047, swapL=29.25, swapS=-33.83, point=0.0001, contract=1.0),
    "Sugar":   dict(spread=0.33, swapL=-0.38, swapS=0.24, point=0.01, contract=100.0),
    "Wheat":   dict(spread=0.75, swapL=-17.59, swapS=12.04, point=0.01, contract=100.0),
    "Corn":    dict(spread=0.85, swapL=-19.82, swapS=15.51, point=0.01, contract=100.0),
}

K_STOP = 4.0  # 4 x ATR20 disaster stop (pre-registered)


def load_disk_daily(name):
    df = pd.read_csv(DEEP / f"{name}_Daily.csv")
    df.columns = [c.lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"], format="%Y.%m.%d")
    return prep(df[["dt", "open", "high", "low", "close"]].copy())


def load_web_daily(name):
    df = pd.read_csv(WEB / f"{name}_yf_daily.csv")
    df.columns = [c.lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"])
    df = df.rename(columns={"open": "open", "high": "high", "low": "low", "close": "close"})
    df = df[["dt", "open", "high", "low", "close"]].dropna()
    df = df[(df[["open", "high", "low", "close"]] > 0).all(axis=1)]
    return prep(df)


def prep(df):
    df = df.sort_values("dt").reset_index(drop=True)
    pc = df["close"].shift(1)
    tr = pd.concat([(df.high - df.low), (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    df["atr20"] = tr.rolling(20, min_periods=20).mean().shift(1)  # as of PRIOR close (no lookahead)
    return df


def window_trades(df, side, m0, d0, m1, d1, spec, spread_mult=1.0, y_min=None, y_max=None):
    """One trade per year: enter open of first day >= (m0,d0), exit open of first day >= (m1,d1)
    (next year if window wraps year-end). Disaster stop K_STOP*atr20, gap-filled, entry-bar checked."""
    dts = df["dt"].values
    o, h, l, c, atr = (df[x].values for x in ["open", "high", "low", "close", "atr20"])
    dser = pd.Series(np.arange(len(df)), index=df["dt"])
    years = sorted(set(df["dt"].dt.year))
    trades = []
    wraps = (m1, d1) < (m0, d0)
    for y in years:
        if y_min and y < y_min or y_max and y > y_max:
            continue
        t0 = pd.Timestamp(y, m0, d0)
        t1 = pd.Timestamp(y + (1 if wraps else 0), m1, d1)
        i0 = dser.index.searchsorted(t0)
        i1 = dser.index.searchsorted(t1)
        if i0 >= len(df) or i1 >= len(df) or i1 <= i0:
            continue
        if np.isnan(atr[i0]) or atr[i0] <= 0:
            continue
        # require reasonable coverage of the window (data gaps)
        if (df["dt"].iloc[i0] - t0).days > 10 or (df["dt"].iloc[i1] - t1).days > 10:
            continue
        epx = float(o[i0])
        sd = K_STOP * float(atr[i0])
        sl = epx - side * sd
        exit_i, expx, reason = None, None, None
        for i in range(i0, i1 + 1):
            gap = (o[i] <= sl) if side == 1 else (o[i] >= sl)
            hit = (l[i] <= sl) if side == 1 else (h[i] >= sl)
            if gap:
                exit_i, expx, reason = i, float(o[i]), "SL_GAP"; break
            if hit:
                exit_i, expx, reason = i, sl, "SL"; break
            if i == i1:
                exit_i, expx, reason = i, float(o[i]), "TIME"
        r_gross = (expx - epx) / sd * side
        nights = (pd.Timestamp(dts[exit_i]) - pd.Timestamp(dts[i0])).days  # calendar nights
        swap_pts = spec["swapL"] if side == 1 else spec["swapS"]
        swap_px_night = max(0.0, -swap_pts) * spec["point"]  # charge negative only, credit=0
        swap_r = swap_px_night * nights / sd
        spread_r = spec["spread"] * spread_mult / sd
        trades.append(dict(year=y, dt_entry=pd.Timestamp(dts[i0]), dt_exit=pd.Timestamp(dts[exit_i]),
                           entry_px=epx, exit_px=expx, stop=sd, reason=reason, nights=nights,
                           r_gross=r_gross, spread_r=spread_r, swap_r=swap_r,
                           r_net=r_gross - spread_r - swap_r))
    return pd.DataFrame(trades)


def summarize(tag, tr):
    if len(tr) == 0:
        print(f"{tag}: NO TRADES"); return
    def seg(mask, name):
        s = tr[mask]
        if len(s) == 0:
            return f"{name}: n=0"
        return f"{name}: n={len(s)} netR={s.r_net.sum():+.2f} avg={s.r_net.mean():+.3f}"
    y = tr["year"]
    print(f"{tag}: n={len(tr)} netR={tr.r_net.sum():+.2f} avgR={tr.r_net.mean():+.3f} "
          f"win%={100*(tr.r_net>0).mean():.0f} grossR={tr.r_gross.sum():+.2f} "
          f"costR={-(tr.spread_r.sum()+tr.swap_r.sum()):.2f}")
    print("   " + " | ".join([
        seg((y >= 2013) & (y <= 2017), "DROUGHT 13-17"),
        seg((y >= 2011) & (y <= 2012), "chop 11-12"),
        seg(y >= 2018, "MODERN 18-26"),
        seg(y <= 2008, "00-08"),
        seg((y >= 2009) & (y <= 2017), "09-17"),
    ]))
    print("   yearly: " + " ".join(f"{int(a)}:{b:+.2f}" for a, b in zip(tr.year, tr.r_net)))


CANDS = [
    # name, spec, side, window, sources [(label, loader)]
    ("S1_NG_winter_long", "NATGAS", +1, (9, 1, 11, 30)),
    ("S2_NG_spring_short", "NATGAS", -1, (2, 1, 3, 31)),
    ("S3_HO_winter_long", "HeatingOil", +1, (9, 1, 11, 30)),
    ("S4_SB_interharvest_long", "Sugar", +1, (12, 1, 2, 28)),
    ("S5_ZW_harvest_short", "Wheat", -1, (5, 1, 6, 30)),
    ("S6_ZC_postpoll_short", "Corn", -1, (7, 1, 9, 30)),
]
WEBSRC = {"NATGAS": "NG", "HeatingOil": "HO", "Sugar": "SB", "Wheat": "ZW", "Corn": "ZC"}


def main():
    disk_ng = load_disk_daily("NATGAS")
    web = {k: load_web_daily(v) for k, v in WEBSRC.items()}
    for name, sym, side, (m0, d0, m1, d1) in CANDS:
        spec = SPECS[sym]
        print("=" * 100)
        print(f"### {name}  side={'L' if side==1 else 'S'} window {m0}/{d0} -> {m1}/{d1}  "
              f"spread={spec['spread']} swap_chg={'L' if side==1 else 'S'}")
        for sm in (1.0, 2.0, 3.0):
            tr = window_trades(web[sym], side, m0, d0, m1, d1, spec, sm)
            summarize(f"WEB {WEBSRC[sym]} 2000-26 cost x{sm:.0f}", tr)
            if sm == 1.0:
                tr.to_csv(OUT / f"_raw_{name}_web.csv", index=False)
        if sym == "NATGAS":
            for sm in (1.0, 2.0):
                tr = window_trades(disk_ng, side, m0, d0, m1, d1, spec, sm)
                summarize(f"DISK NATGAS CFD 2012-26 cost x{sm:.0f}", tr)
                if sm == 1.0:
                    tr.to_csv(OUT / f"_raw_{name}_disk.csv", index=False)
        # pre-registered robustness shifts (report-only): -2wk and +2wk on entry+exit
        for lab, sh in (("shift-2wk", -14), ("shift+2wk", +14)):
            s0 = pd.Timestamp(2001, m0, d0) + pd.Timedelta(days=sh)
            s1 = pd.Timestamp(2001, m1, d1) + pd.Timedelta(days=sh)
            tr = window_trades(web[sym], side, s0.month, s0.day, s1.month, s1.day, spec, 1.0)
            summarize(f"ROBUST {lab} (web, x1)", tr)


if __name__ == "__main__":
    main()
