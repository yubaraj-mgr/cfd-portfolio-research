# Commodity Drought Hunt — FINDINGS

**Date:** 2026-06-28. **What:** the untested angle — deep commodity history (2010-2026) over the
2013-2017 drought, where the biggest UNCORRELATED moves of the era live. Crude/copper/natgas were
only ever tested on 2018+ data (the drought was never in the dataset). **Result: WTI crude short is
the strongest diversifier the whole campaign has produced — real drought value that survives realistic
cost — but it's commodity-crash INSURANCE (bleeds in calm/up regimes), not a free edge.**

Data: `commodity_deep_data/` (WTI/Brent from 2010-11, Copper/NatGas from 2012; Sugar/Platinum too late).
Fetch: `fetch_commodities_deep.py`. Scan: `commodity_drought_hunt.py` → `commodity_drought_results.csv`.
Engine: parity-validated `fast_sim`. **Cost gate baked in from the start** (the gold lesson): every
config costed at realistic spread (WTI/Brent $0.05, Copper/NatGas $0.01) AND stress-tested at 2× and 3×.

## The drought moves are huge and uncorrelated
Brent **−75%** / WTI **−70%** (2014-16 oil crash), Copper **−48%**, NatGas **−50%** — all corr ≈ **−0.05**
to the book (vs gold's −0.18). Genuinely independent (OPEC/industrial/weather drivers).

## The cost gate split the field cleanly
- **Tight-stop (k1) crude shorts die at 2× cost** (WTI S55: drought +81R @1× → −24R @2×) — the exact
  gold fragility (spread is a big fraction of a tight stop).
- **Wide-stop (k2) crude shorts SURVIVE 2× cost** — 9 survivors. Best = **WTI don_break_S55, k2, RR2**:
  drought **+37R @2× cost**, ~breakeven @3×, corr −0.05, full +83R.

## Walk-forward (repeatable or one-crash?) — WTI S55 k2 @ 2× cost
Positive in **4/7** two-year blocks: 2012-14 +14, **2014-16 +29**, 2016-18 −3, **2018-20 +12**, 2020-22
−13, 2022-24 +5, **2024-26 −39**. → Pays across *multiple* commodity crashes (not a one-off), but **bleeds
in calm/rising-oil regimes — including the current live era (−39R in 2024-26).** Brent S55 only 1/7
(not robust); WTI-S20 only 2/7. WTI-S55 is the one with real repeatability.

## Portfolio impact (WTI S55 k2 @ 2× cost, added to DEEP book)
| | Drought DD | Full DD | crash 2008/2020/2022 |
|---|---:|---:|---|
| baseline | −56.3% | −71.8% | +89 / +127 / +122 |
| + WTI short @0.25% | **−52.1%** | −71.8% | unchanged |
| + WTI short @0.5% | **−48.1%** (−8.2 pts) | **−71.8% (unchanged)** | unchanged |

Best drought-DD relief of the campaign (−8 pts at real cost) **without worsening the full-curve DD or crash
protection** — the clean diversifier signature gold couldn't deliver.

## The two honest caveats
1. **DSR = 0** — after 256-config multiple-testing correction, statistically fragile (same flag as gold).
   Mitigant: strong economic rationale (commodities crash in deflationary regimes) + 4/7 walk-forward across
   distinct crashes; demerit: thin per-trade edge.
2. **Bleeds in the current regime** — post-2018 ≈ −35R, 2024-26 −39R. Oil isn't crashing now, so deploying
   today means paying premiums with no crash in sight. A real-spread MQL5 tester (2018-26 only) would show a
   recent-era loss, like gold.

## What it is, and the decision
**Commodity-crash insurance**, not a free edge. It pays big when oil/commodities crash (2014-16, 2020) —
which coincides with the deflationary, momentum-hostile regimes that *cause* the book's drought — and charges
small premiums in between. Deploying it is a deliberate **risk-appetite choice**: pay a continuous small
premium for genuine drought/crash protection, or not.

## ✅ REAL-SPREAD TESTER — PASSED (the gate that killed gold)
Built `WTI_Donchian55_Short_EA` (magic 26270005), compiled clean, ran the headless tester on REAL Dukascopy
crude (`LIGHT.CMD`) over **2012-2026 — the drought INCLUDED** (unlike gold, whose IC data had no drought):

| | Gold short (rejected) | **WTI short** |
|---|---:|---:|
| Real-spread PF | **0.96** (loss) | **1.02** (net +$1,053) |
| Trades / Win% (vs Python 1122 / 38%) | matched | **1045 / 35.9%** ✅ |
| Max drawdown | — | 19.5% |

**It SURVIVES real crude cost** — net positive over 14 years including the crash, where gold lost. PF 1.02 is
thin (the profit is the crashes; it bleeds small between), which is exactly the insurance profile: drought
protection at ~zero net long-run cost. Parity holds (trade count/win% match the Python rule).

## ✅ DEPLOYED 2026-06-28 at 0.50% (user choice = full drought insurance)
- **Live EA:** `WTI_Donchian55_Short_EA.ex5` (Donchian-55 breakdown short, 2×ATR stop, RR2, 0.50%, magic
  26270005). Symbol-agnostic — **attach to the broker's crude/WTI chart on the VPS.**
- **Registered** in `module_meta` (`WTI_Donchian55_Short`, 0.50%, magic 990023) as a tracked live module.
  The IC book / golden master are UNCHANGED (no IC crude data → no book trades; validation lives on the
  Dukascopy deep history + real-spread tester above).
- **Accepted tradeoff:** at 0.50% it gives the full −8pt drought-DD protection but the largest near-term
  premium in calm/rising-oil regimes (e.g. 2024-26). Payoff comes on the next commodity crash.
- **VPS deployment is the user's** (attach the EA to the crude chart). Copper/NatGas: weaker, parked.
  Brent: not robust (1/7), parked.

## ADDENDUM — credit-spread regime gate (2026-06-28, FRED)
Tested whether a stress signal can modulate the crude short to skip its calm-regime premium drag.
Pulled deep regime data from FRED (`fred.py`): Moody's Baa-10Y credit spread (`BAA10Y`, daily 2010+),
VIX, T10Y2Y. (Note: ICE BofA HY OAS `BAMLH0A0HYM2` is now license-restricted to a rolling ~3yr window —
used Moody's Baa instead, deep + unrestricted.) Saved `fred_baa10y.csv`, `fred_vix.csv`.

**Result (WTI short, 2× cost, signal lagged 1 day — no lookahead):**
| signal at entry | ON | OFF (calm) |
|---|---:|---:|
| **Baa > 1-yr median (credit widening)** | **+30R** | **−32R** |
| VIX > 20 | −35R | +33R |

**Credit spreads WORK, VIX is counterproductive** — economically right (oil crashes are credit/energy-debt
events, not equity-panic events; the wrong signal failing validates it's not data-mining). Credit-gating
turns the always-on net (−2R, flat) into **+30R** by dropping the calm-period premium trades, and cuts the
2024-26 calm bleed from **−39R → −3R** (the premium-drag problem ~solved).

**Caveats:** (1) needs the credit spread fed to the live EA (daily FRED→flag pipeline = added infra);
(2) modest magnitude + single filter — suggestive, not DSR-bulletproof; the value is removing premium drag.
**For the MAIN book's momentum drought: credit spreads do NOT help** — the drought was a calm/low-spread
regime (Baa ~2.4%), so stress signals don't flag it (a different, harder "complacency" detection problem).
**Status: promising regime gate, NOT yet wired into the live EA — user decision.**

## ✅ BUILT — credit-stress gate wired into the live EA (2026-06-28)
- **`crude_stress_flag.py`** — daily job: pulls FRED Baa-10Y, writes `1`/`0` to MT5 `Common\Files\crude_stress.flag`
  (1 = Baa > trailing 1-yr median = arm the short; 0 = calm = hold fire). Ran now: Baa 1.54% < median 1.71% → **OFF**
  (calm — the EA currently holds fire, correctly skipping today's premium).
- **`WTI_Donchian55_Short_EA`** recompiled with `UseStressGate=true`: only opens shorts when the flag is ON.
  **FAIL-SAFE = ON** — if the flag is missing or >`StressStaleDays`(7) stale, it trades anyway, so a broken
  pipeline degrades to the validated always-on insurance (PF 1.02). In the Strategy Tester (no flag) it runs
  always-on = the validated baseline; the gate is a live overlay worth ~+30R / removes the calm-premium drag.
- **VPS setup (user's):** copy `crude_stress_flag.py` + `fred.py` + `.env` (with FRED key) to the VPS, and
  schedule `python crude_stress_flag.py` **daily** (Task Scheduler) so the flag stays fresh next to the EA.

## ✅ Local daily schedule LIVE (2026-06-28)
Windows Task Scheduler task **`CrudeStressFlag`** runs `run_crude_stress_flag.bat` **daily 07:30** (confirmed
executing end-to-end: log grows, LastTaskResult 0). The .bat uses absolute paths + logs to `logs/crude_stress_flag.log`.
So the LOCAL demo terminal's flag auto-refreshes. **VPS:** copy `run_crude_stress_flag.bat` (edit the two paths),
`crude_stress_flag.py`, `fred.py`, `.env` (FRED key) → schedule the .bat daily there too.
