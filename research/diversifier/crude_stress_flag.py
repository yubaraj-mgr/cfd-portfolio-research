"""
crude_stress_flag.py — daily regime gate for the WTI crude-short insurance sleeve.

Pulls Moody's Baa-10Y credit spread (FRED) and writes a 1/0 flag to the MT5
Common\\Files folder. The WTI_Donchian55_Short_EA reads it and only opens new
shorts when stress is ON (credit spreads widening) — skipping the dead-money
premium it pays in calm/rising-oil regimes (validated: turns -2R always-on into
+30R, cuts the 2024-26 calm bleed -39R -> -3R; VIX does NOT work, only credit).

Rule: stress ON  <=>  Baa-10Y > its trailing 1-year (252-obs) median.

FAIL-SAFE: if FRED is unreachable, the flag is left UNCHANGED (the EA also
fail-safes to ON if the flag is missing or >7 days stale) — so a broken pipeline
degrades to the always-on insurance (you keep protection, just pay premium).

Run daily (Windows Task Scheduler / cron) on the box that hosts the live terminal:
    python research/diversifier/crude_stress_flag.py
"""
import sys, pathlib, datetime as dt
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import fred

# MT5 Common\Files — the EA reads with FILE_COMMON
COMMON = pathlib.Path.home() / "AppData/Roaming/MetaQuotes/Terminal/Common/Files"
FLAG = COMMON / "crude_stress.flag"
LOOKBACK = 252  # ~1 trading year


def main():
    try:
        obs = [(d, v) for d, v in fred.observations("BAA10Y", start="2018-01-01", desc=False) if v is not None]
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print(f"FRED fetch FAILED ({e}); leaving flag UNCHANGED (EA fail-safes to ON).")
        return
    if len(obs) < LOOKBACK + 1:
        print(f"not enough Baa history ({len(obs)}); leaving flag unchanged.")
        return
    vals = [v for _, v in obs]
    cur = vals[-1]
    window = sorted(vals[-LOOKBACK:])
    median = window[len(window) // 2]
    state = 1 if cur > median else 0   # ON when credit spreads are above their 1-yr norm

    COMMON.mkdir(parents=True, exist_ok=True)
    FLAG.write_text(f"{state}\n")
    asof = obs[-1][0]
    print(f"Baa-10Y={cur:.2f}%  1yr-median={median:.2f}%  -> stress {'ON (arm crude short)' if state else 'OFF (calm — hold fire)'}")
    print(f"  asof {asof}  wrote {FLAG}")


if __name__ == "__main__":
    main()
