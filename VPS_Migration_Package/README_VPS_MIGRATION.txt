==========================================================================
 DEPLOYMENT PACKAGE  —  the LOCKED book, every EA matched to Python
 REBUILT 2026-06-29 (full-parity pass; supersedes the 2026-06-27 "8 EA" note)
 BROKER REMAP 2026-06-29: now targets MEXAtlantic-Demo. FX + gold = ".ecn"
 suffix; indices/crypto/oil = NO suffix (US500, UT100, BTCUSD, USOUSD).
 (Old IC ".a" symbols are dead on this broker.)
==========================================================================

WHAT THIS IS
------------
The complete, parity-verified MT5 realisation of the locked Python portfolio
(research/new_portfolio_dollar_curve.py + portfolio_backtest_full.py). 14 EAs
cover every live module; ORB and Friday each run on two index charts, so the
setup opens 16 charts in total.

Two automated guards keep it honest (run in the pre-push hook):
  - tests/test_ea_source_parity.py   31/31  EA .mq5 default risk%/RR  == source
  - tests/test_template_parity.py    36/36  deploy .tpl baked risk%/RR == source
Templates are GENERATED from source (not hand-typed) by:
  python VPS_Migration_Package/generate_setup_templates.py

WHAT'S IN HERE
--------------
MQL5\Experts\            14 locked-book EAs, source (.mq5) + compiled (.ex5)
MQL5\Include\            PortfolioRiskOverride.mqh, TradeCostLogger.mqh
MQL5\Profiles\Templates\ 16 chart templates (risk%/RR baked from Python source)
MQL5\Scripts\            Setup_Strategy_Charts_For_VPS.(mq5|ex5)  <- one-click chart setup
Common_Files\            portfolio_risk_percent.txt  (GLOBAL override — see note)

==========================================================================
 THE DEPLOY MAP  (chart  ->  EA  ->  locked risk %)   * = 2nd+ chart on a symbol
==========================================================================
 US500   H1   US500_H1D1_PDL_Sweep_EA            PDL sweep 1.00 / NR7-short 0.17
 XAUUSD.ecn  H1   XAUUSD_H1D1_Inside_Breakout_EA     inside-bo 0.26 / EMA20-recl 0.10
 EURUSD.ecn  H1   EURUSD_FailedNR7_Short_EA          0.70   (RR3)
 EURUSD.ecn* H1   EURUSD_MR_DipFade_Long_EA          1.079  (RR2)
 USDCHF.ecn  H1   USDCHF_MR_StretchFade_Short_EA     1.00   (RR2)
 UT100   H1   USTEC_Reclaim_NR7_EA               D1EMA50-recl 0.10 / NR7-short 0.10
 USDJPY.ecn  H1   JPY_ThreePair_LongShort_Portfolio  AUD +0.35/-0.455 , USD +0.68/-1.00
 BTCUSD  H1   BTC_H1_D1_Stacked_Portfolio_EA     Momentum 1.00 / D1Bear 1.00 / H4PDH2 2.00
 UT100*  M15  Indices_ORB_USTEC                  ORB long 1.00 (RR5)
 US500*  M15  Indices_ORB_US500                  ORB long 1.00 (RR5)
 USOUSD  H1   WTI_Donchian55_Short_EA            0.50   (RR2, ALWAYS-ON = curve)
 US500*  H1   Equity_Friday_Long_US500           0.50
 UT100*  H1   Equity_Friday_Long_USTEC           0.50
 AUDJPY.ecn  H1   Carry_Long_EA                      0.06 per pair (5 pairs, calm-gated)
 UT100*  H1   RV_Spread_USTEC_US500_EA           0.75   (Leg B = US500)
 XAUUSD.ecn* H1   RV_Spread_XAUWTI_EA                0.75   (Leg B = USOUSD)

NOT DEPLOYED (cut/rejected — do NOT attach): GBPJPY_Long, USDJPY_MR_DipFade,
BTC_PDL_Sweep, BTC_EMA50, XAUUSD_Donchian20_Short (gold short, rejected on cost),
USTEC_H1D1_EMA20_Reclaim (STALE — replaced by USTEC_Reclaim_NR7_EA).

==========================================================================
 HOW TO DEPLOY  (run the book locally, post-VPS)
==========================================================================
 1. Copy into the MT5 data folder (File -> Open Data Folder):
      MQL5\Experts\*            -> <data>\MQL5\Experts\
      MQL5\Include\*            -> <data>\MQL5\Include\
      MQL5\Profiles\Templates\* -> <data>\MQL5\Profiles\Templates\
      MQL5\Scripts\*            -> <data>\MQL5\Scripts\
 2. MetaEditor -> recompile if the build differs (open each .mq5, F7). The
    .ex5 here were compiled with build 5833 includes.
 3. Log the terminal into the broker so the symbols exist (see list below).
 4. Drag the script "Setup_Strategy_Charts_For_VPS" onto ANY chart.
      - ClearRiskOverride = true  (default) -> each EA uses its OWN locked risk%
        (this is what MATCHES PYTHON). Leave it true unless you deliberately
        want a flat risk on everything.
    It closes existing charts, opens the 16 book charts, and attaches each EA
    via its template. Then turn Algo Trading ON.
 5. Carry only: the calm/stress gate needs the flag writer running locally,
    else Carry holds (default-calm). Schedule:
      python research/diversifier/crude_stress_flag.py   (writes crude_stress.flag
      to <data>\..\Common\Files\). No writer = Carry treats every day as calm.

==========================================================================
 MEX ATLANTIC SYMBOL MAP (verified from the broker on 2026-06-29)
==========================================================================
 Book instrument            MEX symbol     (was IC .a)
 EURUSD / USDCHF / USDJPY    *.ecn          *.a    (5-digit FX, .ecn)
 AUDJPY / GBPJPY / NZDJPY / CADJPY  *.ecn    *.a
 XAUUSD (gold)              XAUUSD.ecn     XAUUSD.a
 US500 (S&P 500 cash)       US500          US500.a   (no suffix)
 USTEC / Nasdaq-100 cash    UT100          USTEC.a   ("US Tech 100 Index")
 BTCUSD (crypto CFD)        BTCUSD         BTCUSD.a  (1 lot = 1 BTC)
 WTI crude                  USOUSD         (n/a)     ("US Oil Spot")
 RV legs: RV_USTEC_US500 SymbolB=US500 ; RV_XAUWTI SymbolB=USOUSD (chart=XAUUSD.ecn).
 All baked into the EA defaults + templates + setup script — no manual edits needed.

==========================================================================
 SYMBOLS REQUIRED IN MARKET WATCH (all confirmed present on MEX)
==========================================================================
 EURUSD.ecn  USDJPY.ecn  AUDJPY.ecn  GBPJPY.ecn  NZDJPY.ecn  CADJPY.ecn
 USDCHF.ecn  XAUUSD.ecn  US500  UT100  BTCUSD  USOUSD
 (GBPJPY/NZDJPY/CADJPY are used by the Carry basket internally.)

==========================================================================
 NOTE — the GLOBAL risk override file (Common_Files\portfolio_risk_percent.txt)
==========================================================================
 If present, PortfolioRiskOverride.mqh FORCES that flat % on every EA and
 IGNORES the per-module Python weights above (inverts the sizing). The setup
 script DELETES it by default (ClearRiskOverride=true). To run the Python-matched
 per-module weights: make sure this file is absent and the global var
 "PortfolioRiskPercentForAll" is unset. Keep it ONLY for a deliberate flat-risk test.

==========================================================================
 RESET INPUTS WHEN ATTACHING MANUALLY
==========================================================================
 MT5 remembers the last .set per EA. If you attach an EA by hand (not via the
 template), reset inputs to defaults — the compiled defaults already match
 Python (drift guard 31/31). Do NOT load an old saved .set.
==========================================================================
