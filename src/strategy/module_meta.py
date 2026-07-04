"""
Per-module live metadata, transcribed from the source-of-truth backtest
functions in portfolio_backtest_full.py (the sim() args: side, max_hold bars,
allow_overlap). Used by the live engine for per-module magic numbers, timeout
management, and overlap/dedupe rules.

(symbol, side, max_hold_bars, allow_overlap)
max_hold_bars = 0 means no time-based exit (only SL/TP).
"""

MODULE_META = {
    "AUDJPY_Long":            ("AUDJPY.a", "long",  48, True),
    "AUDJPY_Short":           ("AUDJPY.a", "short", 48, True),
    "GBPJPY_Long":            ("GBPJPY.a", "long",   0, True),
    "USDJPY_Long":            ("USDJPY.a", "long",  48, True),
    "USDJPY_Short":           ("USDJPY.a", "short", 24, True),
    "EURUSD_FailedNR7_Short": ("EURUSD.a", "short",  0, True),
    "EURUSD_MR_DipFade_Long": ("EURUSD.a", "long",  24, True),
    "USDJPY_MR_DipFade_Long": ("USDJPY.a", "long",  24, True),
    "USDCHF_MR_StretchFade_Short": ("USDCHF.a", "short", 12, True),
    "USTEC_D1EMA50_Reclaim":  ("USTEC.a",  "long",   0, True),
    "USTEC_NR7_Short":        ("USTEC.a",  "short",  0, True),
    "US500_PDL_Sweep":        ("US500.a",  "long",  24, False),
    "US500_NR7_Short":        ("US500.a",  "short",  0, True),
    "USTEC_ORB_Long":         ("USTEC.a",  "long",  20, False),   # M15 ORB (5h hold, intraday)
    "US500_ORB_Long":         ("US500.a",  "long",  20, False),   # M15 ORB (5h hold, intraday)
    "XAUUSD_InsideBreakout":  ("XAUUSD.a", "long",   0, True),
    "XAUUSD_EMA20_Reclaim":   ("XAUUSD.a", "long",   0, True),
    "BTC_EMA50_Long":         ("BTCUSD.a", "long",  48, False),
    "BTC_Momentum_Long":      ("BTCUSD.a", "long",   0, False),
    "BTC_PDL_Sweep_Long":     ("BTCUSD.a", "long",  24, False),
    "BTC_D1Bear_Short":       ("BTCUSD.a", "short", 48, False),
    "BTC_H4PDH2_Short":       ("BTCUSD.a", "short", 24, False),
    # XAUUSD_Donchian20_Short was added 2026-06-28 then REJECTED on execution cost
    # (MQL5 real-spread tester PF 0.96 vs Python +99R; edge < gold spread). Not deployed.
    # DEPLOYED 2026-06-28 — commodity-crash drought insurance. Validated on Dukascopy deep
    # history (incl. drought) + real-spread tester PF 1.02 / +$1,053 (gold failed at 0.96).
    # Live EA = WTI_Donchian55_Short_EA (magic 26270005); symbol = the broker's crude CFD.
    "WTI_Donchian55_Short":   ("WTI", "short", 0, False),
    # DEPLOYED 2026-06-28 — weekend-drift calendar RETURN edge (NON-momentum, corr +0.01).
    # Improves book Sharpe 1.17->1.24; sized small (0.25%) because it's net-long equities so
    # it's a return booster, NOT a drought hedge. Live EA = Equity_Friday_Long_EA (magic
    # 26270006), attach to US500 + USTEC. Validated: research/NONMOMENTUM_EDGE_FINDINGS.md.
    "EQ_Friday_Long":         ("US500/USTEC", "long", 0, True),
    # DEPLOYED 2026-06-28 — CARRY sleeve, the drought complement (paid to wait in the calm
    # that starves momentum). Paid the 2013-17 drought (basket +8%), uncorrelated; swap gate
    # PASSED (broker pays 89-99% of theoretical). Sized SMALL (0.10%/pair) — fat-tailed unwinds
    # (-27% to -48%) which the crude short + momentum shorts offset (they pay in those crashes).
    # Live EA = Carry_Long_EA (magic 26270007); reuses the crude_stress.flag (0=calm -> carry ON).
    # EXPANDED to 5 pairs 2026-06-28 (all 5 profitable full+drought): attach the EA to AUDJPY.a,
    # GBPJPY.a, NZDJPY.a (+24% drought!), CADJPY.a, USDCHF.a. NOTE: 4 are JPY crosses -> they UNWIND
    # TOGETHER in risk-off, so the 5 pairs are ~2 effective bets in the tail (correlated crash), even
    # though uncorrelated to the book. 0.10%/pair = 0.50% total carry. Validated: CARRY_SLEEVE_FINDINGS.md.
    "Carry_Long":             ("AUDJPY/GBPJPY/NZDJPY/CADJPY/USDCHF", "long", 0, True),
    # BUILT 2026-06-28 — the 6th EDGE FAMILY: market-neutral RELATIVE-VALUE spread
    # mean-reversion (NOT momentum/carry/calendar). Fade the rolling-beta USTEC-US500
    # spread when |z|>=2.5 (20d), exit on revert-to-0 / |z|>=3.5 / 40d timeout. Validated
    # on Dukascopy deep history: 68 trades, 82% win, +67R full / +29R drought, corr +0.07,
    # DSR 0.61 (BEST of the campaign), survived the decay test (post-2018 STRONGER). EA
    # built + compiled (0 err) + parity-verified (regenerates 68/82%/+67R/+29R exactly):
    # RV_Spread_USTEC_US500_EA (magic 26270008), 2-leg (LONG cheap / SHORT rich), beta-
    # neutral sizing, soft z-stop + money disaster-stop. side="spread"; max_hold=40 here is
    # TRADING DAYS (not H1 bars). NOT yet live — gate = 2-leg real-spread cost test on the
    # broker. Sized small (0.25%/trade): new + 2-leg execution. Source: RELATIVE_VALUE_FINDINGS.md
    "RV_Spread_MR":           ("USTEC/US500", "spread", 40, True),
    # VALIDATED 2026-06-29 — 2nd relative-value spread (the agent audit's "edge #1"): GOLD vs WTI,
    # beta-neutral. De-biased (market-on-close) it survives ONLY at the extreme |z|>=3.0 (20d): 33
    # trades, 82% win, +35.5R full / +12.7R drought, DSR 0.57, gold buy&hold corr +0.10, BOTH legs +ve
    # (long +21.7R / short-gold +13.8R@91%) -> genuine market-neutral, NOT a gold-long costume.
    # COST GATE PASSED (research/rv_xauwti_cost_gate.py): cost-immune $0.25->$1.50 (gold spread dwarfs
    # bid/ask). Uncorrelated to RV_Spread_MR (+0.08). THIN (short side n=11) + same FAMILY as RV_Spread_MR
    # -> sized tiny (0.10%). EA BUILT + COMPILED 0/0 + PARITY-VERIFIED 2026-06-29: RV_Spread_XAUWTI_EA
    # (magic 26270009; attach to GOLD chart, SymbolB=broker WTI), regenerates 33/82%/+35.5R/+12.7R exactly
    # (research/rv_xauwti_verify.py). NOT live — gate = live-terminal cost confirm on XAUUSD+WTI; deploy =
    # user's VPS call. Src: RELATIVE_VALUE_FINDINGS.md
    "RV_Spread_XAUWTI":        ("XAUUSD/WTI", "spread", 40, True),
    # MINI FLIP Phase 3 (2026-07-04): the 5 MINI v5 structure longs (k-pivot BOS/CHOCH,
    # frozen in research/mini_v5/mini_v5.py; live builder = pbf.build_structure_trades).
    # H1 bars, max_hold 0 (SL/TP only), allow_overlap False (sim call), NOT one-per-day.
    # APPENDED AT THE END on purpose: MODULE_MAGIC is insertion-order (990001..), so
    # appending keeps every existing module's magic stable — inserting mid-dict would
    # orphan open live positions. New magics = 990028..990032.
    "US500_BOS_Long":          ("US500.a",  "long", 0, False),
    "US500_CHOCH_Long":        ("US500.a",  "long", 0, False),
    "GBPJPY_CHOCH_Long":       ("GBPJPY.a", "long", 0, False),
    "GBPJPY_BOS_Long":         ("GBPJPY.a", "long", 0, False),
    "AUDJPY_CHOCH_Long":       ("AUDJPY.a", "long", 0, False),
}

MODULES = list(MODULE_META)

# Modules whose bars (and therefore max_hold units) are M15, not H1 (mini flip Phase 2).
# manage_timeouts must convert: max_hold 20 M15 bars = 5 HOURS, not 20.
M15_MODULES = {"USTEC_ORB_Long", "US500_ORB_Long"}

# Modules whose pbf sim() call uses one_per_day=True (transcribed from source; the live
# engine must enforce it — the backtest takes at most ONE entry per server-time day,
# even after an intraday SL exit; without this guard the live path would re-enter).
ONE_PER_DAY = {"USDJPY_Short", "US500_PDL_Sweep", "USTEC_ORB_Long", "US500_ORB_Long"}

# One-line, human-readable description per module — used to make the live Telegram
# alerts meaningful (what edge actually fired). Keyed by module name; RV legs strip
# the _A/_B suffix before lookup.
MODULE_DESC = {
    "AUDJPY_Long":            "AUDJPY momentum long (JPY-cross trend)",
    "AUDJPY_Short":           "AUDJPY momentum short (JPY-cross trend)",
    "GBPJPY_Long":            "GBPJPY momentum long (JPY-cross trend)",
    "USDJPY_Long":            "USDJPY momentum long",
    "USDJPY_Short":           "USDJPY momentum short",
    "EURUSD_FailedNR7_Short": "EURUSD failed-NR7 breakout — fade the failure, short",
    "EURUSD_MR_DipFade_Long": "EURUSD mean-reversion — buy the oversold dip",
    "USDJPY_MR_DipFade_Long": "USDJPY mean-reversion — buy the oversold dip",
    "USDCHF_MR_StretchFade_Short": "USDCHF mean-reversion — fade an overstretched move, short",
    "USTEC_D1EMA50_Reclaim":  "Nasdaq reclaims its daily EMA50 — momentum long",
    "USTEC_NR7_Short":        "Nasdaq NR7 contraction breakout — short",
    "US500_PDL_Sweep":        "S&P sweeps prior-day low then reclaims — long",
    "US500_NR7_Short":        "S&P NR7 contraction breakout — short",
    "USTEC_ORB_Long":         "Nasdaq US-open range breakout — intraday long",
    "US500_ORB_Long":         "S&P US-open range breakout — intraday long",
    "XAUUSD_InsideBreakout":  "Gold inside-bar breakout — momentum long",
    "XAUUSD_EMA20_Reclaim":   "Gold reclaims EMA20 in an uptrend — momentum long",
    "BTC_EMA50_Long":         "Bitcoin EMA50 trend — long",
    "BTC_Momentum_Long":      "Bitcoin momentum breakout — long",
    "BTC_PDL_Sweep_Long":     "Bitcoin prior-day-low sweep reclaim — long",
    "BTC_D1Bear_Short":       "Bitcoin daily bear continuation — short",
    "BTC_H4PDH2_Short":       "Bitcoin H4 prior-high rejection — short",
    "WTI_Donchian55_Short":   "WTI crude 55-day breakdown — crash-insurance short",
    "EQ_Friday_Long":         "Friday weekend-drift — calendar long (S&P/Nasdaq)",
    "Carry_Long":             "Swap-harvest carry — held while calm, flattened on credit stress",
    "RV_Spread_MR":           "Nasdaq-vs-S&P relative-value spread — mean-reversion (market-neutral)",
    "RV_Spread_XAUWTI":       "Gold-vs-WTI relative-value spread — mean-reversion (market-neutral)",
    "US500_BOS_Long":         "S&P breaks structure up (k3 swing BOS) — trend-continuation long",
    "US500_CHOCH_Long":       "S&P change-of-character (k3 swing CHOCH) — reversal long",
    "GBPJPY_CHOCH_Long":      "GBPJPY change-of-character (k8 swing CHOCH) — reversal long",
    "GBPJPY_BOS_Long":        "GBPJPY breaks structure up (k8 swing BOS) — trend-continuation long",
    "AUDJPY_CHOCH_Long":      "AUDJPY change-of-character (k8 swing CHOCH) — reversal long",
}

# CUT 2026-06-29 (portfolio prune by leave-one-out): removed from the live book. Entries are kept above
# so EA risk%/RR validation (tests/test_ea_source_parity.py) still resolves, but these modules are
# DISABLED in the deployment EAs (JPY EnableGBPJPY=false; BTC UseEMA50Module=false; BTC UseSweepModule=false;
# USDJPY_MR has no deployed EA) and EXCLUDED from the portfolio curve (DROP in new_portfolio_dollar_curve.py).
# Result: maxDD -71.8%->-65.1%, drought -42.4%->-38.3%, PF 1.33->1.35. WTI_Donchian55_Short is KEPT (hedge).
#
# CUT 2026-07-03 (grandfathered-incumbents review, user order): AUDJPY_Short (deep 26yr PF 0.94,
# -48.8R) + US500_NR7_Short (deep -236R drought bleed, -75R COVID, portfolio-negative at every
# dial). AS-TRADED leave-out: root DD -40.5% -> -38.2% (-509R tailwind return given up; the
# first-quoted -31.4% was vs the full baseline incl. old cuts' phantom return — retracted),
# deep sumR ~unchanged, drought -1,105.8R -> -808.4R, deep min equity $790 -> $5,368 at $12K.
# Evidence: research/structure_edge_all/ + session leave-out 2026-07-03.
#
# CUT 2026-07-03 round 2 (mini-build flags, user order; research/incumbents_review/):
# WTI_Donchian55_Short — PF-1.02 validation predates the honesty re-cost + the pbf WTI
#   zero-spread bug; at today's 0.12 spread deep PF 0.83 (-166.4R), and even at the measured
#   0.056 median it's PF 1.01 while LOSING the live era (-41.7R). Insurance that only pays
#   at half of today's cost is not insurance. ~$0 live damage (2 days, no fills).
# USTEC_D1EMA50_Reclaim — deep -12.7R with drought -211.3R (2nd-biggest drought bleeder);
#   root +268.7R = pure tailwind. Leave-out: deep drought -808 -> -597R, minEq $5,368 -> $6,983.
# USDCHF_MR_StretchFade_Short — deep PF 0.9, -19.9R, 15/25 red years (the "didn't travel"
#   regime-luck module). Leave-out: deep DD -93.9 -> -89.0%, minEq $5,368 -> $9,831.
# All three together: deep minEq -> $11,324, drought -> -560.0R/-66.4wR, deep sumR IMPROVES;
# cost = -296.7R root tailwind, root DD -38.2 -> -39.2%. Golden master untouched (pbf.main()
# does not read CUT_MODULES; WTI was never in it).
#
# MINI FLIP 2026-07-04 (user order: "delete the live, only keep mini"): the live book IS
# now MINI v5. Everything not in the mini roster is CUT — incl. the sleeves (Friday/Carry;
# mini has no sleeves) and the remaining BTC/USDJPY_Short/NR7/PDL modules. Values kept
# below for EA validation as before. Phase 2 (same evening) wired US500_ORB_Long (M15
# feed + builder); Phase 3 wired the 5 structure longs (pbf.build_structure_trades) —
# the live book now runs ALL 11/11 mini v5 modules.
CUT_MODULES = {"GBPJPY_Long", "USDJPY_MR_DipFade_Long", "BTC_PDL_Sweep_Long", "BTC_EMA50_Long",
               "AUDJPY_Short", "US500_NR7_Short",
               "WTI_Donchian55_Short", "USTEC_D1EMA50_Reclaim", "USDCHF_MR_StretchFade_Short",
               # mini flip 2026-07-04:
               "USDJPY_Short", "EURUSD_FailedNR7_Short", "USTEC_NR7_Short", "US500_PDL_Sweep",
               "USTEC_ORB_Long", "BTC_Momentum_Long", "BTC_D1Bear_Short", "BTC_H4PDH2_Short",
               "EQ_Friday_Long", "Carry_Long"}

# Per-module FIXED risk % of equity per trade (user-set 2026-06-26; DROUGHT
# REBALANCE 2026-06-28). The live engine uses these VERBATIM and they OVERRIDE the
# CLI --risk / DEFAULT_RISK_PCT, so each strategy always risks exactly this much
# regardless of how it's launched. Any module not listed here falls back to --risk.
#
# DROUGHT REBALANCE (2026-06-28, research/dukascopy/experiment1_rebalance.py): the
# Dukascopy 26-yr backtest exposed a 2013-2017 momentum drought. The ORB longs have
# the best return/drawdown in the book yet were sized smallest, and the two index
# NR7 shorts are the weakest modules AND the biggest drought bleeders (shorting a
# +88%/+140% equity bull). Right-sizing winners + trimming the weak shorts cuts the
# deep drought drawdown -73% -> -56% with the recent era unchanged, crash protection
# intact, and lifetime return higher. Logic untouched — sizing only.
#
# This is the CALIBRATED map — each module sized to its own merit. The live/backtest
# MODULE_RISK_PCT (defined below) = this map x RISK_SCALE (the global drought trim).
# RISK-TUNE 2026-06-29 (drawdown-based re-weighting, OOS-validated: Sharpe 1.05->1.29 in BOTH
# 2000-2017 AND 2018-2026; maxDD -65%->-48%). "Tamed" variant: RV spreads at 0.75% (not the 2%
# test) to keep the Sharpe gain without the recent-era tail risk. WEIGHT BY DRAWDOWN, NOT RETURN.
_CALIBRATED_RISK_PCT = {
    "XAUUSD_EMA20_Reclaim":        0.10,
    "USTEC_D1EMA50_Reclaim":       0.10,   # CUT 2026-07-03 r2 (incumbents review) — value kept for EA validation
    "XAUUSD_InsideBreakout":       0.26,   # RISK-TUNE: 0.52 -> 0.26 (half — high standalone DD -55%)
    "US500_NR7_Short":             0.17,   # CUT 2026-07-03 (incumbents review) — value kept for EA validation
    "USTEC_ORB_Long":              1.00,   # RISK-TUNE: 0.50 -> 1.00 (double — best Ret/DD)
    "US500_ORB_Long":              1.00,   # RISK-TUNE: 0.50 -> 1.00 (double — best Ret/DD)
    "USTEC_NR7_Short":             0.10,   # RISK-TUNE: 0.05 -> 0.10 (double — low DD)
    "USDJPY_Long":                 0.68,
    "AUDJPY_Long":                 0.35,   # RISK-TUNE: 0.70 -> 0.35 (half — high DD -52%)
    "GBPJPY_Long":                 0.67,   # CUT (portfolio prune) — value kept for EA validation
    "USDJPY_MR_DipFade_Long":      0.97,   # CUT (portfolio prune)
    "AUDJPY_Short":                0.455,  # CUT 2026-07-03 (incumbents review) — value kept for EA validation
    "US500_PDL_Sweep":             1.00,
    "EURUSD_FailedNR7_Short":      0.70,   # RISK-TUNE: 1.00 -> 0.70 (reduce 30%)
    "EURUSD_MR_DipFade_Long":      0.5,    # MINI FLIP 2026-07-04: mini v5 override (was 1.079; full weight blows mini root DD -32 -> -44.6%)
    "USDCHF_MR_StretchFade_Short": 1.00,   # CUT 2026-07-03 r2 (incumbents review) — value kept for EA validation
    "BTC_EMA50_Long":              1.00,   # CUT (portfolio prune)
    "BTC_D1Bear_Short":            1.00,
    "USDJPY_Short":                1.00,
    "BTC_PDL_Sweep_Long":          1.00,   # CUT (portfolio prune)
    "BTC_Momentum_Long":           1.00,
    "BTC_H4PDH2_Short":            2.00,   # RISK-TUNE: 1.00 -> 2.00 (double — low DD). NOTE: BTC EA uses ONE RiskPercentPerModule for all BTC modules; can't isolate this live without per-module risk inputs.
    # XAUUSD_Donchian20_Short: REJECTED on execution cost 2026-06-28 (not deployed).
    "WTI_Donchian55_Short":        0.50,   # CUT 2026-07-03 r2 (insurance claim died with the zero-spread bug) — value kept for EA validation
    "EQ_Friday_Long":              0.50,   # RISK-TUNE: 0.25 -> 0.50 (double — low DD calendar edge)
    "Carry_Long":                  0.06,   # 5 pairs @0.06% = 0.30% total carry
    # RV spreads KILLED 2026-07-02 (drifting-beta accounting artifact): the research P&L banked an
    # untradeable -(beta_i-beta_entry)*B_i rebalancing-ghost term a real fixed-lot 2-leg position
    # never earns. Fixed-lot re-booking of the SAME trades: USTEC-US500 +67.0R/82%win -> -1.3R/50%;
    # XAU-WTI +35.5R -> +2.4R. Verified twice independently (research/drought_hunt2/
    # check_deployed_rv_fixed_beta.py + the user's separate re-verification session). $0 live damage
    # (never traded live; flat at kill). Do NOT resurrect without a position-accounting (entry-frozen
    # beta) backtest that passes the full gauntlet. See docs/DROUGHT_EDGE_HUNT_2.md.
    "RV_Spread_MR":                0.0,    # KILLED 2026-07-02 (was 1.50; the k=2 scale-up was decided on the artifact ledger)
    "RV_Spread_XAUWTI":            0.0,    # KILLED 2026-07-02 (was 0.75)
    # MINI FLIP Phase 3 (2026-07-04): mini v5 structure longs, frozen at 0.3% each
    # (the weight the v5 ledger + refs were built at — not tunable without a re-freeze).
    "US500_BOS_Long":              0.30,
    "US500_CHOCH_Long":            0.30,
    "GBPJPY_CHOCH_Long":           0.30,
    "GBPJPY_BOS_Long":             0.30,
    "AUDJPY_CHOCH_Long":           0.30,
}

# Drought-survival global trim (2026-06-28). The Dukascopy deep history shows a
# 2013-2017 drought repeat would draw ~-81% on the un-trimmed calibrated map; the
# rebalance alone gets the deep-history drought drawdown to -56%, and this 0.80x trim
# takes it to ~-48% (recent IC era -25%, crash protection intact) — "size for the
# drought, not the boom." Uniform scaling is the ONLY risk lever that works on this
# fat-tailed momentum book: the circuit-breaker and every selective filter were tested
# and REJECTED (research/dukascopy/phaseB3_risk_calibration.py). Re-tune by changing
# RISK_SCALE alone; set to 1.0 to run the un-trimmed calibrated map.
#
# 2026-06-28 DECISION (user, final): RISK_SCALE = 1.0 — deploy the un-trimmed
# calibrated map everywhere. The rebalance already removed the structural death-risk
# (drought -81% -> -56%) AND raised returns; the user accepts the -56% deep-history
# drought drawdown in exchange for max growth. Live MODULE_RISK_PCT == _CALIBRATED map.
#
# 2026-07-02 RE-DECISION (post honesty re-cost, user delegated): RISK_SCALE STAYS 1.0
# **FOR DEMO ONLY**. Rationale: demo's job is signal/plumbing validation and a
# comparable track record, not survival — trimming demo risk mid-stream buys nothing
# real and breaks baseline comparability. BUT the honest numbers (root maxDD -38.5%,
# drought NET NEGATIVE -136wR at today's swap, ~9.8yrs underwater — memory
# honesty-recost-audit) mean the OLD "accept -56%" basis no longer exists.
# HARD GATE: going LIVE at 1.0 is NOT approved. The go-live RISK_SCALE must be
# re-derived from the honest ledger + the gap-tail study (docs/GAP_TAIL_STUDY.md)
# + broker NBP status before any real deposit; expect materially below 1.0.
RISK_SCALE = 1.0
MODULE_RISK_PCT = {m: round(r * RISK_SCALE, 4) for m, r in _CALIBRATED_RISK_PCT.items()}

# Stable per-module magic numbers: 990001..990017 (distinct from the EAs' 2606xxxx).
MAGIC_BASE = 990000
MODULE_MAGIC = {m: MAGIC_BASE + i + 1 for i, m in enumerate(MODULES)}
MAGIC_MODULE = {v: k for k, v in MODULE_MAGIC.items()}
OUR_MAGICS = set(MAGIC_MODULE)
