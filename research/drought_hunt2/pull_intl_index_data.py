"""Pull data for the international index RV hunt (read-only).
1) BlackBull MT5: H1 for GER40, FRA40, UK100, JPN225, SPX500, US500 -> data/mt5_broker_blackbull/
2) stooq D1 deep: ^dax ^cac ^ukx ^nkx ^spx + FX -> data/mt5_broker_blackbull/stooq_*.csv (cache dir)
Read-only MT5: initialize(attach) + symbol_select + copy_rates_range ONLY.
"""
import sys, time, pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "mt5_broker_blackbull"
OUT.mkdir(exist_ok=True)

# ---------- 1) BlackBull pulls ----------
def pull_bb():
    import MetaTrader5 as mt5
    from datetime import datetime
    if not mt5.initialize():
        print("MT5 initialize FAILED:", mt5.last_error()); return
    acc = mt5.account_info()
    print("attached:", acc.server if acc else "?", acc.login if acc else "?")
    syms = ["GER40", "FRA40", "UK100", "JPN225", "SPX500", "US500"]
    for s in syms:
        ok = mt5.symbol_select(s, True)
        info = mt5.symbol_info(s)
        if not ok or info is None:
            print(s, "-> not available"); continue
        rates = mt5.copy_rates_range(s, mt5.TIMEFRAME_H1, datetime(2005, 1, 1), datetime(2026, 12, 31))
        if rates is None or len(rates) == 0:
            print(s, "-> no rates", mt5.last_error()); continue
        df = pd.DataFrame(rates)
        df["dt"] = pd.to_datetime(df["time"], unit="s")
        df = df[["dt", "open", "high", "low", "close", "tick_volume", "spread"]]
        f = OUT / f"{s}_H1_bb.csv"
        df.to_csv(f, index=False)
        print(f"{s}: {len(df)} H1 bars  {df.dt.min()} -> {df.dt.max()}  med_spread_pts={df.spread.median():.0f} "
              f"point={info.point} contract={info.trade_contract_size} ccy={info.currency_profit} "
              f"swapL={info.swap_long} swapS={info.swap_short} mode={info.swap_mode} minlot={info.volume_min}")
    mt5.shutdown()

# ---------- 2) stooq pulls ----------
def pull_stooq():
    import urllib.request
    m = {"dax": "^dax", "cac": "^cac", "ukx": "^ukx", "nkx": "^nkx", "spx": "^spx",
         "eurusd": "eurusd", "gbpusd": "gbpusd", "usdjpy": "usdjpy"}
    for name, code in m.items():
        f = OUT / f"stooq_{name}_D1.csv"
        if f.exists() and f.stat().st_size > 10000:
            print("cached:", f.name); continue
        url = f"https://stooq.com/q/d/l/?s={code.replace('^', '%5E')}&i=d"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=30).read().decode()
            if not data.startswith("Date"):
                print(name, "-> bad response:", data[:80]); continue
            f.write_text(data)
            df = pd.read_csv(f)
            print(f"{name}: {len(df)} rows {df.Date.min()} -> {df.Date.max()}")
        except Exception as e:
            print(name, "-> FAILED:", e)
        time.sleep(2.0)

if __name__ == "__main__":
    if "bb" in sys.argv: pull_bb()
    if "stooq" in sys.argv: pull_stooq()
