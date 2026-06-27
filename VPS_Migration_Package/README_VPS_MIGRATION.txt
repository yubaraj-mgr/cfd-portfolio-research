==========================================================================
 VPS MIGRATION PACKAGE  —  8 fixed MT5 EAs (verified to match Python)
 Built 2026-06-27
 UPDATED 2026-06-27: USTEC dropped from the live portfolio (thin edge —
 PF 1.13, ~37% drawdown). Its EA was removed from this package and the
 setup script. Re-add by restoring USTEC_H1D1_EMA20_Reclaim_EA + uncommenting
 the USTEC line in Setup_Strategy_Charts_For_VPS.mq5.
==========================================================================

WHAT'S IN HERE
--------------
MQL5\Experts\   : the 8 EAs, both source (.mq5) and compiled (.ex5)
MQL5\Include\   : PortfolioRiskOverride.mqh, TradeCostLogger.mqh  (custom includes the EAs need)
Common_Files\   : portfolio_risk_percent.txt  (the GLOBAL risk override — read the note below)

  EURUSD_FailedNR7_Short_EA          XAUUSD_H1D1_Inside_Breakout_EA
  US500_H1D1_PDL_Sweep_EA
  AUDJPY_H1D1_LongShort_Combined_EA  GBPJPY_H1H4_LongShort_Combined_EA
  USDJPY_H1D1_LongShort_Combined_EA  JPY_ThreePair_LongShort_Portfolio_EA
  BTC_H1_D1_Stacked_Portfolio_EA

(Trade.mqh is standard and already ships with every MT5 — not included.)

==========================================================================
 WHICH VPS DO YOU HAVE?  (two very different paths)
==========================================================================

PATH A — MetaQuotes built-in "Virtual Hosting" (rented from inside MT5)
----------------------------------------------------------------------
If your VPS is the one you rent via MT5 itself (right-click the account in
Navigator -> "Register a Virtual Server"), you do NOT copy any files.
  1. On THIS PC, open MT5 and attach every EA to its chart with the inputs
     you want (use DEFAULTS — see the WARNING below).
  2. Right-click the account -> "Manage Virtual Server" -> MIGRATE.
     MT5 copies all charts + EAs + .ex5 + settings to the VPS and runs 24/7.
  3. Re-migrate any time you change an EA. That's it.

PATH B — Windows RDP VPS (ForexVPS, Beeks, a cloud Windows box, etc.)
---------------------------------------------------------------------
You RDP into a Windows server that has its own MT5. Copy files in:
  1. On the VPS, MT5 -> File -> "Open Data Folder" to find its MQL5 folder.
  2. Copy  MQL5\Experts\*   ->  <VPS data folder>\MQL5\Experts\
     Copy  MQL5\Include\*   ->  <VPS data folder>\MQL5\Include\
     Copy  Common_Files\portfolio_risk_percent.txt  ->  <VPS>\Terminal\Common\Files\
            (only if you want the global override - see note)
  3. RECOMPILE on the VPS: open MetaEditor -> open each .mq5 -> press F7.
     (The .ex5 will run as-is only if the VPS MT5 is the same build; if it
      complains about version, recompiling from the .mq5 fixes it.)
  4. Make sure the VPS MT5 is logged into the SAME broker account
     (ICMarketsAU-Demo) so the symbols (EURUSD.a, XAUUSD.a, ... ) exist.
  5. Attach each EA to a chart of its symbol, H1, AutoTrading ON.

==========================================================================
 *** WARNING — RESET INPUTS TO DEFAULTS WHEN ATTACHING ***
==========================================================================
MT5 remembers the LAST inputs you used per EA (.set files) and silently
reuses them. That is exactly what made backtests look wrong before. When you
attach each EA on the VPS, in the inputs tab click "Load" -> reset, or just
confirm the values match the compiled defaults (e.g. JPY RR = 7.0, GBPJPY
EnableShortModule = false). Do NOT load an old saved .set.

==========================================================================
 NOTE — the risk override file (portfolio_risk_percent.txt)
==========================================================================
This file currently contains 0.5000. While present, it FORCES every EA/module
to risk 0.5% per trade and IGNORES the per-module risk built into each EA
(AUDJPY 0.42, USDJPY 1.00, etc.).
  - Want one flat 0.5% on everything?  -> keep the file.
  - Want each strategy's own locked risk? -> DELETE the file on the VPS
    (and clear the global var "PortfolioRiskPercentForAll" if set).

==========================================================================
 SYMBOLS REQUIRED ON THE VPS (must exist in Market Watch)
==========================================================================
 EURUSD.a  USDJPY.a  AUDJPY.a  GBPJPY.a  USDCHF.a
 XAUUSD.a  US500.a   BTCUSD.a
==========================================================================
