"""Intl index momentum hunt (JPN225/GER40/HK50/UK100) — pre-registered configs only.
Engine: fast_sim (honest: entry-bar exits, gap fills at open, SL-first).
Costs: BB real spread (constant price units, pessimistic) + swap mode-5 annual pct
(7/5 night overcharge), today's rates back-applied. See INTL_INDEX_MOMENTUM_FINDINGS.md."""
import pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research" / "dukascopy"))
from drought_hunt_helpers import fast_sim  # noqa: E402

WEB = ROOT / "research" / "drought_hunt2" / "web_data"
BB = ROOT / "data" / "mt5_broker_blackbull"
OUT = ROOT / "research" / "drought_hunt2"

# BB facts (from pull_intl_indices.py run log + blackbull_universe.csv)
# spread_px filled at runtime from BB H1 pulls (median SPREAD pts * point size)
SPEC = {
    "JPN225": dict(point=1.0,  swap_long_pct=-3.48, contract=100.0, vmin=0.1,  curr="JPY"),
    "GER40":  dict(point=0.1,  swap_long_pct=-4.68, contract=1.0,   vmin=0.1,  curr="EUR"),
    "HK50":   dict(point=0.1,  swap_long_pct=-5.44, contract=1.0,   vmin=0.01, curr="HKD"),
    "UK100":  dict(point=0.1,  swap_long_pct=-6.23, contract=1.0,   vmin=0.1,  curr="GBP"),
}
SESSION_GMT = {"JPN225": (0, 7), "HK50": (1, 9), "GER40": (7, 17), "UK100": (7, 17)}


def indi(df):
    pc = df["close"].shift(1)
    df["tr"] = pd.concat([(df.high - df.low).abs(), (df.high - pc).abs(),
                          (df.low - pc).abs()], axis=1).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    df["ema20"] = df["close"].ewm(span=20, adjust=False, min_periods=20).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    df["ema200"] = df["close"].ewm(span=200, adjust=False, min_periods=200).mean()
    df["don_hi55"] = df["high"].rolling(55).max().shift(1)
    return df


def load_web_d1(sym):
    df = pd.read_csv(WEB / f"{sym}_D1_web.csv", parse_dates=["dt"])
    return indi(df.sort_values("dt").reset_index(drop=True))


def load_bb(sym, tag):
    f = BB / f"{sym}_{tag}.csv"
    if not f.exists():
        return None
    df = pd.read_csv(f, parse_dates=["dt"])
    return indi(df.sort_values("dt").reset_index(drop=True))


def bb_median_spread_px(sym):
    f = BB / f"{sym}_H1.csv"
    if not f.exists():
        return None
    df = pd.read_csv(f)
    s = pd.to_numeric(df["spread"], errors="coerce")
    s = s[s > 0]
    if len(s) == 0:
        return None
    return float(s.median()) * SPEC[sym]["point"]


def cost_trades(trades, sym, spread_px, spread_mult=1.0):
    """Return DataFrame with r_net = r_gross - spread_cost - swap_cost."""
    if not trades:
        return pd.DataFrame()
    t = pd.DataFrame(trades)
    t["entry_dt"] = pd.to_datetime(t["entry_dt"])
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    t["spread_r"] = spread_mult * spread_px / t["stop_dist"]
    nights = (t["exit_dt"].dt.normalize() - t["entry_dt"].dt.normalize()).dt.days.clip(lower=0)
    rate = abs(SPEC[sym]["swap_long_pct"]) / 100.0 / 360.0
    t["swap_r"] = nights * (7.0 / 5.0) * rate * t["entry_px"] / t["stop_dist"]
    t["r_net"] = t["r"] - t["spread_r"] - t["swap_r"]
    return t


def gates(t, label, book_monthly=None):
    """Return dict of gate stats for a costed trade frame (r_net at 1x)."""
    if len(t) == 0:
        return dict(label=label, n=0)
    y = t["exit_dt"].dt.year
    d = dict(label=label, n=len(t),
             full=t["r_net"].sum(), win=float((t["r_net"] > 0).mean()),
             drought=t.loc[(y >= 2013) & (y <= 2017), "r_net"].sum(),
             chop1112=t.loc[(y >= 2011) & (y <= 2012), "r_net"].sum(),
             modern=t.loc[y >= 2018, "r_net"].sum(),
             b1=t.loc[y <= 2008, "r_net"].sum(),
             b2=t.loc[(y >= 2009) & (y <= 2017), "r_net"].sum(),
             b3=t.loc[y >= 2018, "r_net"].sum())
    if book_monthly is not None:
        m = t.set_index("exit_dt")["r_net"].resample("ME").sum()
        j = pd.concat([m, book_monthly], axis=1, join="inner").dropna()
        d["corr"] = float(j.iloc[:, 0].corr(j.iloc[:, 1])) if len(j) > 12 else np.nan
    return d


def run_d1_recipe(df, sym, recipe, spread_px, spread_mult=1.0):
    o, h, l, c = df["open"].values, df["high"].values, df["low"].values, df["close"].values
    atr, dt = df["atr14"].values, df["dt"].values
    if recipe.startswith("DON55"):
        sig = (df["close"] > df["don_hi55"]).values
        k, rr = 2.0, float(recipe.split("_RR")[1])
        mod = f"{sym}_Don55L_RR{rr:g}"
    elif recipe.startswith("EMA50REC"):
        sig = ((df["close"] > df["ema200"]) & (df["low"] <= df["ema50"]) &
               (df["close"] > df["ema50"]) & (df["close"] > df["open"])).values
        k, rr = 1.5, float(recipe.split("_RR")[1])
        mod = f"{sym}_E50Rec_RR{rr:g}"
    else:
        raise ValueError(recipe)
    tr = fast_sim(o, h, l, c, atr, sig, dt, +1, k, rr, 0, sym, mod)
    return cost_trades(tr, sym, spread_px, spread_mult)


def run_h1_recipe(h1, d1, sym, spread_px, spread_mult=1.0):
    """R3: H1 EMA20 reclaim, D1 EMA50 bull gate, home-session hours, k=1.25, RR=6."""
    d = d1[["dt", "close", "ema50"]].copy()
    d["avail"] = d["dt"] + pd.Timedelta(days=1)  # closed D1 bar available next day
    d = d.rename(columns={"close": "d1_close", "ema50": "d1_ema50"})
    h = h1.copy()
    h = pd.merge_asof(h.sort_values("dt"), d[["avail", "d1_close", "d1_ema50"]].sort_values("avail"),
                      left_on="dt", right_on="avail", direction="backward")
    lo, hi = SESSION_GMT[sym]
    bull = (h["d1_close"] > h["d1_ema50"])
    reclaim = (h["low"] <= h["ema20"]) & (h["close"] > h["ema20"]) & (h["close"] > h["open"])
    sig = (bull & reclaim & h["dt"].dt.hour.between(lo, hi)).values
    tr = fast_sim(h["open"].values, h["high"].values, h["low"].values, h["close"].values,
                  h["atr14"].values, sig, h["dt"].values, +1, 1.25, 6.0, 0,
                  sym, f"{sym}_E20RecH1")
    return cost_trades(tr, sym, spread_px, spread_mult)


def main():
    book = pd.read_csv(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv",
                       parse_dates=["exit_dt"])
    book_monthly = book.set_index("exit_dt")["r_net"].resample("ME").sum().rename("book")

    print("=== spread (BB real, price units) ===")
    spreads = {}
    for sym in SPEC:
        sp = bb_median_spread_px(sym)
        spreads[sym] = sp
        print(f"  {sym}: {sp}")

    rows = []
    print("\n=== D1 recipes on deep web data (2000-2026) ===")
    for sym in SPEC:
        df = load_web_d1(sym)
        sp = spreads[sym]
        if sp is None:
            print(f"  {sym}: NO BB SPREAD — skipping (cannot cost honestly)")
            continue
        for recipe in ["DON55_RR2", "DON55_RR3", "EMA50REC_RR3", "EMA50REC_RR6"]:
            for mult, tag in [(1.0, "1x"), (2.0, "2x"), (3.0, "3x")]:
                t = run_d1_recipe(df, sym, recipe, sp, mult)
                g = gates(t, f"{sym} {recipe} @{tag}", book_monthly if mult == 1.0 else None)
                g["sym"], g["recipe"], g["mult"] = sym, recipe, tag
                rows.append(g)
                if mult == 1.0:
                    t.to_csv(OUT / "tmp" / f"{sym}_{recipe}_1x.csv", index=False)

    print("\n=== R3 H1 recipe on BB data (window as available) ===")
    for sym in SPEC:
        h1, d1 = load_bb(sym, "H1"), load_bb(sym, "Daily")
        sp = spreads[sym]
        if h1 is None or d1 is None or sp is None:
            print(f"  {sym}: BB H1/D1 missing — R3 untestable")
            continue
        print(f"  {sym}: H1 {h1['dt'].iloc[0]} -> {h1['dt'].iloc[-1]} ({len(h1)} bars)")
        for mult, tag in [(1.0, "1x"), (2.0, "2x"), (3.0, "3x")]:
            t = run_h1_recipe(h1, d1, sym, sp, mult)
            g = gates(t, f"{sym} H1_E20REC @{tag}", book_monthly if mult == 1.0 else None)
            g["sym"], g["recipe"], g["mult"] = sym, "H1_E20REC_RR6", tag
            rows.append(g)
            if mult == 1.0:
                t.to_csv(OUT / "tmp" / f"{sym}_H1_E20REC_1x.csv", index=False)

    res = pd.DataFrame(rows)
    res.to_csv(OUT / "tmp" / "intl_index_results.csv", index=False)
    cols = ["label", "n", "full", "win", "chop1112", "drought", "modern", "b1", "b2", "b3", "corr"]
    with pd.option_context("display.width", 250, "display.max_rows", 500):
        print(res[[c for c in cols if c in res.columns]].round(2).to_string(index=False))


if __name__ == "__main__":
    (OUT / "tmp").mkdir(exist_ok=True)
    main()
