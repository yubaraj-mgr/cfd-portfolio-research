"""
dump_broker_swap.py — the carry COST GATE. Reads the broker's REAL swap_long/swap_short
for the carry pairs and converts to an annualized % of notional, so we can compare to the
interbank rate differential the carry_sleeve_hunt used (which OVERSTATES real carry).

Run with MT5 RUNNING + logged into the LIVE broker (IC Markets — that's where carry would trade):
    PYTHONUTF8=1 python research/diversifier/dump_broker_swap.py

Writes research/diversifier/broker_swap.csv (annualized carry % per pair, per side).
"""
import sys, pathlib
import pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from src.execution.logging_setup import setup_logging
from src.execution.mt5_client import MT5Client

# carry pairs — try IC ".a" first, then plain (Dukascopy) as fallback
PAIRS = ["AUDJPY.a", "GBPJPY.a", "USDCHF.a", "USDJPY.a", "EURUSD.a",
         "AUDJPY", "GBPJPY", "USDCHF", "USDJPY", "EURUSD"]
# interbank differential the hunt used (current, %): base_rate - quote_rate
INTERBANK = {"AUDJPY": 4.43 - 1.24, "GBPJPY": 3.71 - 1.24, "USDCHF": 3.72 - (-0.04),
             "USDJPY": 3.72 - 1.24, "EURUSD": 2.03 - 3.72}


def main():
    logger, _ = setup_logging("dump_broker_swap")
    c = MT5Client(logger); acct = c.connect()
    print(f"connected: {acct.server} ({acct.company})  login={acct.login}\n")
    mt5 = c.mt5
    rows = []
    print(f"{'symbol':10}{'swap_long':>10}{'swap_short':>11}{'mode':>5}{'price':>10}"
          f"{'annL%':>8}{'annS%':>8}{'interbank%':>11}{'broker/ibank':>13}")
    seen = set()
    for sym in PAIRS:
        base = sym.replace(".a", "")
        if base in seen:
            continue
        if not mt5.symbol_select(sym, True):
            continue
        si = mt5.symbol_info(sym)
        if si is None or si.point <= 0:
            continue
        seen.add(base)
        price = si.bid if si.bid > 0 else (si.ask if si.ask > 0 else si.last)
        if price <= 0:
            price = 1.0
        # POINTS mode: daily swap in price units = swap_pts * point; %/yr of notional ~= /price *365*100
        annL = si.swap_long * si.point / price * 365 * 100
        annS = si.swap_short * si.point / price * 365 * 100
        ib = INTERBANK.get(base, float("nan"))
        # positive-carry side's broker yield vs the interbank diff
        broker_pos = annL if ib >= 0 else annS
        ratio = broker_pos / ib if ib not in (0, float("nan")) and ib == ib else float("nan")
        rows.append(dict(symbol=sym, swap_long=si.swap_long, swap_short=si.swap_short,
                         swap_mode=si.swap_mode, price=round(price, 3),
                         ann_long_pct=round(annL, 2), ann_short_pct=round(annS, 2),
                         interbank_pct=round(ib, 2), broker_vs_interbank=round(ratio, 2)))
        print(f"{sym:10}{si.swap_long:>10.2f}{si.swap_short:>11.2f}{si.swap_mode:>5}{price:>10.3f}"
              f"{annL:>8.2f}{annS:>8.2f}{ib:>11.2f}{ratio:>13.2f}")
    c.shutdown()
    if rows:
        pd.DataFrame(rows).to_csv(ROOT / "research/diversifier/broker_swap.csv", index=False)
        print(f"\nwrote broker_swap.csv")
        print("broker/interbank ratio = how much of the theoretical carry the broker actually pays.")
        print("If ~0.5, real drought carry is ~half the +8% basket -> still positive but thinner.")
        print("If negative/tiny, the broker skims the carry away -> carry sleeve NOT deployable here.")
    else:
        print("No carry symbols found on this login — is it the right broker?")


if __name__ == "__main__":
    main()
