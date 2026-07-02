"""Macro-trend hunter: data fetch. READ-ONLY MT5 attach + web pulls. ASCII only."""
import pathlib, sys, time
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
BB = ROOT / "data" / "mt5_broker_blackbull"
HERE = ROOT / "research" / "drought_hunt2"
BB.mkdir(exist_ok=True)


def pull_bb_usdx():
    import MetaTrader5 as mt5
    from datetime import datetime
    if not mt5.initialize():
        print("mt5 init FAILED:", mt5.last_error()); return
    try:
        info = mt5.account_info()
        print("attached:", info.login, info.server)
        assert "Demo" in info.server, "not demo -> abort"
        ok = mt5.symbol_select("USDX", True)
        print("symbol_select USDX:", ok)
        si = mt5.symbol_info("USDX")
        print("USDX digits", si.digits, "point", si.point, "contract", si.trade_contract_size,
              "vmin", si.volume_min, "vstep", si.volume_step,
              "swapL", si.swap_long, "swapS", si.swap_short, "spread_now", si.spread)
        for tf, name in [(mt5.TIMEFRAME_H1, "H1"), (mt5.TIMEFRAME_D1, "Daily")]:
            r = mt5.copy_rates_range("USDX", tf, datetime(2005, 1, 1), datetime(2026, 7, 3))
            if r is None or len(r) == 0:
                print(name, "EMPTY", mt5.last_error()); continue
            df = pd.DataFrame(r)
            df["dt"] = pd.to_datetime(df["time"], unit="s")
            out = BB / f"USDX_{name}.csv"
            df.to_csv(out, index=False)
            print(name, len(df), "bars", df.dt.iloc[0], "->", df.dt.iloc[-1],
                  "median_spread_pts", df["spread"].median())
    finally:
        mt5.shutdown()


def pull_stooq(sym, out_name):
    import urllib.request
    url = f"https://stooq.com/q/d/l/?s={sym}&i=d"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=30).read().decode()
        if raw.strip().lower().startswith("date"):
            (HERE / out_name).write_text(raw)
            n = raw.count("\n")
            print("stooq", sym, "->", out_name, n, "rows, first:", raw.split("\n")[1][:40],
                  "last:", raw.strip().split("\n")[-1][:40])
        else:
            print("stooq", sym, "BAD:", raw[:80])
    except Exception as e:
        print("stooq", sym, "ERR", e)
    time.sleep(2)


def pull_yf(ticker, out_name):
    import yfinance as yf
    try:
        df = yf.download(ticker, start="1990-01-01", auto_adjust=False, progress=False)
        if df is None or len(df) == 0:
            print("yf", ticker, "EMPTY"); return
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [c[0] for c in df.columns]
        df = df.reset_index()
        df.to_csv(HERE / out_name, index=False)
        print("yf", ticker, "->", out_name, len(df), "rows", df.Date.iloc[0], "->", df.Date.iloc[-1])
    except Exception as e:
        print("yf", ticker, "ERR", e)
    time.sleep(2)


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "bb"):
        pull_bb_usdx()
    if which in ("all", "web"):
        pull_stooq("usdidx", "web_usdidx_stooq.csv")
        pull_stooq("dx.f", "web_dxf_stooq.csv")
        pull_stooq("zn.f", "web_znf_stooq.csv")
        pull_yf("DX-Y.NYB", "web_dxy_yf.csv")
        pull_yf("ZN=F", "web_zn_yf.csv")
    print("done")
