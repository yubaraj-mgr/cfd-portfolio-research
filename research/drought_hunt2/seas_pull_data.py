"""Data pulls for the commodity-seasonality hunt (read-only MT5 attach + yfinance).
Caches: BB pulls -> data/mt5_broker_blackbull/, web pulls -> research/drought_hunt2/webdata/.
ASCII-only prints."""
import pathlib, sys, time
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
BBDIR = ROOT / "data" / "mt5_broker_blackbull"
WEBDIR = ROOT / "research" / "drought_hunt2" / "webdata"
WEBDIR.mkdir(exist_ok=True)

BB_SYMS = ["NATGAS", "HeatingOil", "Sugar", "Wheat", "Corn"]
YF_SYMS = {"NG=F": "NG", "HO=F": "HO", "ZW=F": "ZW", "ZC=F": "ZC", "SB=F": "SB"}


def pull_bb():
    import MetaTrader5 as mt5
    from datetime import datetime
    if not mt5.initialize():
        print("MT5 attach failed:", mt5.last_error()); return
    for s in BB_SYMS:
        ok = mt5.symbol_select(s, True)
        info = mt5.symbol_info(s)
        if info is None:
            print(s, "-> NO SYMBOL"); continue
        print(f"{s}: sel={ok} digits={info.digits} contract={info.trade_contract_size} "
              f"volmin={info.volume_min} volstep={info.volume_step} "
              f"bid={info.bid} ask={info.ask} swapL={info.swap_long} swapS={info.swap_short} "
              f"point={info.point}")
        rates = mt5.copy_rates_range(s, mt5.TIMEFRAME_D1, datetime(2005, 1, 1), datetime(2026, 7, 2))
        if rates is None or len(rates) == 0:
            print("  no D1 history"); continue
        df = pd.DataFrame(rates)
        df["dt"] = pd.to_datetime(df["time"], unit="s")
        out = BBDIR / f"{s}_D1_seas.csv"
        df.to_csv(out, index=False)
        print(f"  D1 bars={len(df)} span={df.dt.iloc[0].date()} .. {df.dt.iloc[-1].date()} -> {out.name}")
        # median live-ish spread from recent H1
        r2 = mt5.copy_rates_range(s, mt5.TIMEFRAME_H1, datetime(2025, 1, 1), datetime(2026, 7, 2))
        if r2 is not None and len(r2):
            h = pd.DataFrame(r2)
            sp = h.loc[h["spread"] > 0, "spread"]
            if len(sp):
                print(f"  H1 spread pts: median={sp.median():.0f} p75={sp.quantile(.75):.0f} (point={info.point})")
    mt5.shutdown()


def pull_yf():
    import yfinance as yf
    for tick, name in YF_SYMS.items():
        out = WEBDIR / f"{name}_yf_daily.csv"
        if out.exists():
            print(name, "cached"); continue
        df = yf.download(tick, start="1990-01-01", auto_adjust=False, progress=False)
        if df is None or len(df) == 0:
            print(name, "-> EMPTY"); continue
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [c[0] for c in df.columns]
        df = df.reset_index()
        df.to_csv(out, index=False)
        print(f"{name}: {len(df)} rows {df['Date'].iloc[0]} .. {df['Date'].iloc[-1]}")
        time.sleep(2)


if __name__ == "__main__":
    pull_bb()
    pull_yf()
