# PROJECT STATE

## IN FLIGHT (2026-07-11): SRB gold candidate — full gauntlet running
LuxAlgo "S/R-breaks" EXACT replica on gold: pivot(15,15) close-cross break LONG, RR7,
1.25xATR stop, ~1mo hold, NO volume gate ("SRB L rr7 vol-OFF"). research/sr_break_gold/
(sr_break_gold.py = pre-registered 8-config grid; one_v_one.py; deep_dive_voloff.py;
gauntlet_srb.py RUNNING).
- Grid verdict was COSTUME (all 4 longs fail redundancy: 60-63% overlap, corr to +0.44);
  vol GATE = forward-destroyer (fw +9R gated vs +115R ungated) -> entry-filter reconfirm.
- BUT user liked vol-OFF rr7 (n=1328, avgR +0.28, PF 1.30, fwd +115R) -> deep dive:
  money-split 89% of P&L on book-gold days, YET **drought 2013-17 = +68R while book gold
  did -230R**, and portfolio-impact PASSES pre-registered seat rules at w=0.10/0.25/0.50
  (ret/DD 16.81 -> 17.72/18.90/19.38, beats gold-scale control 17.32/18.05/19.06).
- Gauntlet pieces in flight: DSR vs 8-config grid; 2x cost stress (PARK-only if solo
  fail); neighborhood pivots 10/10 & 20/20 (plateau check); regime window 2018-22
  (candidate -32R over 5yr — veto CANDIDATE, but check book's own gold modules same
  window for consistency); ex-recency (<2024) portfolio re-test.
- NEXT: read gauntlet output -> verdict (SEAT -> full add-module process / PARK / KILL).
  If seat: deploy decision is USER's, mini-style 0.25%, demo first.

## Session context (2026-07-11, this session)
- Gold M1/M5 Dukascopy files added from user desktop -> research/dukascopy/data/
  (M1 clean 2009+, M5 clean 2007+, start 2004-06-11 NOT 2000). PROVENANCE file written,
  DEEP_DATA_MANIFEST regenerated (tf_of now knows M1/M5; fast C-engine read).
- research/sessions/: tz_probe.py (server clock = GMT+2/+3 NY-DST-aligned, VERIFIED),
  session_box.py (LuxAlgo sessions on verified clock), gold_intraday_reject.py
  (M5 0/8, M1 0/4 = gold lower-TF reconfirmed at finest res; cost tax M5 +0.154 ->
  M1 +0.294 R/trade), live_book_session_audit.py + module_winloss_by_session.py
  (book earns best Asia entries; NY first-3h good, NY lunch dead; NOT stable era-to-era
  -> map not dial). FINDINGS.md in dir.
- research/macd_hunt/: pre-registered MACD(12,26,9) family test = 9/28 survive holdout,
  ALL fail redundancy (71-87% overlap) = momentum costume. Memory: macd-family-null.
- MT5 cosmetics: SessionBox.mq5 indicator (tools/mt5_visual/ + compiled into live
  terminal F762...; 0 errors), injected into MQL5/Profiles/Templates/default.tpl
  (backup default_before_sessionbox.tpl) -> session boxes auto-load on new charts.
- Script-vetting session: SMC/squeeze/SuperTrend/VIX-Fix/WaveTrend/S&R-breaks all
  bucketed with receipts (see memory).
- UNCOMMITTED: everything above + tools/live_status.py + .claude/skills/live-status/
  + research/ny_session/ from 07-09. User has NOT said commit. Engine live + healthy.


---- (previous state below) ----

## ✅ DONE (2026-07-05): PROP-FIRM FEASIBILITY — VERDICT in research/prop_firm/FINDINGS.md
Gold-core x scale 0.20 on FTMO $100K 2-Step SWING: ~98% funded (audit-corrected),
~550d median, E ~$27-28K per EUR540; drought starts = STALL (0% at 0.20) -> a
capped-loss option on the gold regime. Bust cliff at scale 0.234 — NEVER above 0.20.
Adversarially audited (F1 teleport bug quantified; sim fix owed before re-use).
AWAITING USER GO (fee spend + size + scale); then build the engine challenge profile.
Memory: prop-firm-study. (original plan below)

## (was) IN FLIGHT: PROP-FIRM FEASIBILITY STUDY (research/prop_firm/)
User: "find the best way to pass prop firms." Plan: (1) web workflow -> 2026 rules
matrix for EA/swing-friendly CFD firms (FTMO/FundedNext/FundingPips/The5ers/E8:
targets, daily-loss + max-loss DEFINITIONS incl. floating, time limits, fees,
splits, payout history); (2) local sim: regenerate mini v5 ROOT trades WITH prices
via research/mini_v5/mini_v5.py, build daily mark-to-market equity (floating R via
daily H/L adverse extremes = conservative intraday trough), run ALL overlapping
challenge windows 2018-2026 at RISK_SCALE 0.1-0.5 x module subsets (full/gold-core)
-> P(pass P1/P2), P(bust funded), EV per fee $; (3) adversarial verify of the sim
(floating-DD definition, daily-loss anchor, consistency rules); (4) FINDINGS.md +
recommendation. KEY RISK TO MODEL HONESTLY: floating DD on 18%-win fat-tail book +
weekend gaps vs 5% daily-loss; drought months = burned fees.

## ✅ DONE (2026-07-04, post-compact): the whole remaining hunt queue burned down in one pass
1. **Deep-data manifest** (research/data_quality/): auto-scan of all 43 research CSVs ->
   DEEP_DATA_MANIFEST.md trust windows. NEW dirt beyond the known two: BTC H1/H4 =
   daily backfill 2021-22; US500 synth 2011-13 (D1 clean 2014); BRENT/WTI/COPPER/NATGAS
   dirty early years. STANDING RULE: check clean_from before any study (memory:
   deep-data-manifest). Live-book flags (not re-litigated): US500_BOS/CHOCH deep window
   includes synth 2011-12. (EQ_Friday was flagged too but is CUT — in CUT_MODULES
   since the mini flip — so its USTEC-leg hole only matters on re-admission.)
2. **Fix/month-end family CLOSED** (research/fix_family/FINDINGS.md): pension 0.1-0.6 R/yr
   + FOMC 0.3-2.0 R/yr die on the NEW STANDING MATERIALITY FLOOR = 5 R/yr (avg live slot
   ~14 R/yr, measured); WMR borderline -> settled empirically: best offset +2.2bp t=1.30
   (K1 needed >=3bp & t>=2), decay 2014-19 +3.5 -> 2020+ +1.2bp, post-fix reversal t=-3.0
   (flow trace real, harvest gone — gotobi's exact autopsy). Fix-reversal W closed with
   the family. Queue items 1,3,4,6,7 all dead.
3. **US500.f beta-sleeve gate armed**: US500.f + USTEC.f EXIST on BB (swap 0.0/0.0,
   Futures\Index Futures). "US500f_BasisLogger" Windows Scheduled Task (weekdays 20:00,
   research/beta_sleeve/run_logger.bat -> log_us500f_basis.py -> basis_log.csv) logs .f
   vs cash price+swap. Decode after the ~Sep-2026 quarterly roll (corn-decode precedent),
   then USER SIGN-OFF. Remove: schtasks /Delete /TN US500f_BasisLogger /F.
4. **USTEC repaired + IBS park CONFIRMED** (research/ibs/): 2023 hole filled from the
   MEX cache (seam 1.00014), synth 2011-13 dropped -> USTEC.a_Daily_repaired.csv (original
   untouched). Re-cut 2014+: n=365 +31.9R PF 1.69, all blocks ok, bootstrap 100th pct
   z=+3.29 -> alpha survives clean data; data-repair debt CLEARED; unlock ~$32K @0.30%.
v5 untouched, 11 modules. NEXT (nothing in flight): beta-sleeve decode ~Sep; critic's
missed angles = future hunt.

## ✅ DONE (2026-07-05): WATCH BOT live + dirty-window re-validation resolved + playbook/rulebook docs
- **DESK AUDITOR** (user-commissioned; renamed from watch_bot 2026-07-05 to avoid the
  watchdog name collision): tools/desk_auditor.py + "TradingDeskAuditor" Scheduled Task
  daily 21:30. Binding rules A0-A5 in its docstring (per [F7]); TOO-GOOD flag added
  (z>=+3.0/n30 = verify accounting, the RV lesson). Report-only (never trades/cuts — auto-cut = falsified loss-clustering
  filter). Realized-R ledger (logs/watch_ledger.csv), rule-18 risk reconcile (±30%),
  no-SL/calc-fail alerts, module-health z vs research/stop_audit refs (WATCH -1.5/n20,
  MATERIAL -2.5/n30 = "user review"). Hardened by 3-lens adversarial workflow
  (wf_74ae0745, 22 findings fixed: flat-only booking, VWAP multi-fill, calc-fail
  deferral, Telegram-confirmed dedupe stamping, crash guard, server-time stamps).
  First run independently re-found the historical $7.59-vs-$12 sizing-bug trade.
- Dirty-window re-validation (spawned session): US500_BOS/CHOCH verdicts HOLD on clean
  2013+; EQ_Friday hole-fabricated +40.2R found but module is CUT (correction: earlier
  flag wrongly called it live). NEW WATCH: US500_BOS_Long forward-block bleed 2025-26
  both ledgers (-10R/-12.4R, n=45, ~1.7sigma) — variance-plausible, book frozen, user
  informed, watch bot now tracks it live.
- Docs: docs/PARKED_EDGES_PLAYBOOK.md (USTEC-IBS ~$32K unlock checklist; futures carry
  $50-100K NOT validated; full capital-blocked graveyard audit — capital fixes sizing
  floors, never small edges). docs/BACKTEST_REALISM_RULEBOOK.md (all 18 realism rules
  incl. new mid-file-hole span guard). All of 2026-07-04/05 work UNCOMMITTED.
- Telegram split into 3 feeds (notify.py channel routing, .env TELEGRAM_CHAT_ID_*):
  Signals group (entries) / Results group (TP-SL, emoji removed) / original chat = ops
  + desk audit. tools/telegram_channels.py = discovery/wiring. Engine restarted
  2026-07-05 01:21 and verified (demo, reconcile 2 carry wind-down positions). [F7]
  distilled into docs/PROJECT_TRADING_RESEARCH_MEMORY.md (edge-death governance).

## ✅ CLOSED (2026-07-04 late night): IBS index MR — US500 KILLED (beta costume), USTEC
REAL ALPHA but PARKED on capital (~$25-41K unlock). research/ibs/FINDINGS.md has the full
arc (stage-1 -> stage-2 -> adversarial retraction). Key lesson institutionalized: random-
entry bootstrap with the identical engine is now the mandatory K2 for any index-long MR;
pooled two-symbol PSR/DSR banned (same-day double-counting). v5 unchanged, 11 modules.
Capital-unlock roadmap now: USTEC-IBS (~$25-41K), futures carry (~$50-100K).

## ✅ DONE (2026-07-04 late night): gotobi USDJPY = KILLED at Stage 1 (research/gotobi/FINDINGS.md)
Post-2021 net ~0 at every timezone assumption (best +0.51bp, t=0.66); published 3-7bp decayed
below one spread. K1 pre-registered kill fired. DATA GOTCHAS logged: deep USDJPY H1 = daily
backfill pre-Nov-2022; Dukascopy-MT5 server clock shifts across years. Next queue items (IBS
index MR step-zero diff; WMR/pension materiality paper-math) NOT started.

## (superseded) was: gotobi study in flight
Session did: IB-removal eval (KEEP, memory tier1-mini-book), weekend-flat + weekend-hold +
news-filter nulls (research/weekend_flat/), broker-reality sim (research/broker_reality/, v5
broker-exact below ~$250K), live MT5 verification (swap 0.97x spec, Wed-3x, real lot caps),
commodity-carry CFD kill (research/commodity_carry/), internet edge hunt (research/
edge_hunt_internet/FINDINGS.md — priority queue). User re-confirmed RISK_SCALE=1.0 demo
(memory golive-gates). NOW: gotobi USDJPY pre-fix drift event study per FINDINGS queue item 1.
Pre-registered: long 08:00->09:55 JST on business-day-adjusted gotobi (prev-bday primary);
kill if post-2021 net <= 0, or indistinguishable from non-gotobi control (session-effect =
killed family), or holdout material loss. DATA CONSTRAINT: deep USDJPY = 2018-01→2026-06 ONLY
(~500 events); plan = test kill lines on existing data first, fetch pre-2018 Dukascopy only if
it survives. Files: research/gotobi/ (to be created). Timezone of Dukascopy CSVs must be
verified empirically (weekend-gap pattern) before trusting JST mapping.

## 🚀 PHASE 3 DONE (2026-07-04 night): the 5 structure longs are LIVE — mini v5 = 11/11 executable
The k-pivot structure builder is live: `pbf.build_structure_trades(struct=None, live_overlap=False)`
+ STRUCT_SPECS, ported VERBATIM from the frozen runner research/mini_v5/mini_v5.py. LIVE-ONLY
builder (never called by main()) -> golden master untouched (full suite 153 green incl. regression,
no re-baseline). Wiring: 5 modules APPENDED to MODULE_META (magic stability — new magics
990028-32, all old magics unchanged, test-pinned), 0.30% risk each, BUILDERS + lambda with
live_overlap=True. MONEY PARITY: 617/617 trades exact vs research/stop_audit/ref_mini_v5_root_trades.csv
(entry/exit dt + r_net 1e-9); 5/5 real point-in-time anchors fire on the engine's own 800-bar
window with exact offsets (tests/test_structure_live_parity.py, 9 tests).
BUGS FOUND + FIXED this phase (all live-fidelity, zero ledger drift):
1. (found by point-in-time testing) WINDOW-EDGE PHANTOM BLOCKER: with allow_overlap=False inside
   the bounded live window, un-converged early-window swing state took a phantom entry that stayed
   "open" for weeks and silently blocked a genuine signal (real case: GBPJPY_CHOCH 2026-05-18
   blocked by phantom 04-06 entry). FIX: live detection runs live_overlap=True; no-overlap is
   enforced against BROKER truth (try_order per-magic check; MODULE_META overlap stays False).
2. (adversarial review, SERIOUS) STALE-CSV RE-FIRE: dedupe compared the CSV-computed signal
   against the BROKER's advancing bar -> a frozen H1 CSV (locked file/feed outage) re-presented
   the same signal as fresh EVERY hour; after a stop-out the no-overlap belt is gone -> repeated
   0.3% entries, log-only. FIX: evaluate() signals now carry tf + bar_dt (the DATA bar they were
   computed from); the engine dedupes on bar_dt, no broker fetch. Also: fresh-match now goes by
   the module's OWN tf book (M15_MODULES), never "H1 first, M15 fallback".
3. (review, MINOR) one-bar-stale CSV stamped the broker's NEWER bar -> ate the next genuine
   signal. Fixed by the same bar_dt keying.
4. (review, MINOR) _last_acted was memory-only -> a mid-hour watchdog restart could re-consume a
   still-fresh signal whose position had stopped out (duplicate entry). FIX: persisted to
   logs/last_acted.json (like the equity peak), restored on start.
5. FEED-DARK ALERT: a window failing 8 consecutive refreshes (~2h) now sends ONE Telegram
   (write_mt5_window returns its failures; engine counts consecutive per window key).
Review: 4-lens adversarial workflow (19 agents); lookahead lens = ZERO findings (synthetic-bar
index math independently clean); 2 claims refuted (dual-book synth collision unreachable —
fresh-check is per-builder; Friday-close consumed-signal chain breaks at closed_bars start_pos=1).
Tests: test_engine_loop reworked to bar_dt semantics + 3 new tests (frozen-CSV no-refire,
H1/M15 independent dedupe, restart restores last_acted). NOT COMMITTED yet (Phase 2 + flip
went out as ac5eb0b; Phase 3 awaits the user's "commit").
LIVE BOOK after restart = ALL 11 mini v5 modules (~4.39% total budget): XAU_IB 0.26 /
XAU_EMA20 0.10 / USDJPY 0.68 / AUDJPY 0.35 / EURUSD_MR 0.5 / US500_ORB 1.00 / US500_BOS 0.3 /
US500_CHOCH 0.3 / GBPJPY_CHOCH 0.3 / GBPJPY_BOS 0.3 / AUDJPY_CHOCH 0.3.

## 🚀 PHASE 2 DONE (2026-07-04 evening): US500_ORB_Long is LIVE (mini = 6/11 executable)
Wired the mini's biggest weight (1.00%) into the engine: pbf.load_m15 extracted +
build_orb_indices_trades(syms=...) (defaults unchanged — golden master proven byte-identical);
portfolio_live: synthetic forming M15 bar + ORB builder (US500 only, USTEC stays CUT);
engine: M15 feed window (400 bars), M15 gate (US500.a@M15 in _gate_bars), (symbol,tf)-keyed
stale dedupe, M15-aware timeout (20 M15 bars = 5h), ONE_PER_DAY guard via broker deal history.
5 new tests (tests/test_orb_live_parity.py); 143 green + regression green (no re-baseline needed).
ADVERSARIAL REVIEW (2-lens workflow) caught pre-restart: (1) CRITICAL naive-datetime tz bug in
_entered_today (MT5 reads naive as machine-local -> false one-per-day BLOCKS) — FIXED tz-aware
UTC; (2) SERIOUS feed refresh had no per-write isolation (one failed M15 fetch would black out
the whole cycle) — FIXED per-write try/except; (3) gate None-flip churn — FIXED reuse-last.
ACCEPTED/DEFERRED (documented, not fixed): (a) EARLY-CLOSE PHANTOM ENTRIES — pbf sim() is
session-blind: a breakout on the last bar of a US early-close day (~3/yr, e.g. 2026-07-03!)
books a next-day gap entry live can never place (live order just fails at the closed market =
fail-safe). FIXING requires a same-day-entry guard in pbf = golden-master + FROZEN mini-v5
ledger change -> USER DECISION pending; (b) ORB timeout is 5h wall-clock vs 20 M15 BARS in
backtest (weekend/break straddle -> live exits at reopen; conservative direction).
Engine restarted 17:25 with Phase 2 code (a first relaunch was correctly refused by the
single-instance lock while the pre-Phase-2 process still ran — killed, relaunched, verified:
BlackBull demo, US500.a@M15 gate in baseline). NEXT: Phase 3 = k-pivot structure builder
(5 modules, parity vs research/stop_audit/ref_mini_v5_*.csv). NOT COMMITTED.

## 🚀 EXECUTED (2026-07-04 late): MINI FLIP — the live demo book IS mini v5 now
User order "delete the live, only keep mini" (supersedes the 07-03 "keep separate").
- CUT_MODULES +10 (USDJPY_Short, EURUSD_FailedNR7_Short, USTEC_NR7_Short, US500_PDL_Sweep,
  USTEC_ORB_Long, BTC x3, EQ_Friday_Long, Carry_Long); BUILDERS trimmed to the 4 mini
  builders; EURUSD_MR 1.079 -> 0.5 (synced to EA .mq5 + .tpl); sleeves wind_down=True
  (no entries; Friday time-exit honored; 2 open Carry legs flatten at next market open).
- Golden master RE-BASELINED (baseline 10 in tests/test_regression.py): trades hash
  UNCHANGED, equity + report hashes moved (risk_pct only enters compounding). 138 tests
  + regression green. test_wti_live_parity wiring guard made CUT-aware.
- Engine restarted + verified 16:38: BlackBullMarkets-Demo 912225 / $11,455.77 / demo
  verified / reconcile = 2 Carry positions (expected). GOTCHA: the MT5 terminal had been
  re-logged into Dukascopy for the breadth fetch — old engine ran blind vs wrong broker
  all Saturday (no harm, market closed); user re-logged BlackBull before restart.
- LIVE MINI = 5/11 modules (~1.89% budget): XAU_IB 0.26 / XAU_EMA20 0.10 / USDJPY 0.68 /
  AUDJPY 0.35 / EURUSD_MR 0.5. PENDING: Phase 2 = US500_ORB_Long live path (M15 feed +
  builder; 1.00% = biggest mini weight); Phase 3 = k-pivot structure builder for the 5
  structure longs (parity refs: research/stop_audit/ref_mini_v5_*.csv). NOT COMMITTED yet.

## 🔬 CLOSED (2026-07-04): BREADTH CAMPAIGN = FAMILY NULL (0 survivors of 72 configs)
Full report: `research/breadth/FINDINGS.md`; memory: breadth-hunt-null.md. The trusted momentum
edge does NOT travel by signal-porting (EURJPY = 2013+2023 yen-collapse lottery, 22 other yrs
-89.5R; XAGUSD = gold costume, 2025 = 117.5% of R; USDCAD = 2 crisis rallies stacked 19x;
everything else dead at screen). Durable: allow_overlap inflates screens — always one-at-a-time
replay; EMA20_Reclaim is cost-dominated off-gold. EURJPY structure k8 = sub-scale park (~2.5R/yr).
Diversification answer for the user: levers remain CAPITAL + GLOBAL RISK DIAL. Not committed yet.

## (superseded header below — kept for the campaign's method notes)
## 🔬 was-ACTIVE (2026-07-04): BREADTH CAMPAIGN — does the trusted edge travel? (user: "we need to diversify")
User picked **instrument breadth (CTA model)** over new-edge hunting. Memory check FIRST killed
indices/bonds/ags/VIX/USDX from the basket (drought-edge-hunt2-8null). Final basket = 9 unhunted:
USDCAD/NZDUSD/EURJPY/GBPUSD (26yr deep), XAGUSD (2008-), BRENT/WTI-long/NATGAS/COPPER (2010-12-).
- Data: FETCHED to `research/breadth/data/` (Dukascopy MT5, fetch_breadth_data.py + fetch_retry.py;
  all 9 cover the 2013-17 drought). Dukascopy terminal was running; server guard in script.
- Hunt: `research/breadth/breadth_hunt.py` — 4 trusted families VERBATIM (InsideBreakout,
  EMA20_Reclaim RR7, LowVolBreakout=USDJPY_Long, EMA50Reclaim_Asia=AUDJPY_Long) + 4 mini-v5
  structure-long configs (BOS/CHOCH k3/k8), unchanged pbf.sim/apply_costs, 1x + 2x cost rows.
  PROVISIONAL cost pins injected in-harness (SPREAD_PIN/SWAP_PIN; Duk-median x BB calibration;
  WTI 0.12 doctrine; COPPER swap punitive placeholder = pre-registered likely kill).
  Pre-registered: any survivor needs measured BB spread/swap re-pin before deploy.
- Out: `research/breadth/out/summary.csv` + per-symbol trades CSVs. Expectation = mostly NULL.
- Next: per-symbol trap-check analysis (delete-a-regime / recency / spread sensitivity / min-lot
  floor at $12K) -> adversarial verify on survivors -> correlation + drought gate vs existing book
  (a survivor that's just gold-momentum in a costume adds nothing). Then user decision.
- Also uncommitted from earlier 2026-07-04: research/mini_v5/, research/stop_audit/,
  research/strategy_encyclopedia/, MINI_V5_3D_REPORT.html, STRATEGY_ENCYCLOPEDIA.html + docs .md.

## 🚀 NEXT ACTION — ⏸️ ON HOLD (user pivot 2026-07-03 late): "let mini and the live separate first"
The main-book deploy below is NOT to be executed. User redirected the structure longs into the
**Tier-1 MINI book** as a SEPARATE track from the live portfolio. Mini+structure result ($12K,
struct at 0.3%, mini at live weights): root PF 1.51 / -31.3% / CAGR 101%; deep PF 1.31 / **-52.6%**
(mini alone -61.3%) / CAGR 29.5% / underwater 9.0yr (was 10.5) / drought -302R (was -361R) —
improves EVERY deep number at once (real uncorrelated payer behavior). Script:
scratchpad/tier1_mini_plus_structure.py. Live book untouched; US500 re-weight/NR7-cut NOT applied.
**INCUMBENTS CUT EXECUTED (2026-07-03 ~20:14, user order "throw them away"):** AUDJPY_Short +
US500_NR7_Short added to CUT_MODULES (GBPJPY_Long was already cut in the 2026-06-29 prune).
Leave-out evidence: as-traded root DD -40.5 -> -38.2% (-509R tailwind return), deep drought
-1,106 -> -808R, deep minEq $790 -> $5,368. (CORRECTED 2026-07-03 late: first-quoted
-39.9 -> -31.4% compared vs the FULL baseline, which still counted the older BTC/USDJPY cuts'
+247R root return as if traded — phantom cushion on the compounded %DD. Live as-traded root DD
anchor = **-38.2%**.) Golden master untouched (pbf.main ignores CUT_MODULES), 138 tests green,
engine restarted + verified (connect/demo/reconcile — 2 Carry positions intact). NOT YET COMMITTED.

**INCUMBENTS CUT ROUND 2 EXECUTED (2026-07-03 latest, user "do both 1 and 2"):** all 3 flags CUT —
WTI_Donchian55_Short (even at measured 0.056 spread: deep PF 1.01, live era -41.7R; at today's
0.12 PF 0.83/-166R — insurance claim died with the zero-spread bug), USTEC_D1EMA50_Reclaim
(drought -211R tailwind module), USDCHF_MR_StretchFade_Short (15/25 red yrs). AS-TRADED effect:
deep minEq $5,368 -> $11,324, drought -808 -> -560R, deep DD -93.9 -> -85.7%, deep sumR IMPROVES;
cost -297R root tailwind, root DD anchor -38.2 -> -39.2%. 24h campaign total: 5 modules cut,
deep minEq $790 -> $11,324. Evidence: research/incumbents_review/ (script + FINDINGS). CUT_MODULES
now 9. Golden master untouched. If the WTI EA chart is attached on any MT5 terminal -> detach (user).

**MINI v6 TESTED & REJECTED (2026-07-03): roster FINAL at v5.** The 3 live-only sleeves
were the last candidates (user "run the mini v6"): **WTI_Donchian55_Short** under baseline-9
honest costs = deep -166.4R / root -130.0R / drought -22.8R — validation (PF 1.02) predates the
re-cost + the WTI zero-spread bug; made every v6 number worse, flipped mini drought wR negative.
**EQ_Friday_Long** (research convention, 3xdATR14 disaster stop, pbf.apply_costs) = +18.7R/14.5yr
= harmless, doesn't pay for a slot. **Carry_Long** excluded by design (swap-basket % ledger, not
R-trades; 0.06% immaterial). Script: scratchpad mini_v6.py. **LIVE FALLOUT: WTI (deployed 0.5%)
is now the 3rd flagged incumbent** (with USTEC_D1EMA50_Reclaim deep -12.7R/drought -211R and
USDCHF_MR_StretchFade_Short deep PF 0.9); before cutting, re-run WTI at measured historical
spread (2018-26 median 0.056 vs 0.12 pin). Incumbents review = next open task.

**MINI v5 = FINAL (user order 2026-07-04). The mini is FROZEN at v5** — no roster/weight/stop
changes without an explicit user ask + the full gauntlet. Canonical runner now IN-REPO:
`research/mini_v5/mini_v5.py` (verbatim from scratchpad mini_v3.py, logic diff-verified
identical; rebuild parity 9/9 modules both books in research/stop_audit/). Stop audit
2026-07-04: all 9 non-gold stops KEEP (research/stop_audit/FINDINGS.md).

**MINI v5 (2026-07-03, definition, user-approved):** = v4 below + live
**EURUSD_MR_DipFade_Long at 0.5%** (NOT its live 1.079% — full weight blows root DD -32 ->
-44.6%; 0.5% is the tested sweet spot). Why it qualified: only live-not-in-mini module with a
26yr deep pass (PF 1.2, +80.7R) that PAID the drought (+14.9R) AND is a different edge family
(mean-reversion, not momentum). Honesty flag: deep first half ~flat (+2.6R/13yr) — recency-tilted
R; the drought payment is the hold rationale. Result $12K: root PF 1.49 / -35.9% / CAGR 126% /
uw 1.3yr; deep +3,968.5R / **-44.3% DD / uw 5.9yr / drought -192.4R (+9.7wR)**. 11 modules.
Rejected from live->mini same review: USTEC_ORB (sibling stack), US500_PDL_Sweep (deep h1 neg),
EURUSD_FailedNR7_Short (drought -38.5R), all BTC + USDJPY_Short (deep data 2022+, unprovable).
WTI/Carry/Friday sleeves = conceptual fits but live-only builders (not in golden CSV) — separate
task to merge. NEW INCUMBENT FLAGS from the same table: USTEC_D1EMA50_Reclaim (deep -12.7R,
drought -211R) + USDCHF_MR_StretchFade_Short (deep PF 0.9) — deep-negative, still live, queued
for incumbents review. Runner: research/mini_v5/mini_v5.py (was scratchpad mini_v3.py).

**MINI v4 (2026-07-03, superseded by v5):** = v3 below + live **AUDJPY_Long at
0.35%** merged (user: "if it's good merge it" — deep PF 1.11, drought +54R; I'd missed it in v3).
Result $12K: root PF 1.50 / -32.0% / CAGR 120%; deep +3,887.8R / **-46.4% DD / uw 6.1yr /
drought -207.3R** (every deep risk number improved again; deep minEq $9,448 is an early-era
artifact — book starts 2000 thin). 10 modules total: gold IB + reclaim + USDJPY_Long +
US500_ORB + AUDJPY_Long (live weights) + 5 structure longs at 0.3% (US500 BOS/CHOCH k3 rr5,
GBPJPY CHOCH k8 rr5, GBPJPY BOS k8 rr7, AUDJPY CHOCH k8 rr5). Runner: scratchpad mini_v3.py.

**MINI v3 (2026-07-03 late, superseded by v4):** Tier-1 four
(gold IB + reclaim + USDJPY_Long + US500_ORB at live weights) + FIVE structure longs at
0.3% each: US500_BOS_Long k3 rr5, US500_CHOCH_Long k3 rr5, GBPJPY_CHOCH_Long k8 rr5,
GBPJPY_BOS_Long k8 rr7, AUDJPY_CHOCH_Long k8 rr5. Result $12K: root PF 1.51 / -31.7% /
CAGR 106%; deep +3,686.5R / -48.1% DD / underwater 6.6yr / drought -261.6R (each structure
add improved every deep risk number). JPY candidates from research/structure_edge_all/
(GBPJPY = 2nd-ever drought payer, 26yr deep; live GBPJPY_Long incumbent is deep-FLAT
PF 0.99 and AUDJPY_Short deep-NEGATIVE PF 0.94 — flagged for the incumbents review).
Runner: scratchpad mini_v3.py. Still paper-only; live untouched.
Original spec kept below for whenever the user green-lights a live change:
EXACT SPEC (execute only on fresh user go-ahead):
1. **Add 2 new modules to pbf + live**: `US500_BOS_Long` + `US500_CHOCH_Long` — H1, k=3
   confirmed-pivot swings (pivot high/low needs 3 bars each side, usable k bars later),
   BOS = state HH+HL & first close above last swing high; CHOCH = state LH+LL & first
   close above last swing high; long only; stop = close - last_swing_low floored 1x ATR14;
   RR=5; max_hold=0; allow_overlap=False. REFERENCE IMPLEMENTATION (tested, bit-verified
   vs findings): `research/us500_structure_edge/us500_all_in_2pct.py::structure_trades`
   (int() casts on the np.bool_ state sum are LOAD-BEARING). Wire into pbf BUILDERS +
   src/strategy registry + module_meta (side long, US500.a).
2. **Risks (module_meta MODULE_RISK_PCT)**: US500_BOS_Long 0.30, US500_CHOCH_Long 0.30,
   US500_ORB_Long 1.00 -> 0.30, US500_PDL_Sweep 1.00 -> 0.30, **US500_NR7_Short 0.17 -> 0.0
   (CUT — deep -236R drought bleed, -75R COVID, portfolio-negative at every dial;
   evidence research/us500_structure_edge/ + this session)**. FLAGGED to user: this cuts
   the two proven earners 70% — he was told, took it literally; re-confirm only if he re-opens.
   USTEC modules untouched.
3. **Gauntlet formalities before merge**: DSR screen (>=0.50 rank) on the 2 new modules;
   money-verify trivial (single-leg pbf.sim); real-spread = measured BB (already in
   baseline-9 cost model, cost_r ~0.02).
4. **Golden master**: add builders to pbf.main() -> regenerate portfolio_trades/equity CSVs
   -> re-baseline SHA-256 in tests/test_regression.py (7th re-baseline) -> full suite green
   -> commit ONLY when user asks -> restart live engine (kill tree, relaunch detached,
   verify startup log: connect + demo-verified + reconcile).
5. Engine is DEMO (BlackBull 912225); ALLOW_REAL_TRADING stays False. This deploy = de
   facto paper-track switch-on for the structure family.
Full research trail: research/us500_structure_edge/FINDINGS.md, memory
`us500-structure-longs-candidate` + `gold-structure-edge-choch-park`.

## 📊 2026-07-03 (afternoon, post-compact) — STRUCTURE HUNTS: GOLD FILTERS ALL-NULL, US500 STRUCTURE LONGS = REAL CANDIDATE
- **Tier-1 mini book delivered** (gold IB + reclaim + USDJPY_Long + US500_ORB): root PF 1.53 / -32.3%,
  deep PF 1.30 / -61.3% / drought -361R (vs -97% / -1,106R full). Survived the no-hindsight check
  (pre-2018-selected top-4 scores ret/DD 8.53 vs hindsight 9.29 on 2018-26). Verdict: real challenger
  config; needs the full incumbents review before any live restructure. What-ifs killed: gold-only 2x
  (-90.8% DD deep), USDJPY+ORB 3x (min equity $3.1K), 2x (recency trap: pair barely traded pre-2018).
- **Gold winner/loser separation now FULLY closed** (memory `gold-winloss-filter-rejected` extended):
  candle anatomy 0/13, market structure 0/14 (research/gold_candle_structure/). Post-entry PATH study
  (research/gold_trade_path/): user's premise RIGHT (paths diverge by bar 8: winners median +1.17R vs
  +0.38R) but UNHARVESTABLE (47% of winners dip <=-0.5R; 40% of losers touch +1R; all 35 time/progress
  cut rules lose; best "gain" +4.6R = noise). Exits stay SL/TP only.
- **Gold structure NEW-edge hunt** (research/gold_structure_edge/): 5 families dead, choch_long k=8
  survived screen+deep+2x-cost but = momentum costume (~6R/yr, corr 0.5) -> PARKED (paper-track #2).
- **US500 structure hunt = STRONGEST FIND** (research/us500_structure_edge/, memory
  `us500-structure-longs-candidate`): bos_long + choch_long — 12/12 long variants deep-positive
  2011-26 (leaders PF 1.33-1.50, +50..+91R), PAID the 2013-17 drought window (+20..+34R, first
  candidate ever), ~uncorrelated with live US500 modules (ORB/PDL_Sweep/NR7), cost_r ~0.02.
  Caveats: deep index data starts 2011 (no GFC); long-only => "drought pay" = equity-bull
  coincidence, not insurance. NOT deployed. NEXT: formal DSR screen + paper-track + user go/no-go.
  Shorts + discount-pullback dead (4th pullback null). Traps fixed en route: np.bool_ + np.bool_ =
  OR not addition (killed state==2 silently); importing the hunt module re-points pbf data paths.
- **GOLD_TRADES_CHART.html** (repo root): interactive H1 chart, all 4,436 gold trades marked win/loss.
- OPEN: incumbents review (leave-one-out on honest ledger), paper-track switch-on (candidates: depth
  filter #1, gold choch #2, US500 structure longs #3 = strongest), zombie EA detach (user, MT5).

## 📊 2026-07-03 (this session) — FULL BACKTEST PDF + RR SWEEP NULL + DEPTH-FILTER PARK + STANDALONE MODULE TABLE
- **Full backtest re-run on baseline 9**: hashes match golden master BIT-FOR-BIT (engine ad8ae51 clean).
  12-page PDF delivered: `PORTFOLIO_FULL_BACKTEST_2026-07-03.pdf` (repo root, uncommitted). Root
  4,726.2R / PF 1.39 / -39.9%; deep 3,859.9R / PF 1.16 / -96.9% / **11.9yrs underwater (baseline-9
  deep is worse than the 9.8yr quoted at baseline 8)**. RISK_SCALE dial on honest deep ledger:
  1.0=-96.9%, 0.5=-79%, 0.35=-65%, 0.25=-52%; underwater ~11.3yr AT ALL SCALES (structural).
- **RR RE-SWEEP = NULL** (user asked; memory `rr-resweep-null`, research/rr_sweep/FINDINGS.md):
  current RRs validated 3 ways. Low RR = death zone (book at RR1 = +59R vs 4,726R). High RR = monotone
  slope + regime luck (EURUSD RR12: root +145R -> deep **-513R**). 1 immaterial park: AUDJPY drop-TP.
- **Gold depth-filter (user idea) = PARKED as paper-track candidate #1, NOT deployed**: "reclaim
  stack>=10 + IB 4-9" @RR6: root ret/DD 23.6 -> deep 6.1 (vs full 3.8); drought reduced not
  eliminated; 2026 forward flat-to-red vs full gold green; 4 selection layers; needs ~5x sizing at
  max-stack moments (gap-tail). Scripts: research/rr_sweep/gold_depth_filter_*.py. Paper-track
  switch-on OFFERED to user, not yet done.
- **Live engine verified healthy 2x today**: heartbeat fresh, hourly evals, 0-signal holiday Friday
  (Jul 3 = US Independence Day observed; US indices broker CLOSE-ONLY, retcode 10044 on 2 valid
  US500_NR7 signals = missed-trade reconcile note, not a bug). Gold still D1-downtrend-gated.
  3 open positions (AUDJPY+USDCHF carry, WTI short) + 2 NEW stacked AUDJPY_Long (14:00/15:00,
  0.27+0.31 lots — live overlap working). 7->3 position drop fully reconciled vs deals (2 SL, 2
  deliberate carry de-lists, 1 zombie-EA BTC -$242.32). **ZOMBIE EA magic 26062033 STILL ATTACHED —
  user must detach in MT5.**
- **Standalone per-module table run (root+deep)**: deep-NEGATIVE modules incl. LIVE ones:
  USTEC_D1EMA50_Reclaim (-12.7R deep, but session-timed -> Dukascopy tz caveat), USDCHF_MR (-19.9R,
  already MARGINAL), AUDJPY_Short (-48.8R, 26.2yrs underwater); NR7 shorts PF 1.06 deep with -274/-318R
  DDs (bear-insurance role though: 2022). = the gate-audit "incumbents review" evidence. NEXT STEP
  (not done): leave-one-out PORTFOLIO impact of these on the deep ledger before any cut decision.
- Ex-gold test: book without gold = PF 1.06 deep (+857R/26yr) and DD gets WORSE (-98%); gold-only =
  PF 1.32/1.57, -68%/-34% DD, but 13.1yrs underwater + 5 consecutive red years 2014-18.

## 🔥 2026-07-02 — THE HONESTY RE-COST + FABLE 5 FULL DESK AUDIT (baseline 8) ⭐⭐⭐
**The most important update in this file — SUPERSEDES every older R / drawdown number below.**
Full detail: `docs/FABLE5_DESK_AUDIT.md` (the audit) + `FABLE5_AUDIT_REPORT.html` (plain-English visual
report, repo root, uncommitted) + memory `honesty-recost-audit.md`. Shipped as commit **dee0dfe**
(18 files, +1,431/−279, tests 120→138 green, pre-push parity + golden-master OK, pushed).

**The 3 sim lies (all FIXED in `pbf.sim` + `fast_sim`, golden master re-baselined = baseline 8):**
1. **No entry-bar exit check** — positions were only exit-checked from the bar AFTER entry; 10.3% of
   trades touched their SL within the entry hour (~−1,010R of phantom profit).
2. **Gapped stops filled at the stop price, not the open** — 1,608 deep-history SL exits gapped
   through (−1,199R; worst single −22.4R booked as −1R). Now: bar opens beyond stop → fill at OPEN
   (TP gaps symmetric). Matches live broker-side stop behavior.
3. **Swap never modeled** — now `SWAP_FRAC_NIGHT` (scale-free fraction-of-price per calendar night
   × entry_px / stop_dist). Two wrong implementations died first (remember the traps): calendar-nights
   × 7/5 = 1.4× weekend double-count; fixed price-units calibrated at today's prices overcharged 2005
   gold (~$400) ~9×. Swap is interest on notional → must scale with the trade's own price.

**HONEST NUMBERS (plan on these):** root 2018+ SumR **4,881.6R / PF 1.41 / maxDD −38.5%** (was −22.0%
— the return was never fake, the RISK was). Deep 26yr **+4,263R** (was +7,259R), PF 1.18, full DD
~−212wR, **2013-17 drought NET NEGATIVE −136wR** (was +54.5wR), drought DD −160wR, **~9.8yrs max
underwater** (was 4.3). (Reconciled 2026-07-02 evening: an intermediate regen read +4,274R/PF 1.19
and briefly lived in the commit-era comments; the FINAL artifact after the reviewer fixes —
`research/dukascopy/output/portfolio_report.txt`, generated 19:09 — reads 4,262.82R/PF 1.18/27,527
trades; all sources now quote 4,263R.) — at TODAY'S swap rates (harsh as history, right for planning). Every live
module SURVIVES honest costs (USTEC_D1EMA50_Reclaim's brief "REJECT" was the 7/5 swap bug — unbiased
it's +269R, TRADE; never cut a module on one un-reviewed number).

**Ops failures found + fixed the same day:**
- **Engine dead 3.5h with 6 open positions** (session compaction killed the tree) → heartbeat
  `logs/engine_heartbeat.txt` + external watchdog `tools/watchdog.py` (Scheduled Task every 5 min,
  alerts stale HB, auto-relaunches detached). **TRAP:** the first `schtasks.exe`-registered task
  NEVER RAN (interactive-only + no-battery defaults; Last Result 267011) — must use PowerShell
  `Register-ScheduledTask` with `-AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
  -StartWhenAvailable`, alert dedupe (1800s), and TEST-FIRE through the scheduler.
- **ZOMBIE EA:** deprecated MQL5 EA (magic **26062033**) still attached to a chart opened+closed a
  BTC short **−$242.32 silently**. → rogue-magic alarm: any position with a magic ∉ OUR_MAGICS
  telegrams within ~30s (deduped/ticket). **USER still must detach that EA in MT5 by hand.**
- **BTC weekends blind:** the bar gate ran on EURUSD only → weekends never evaluated; 19% of BTC
  backtest entries were impossible live. → `GATE_SYMBOLS=['EURUSD.a','BTCUSD.a']` + per-symbol
  stale-bar dedupe (`_last_acted`).
- Also: DD-peak persistence (`logs/equity_peak.txt`), carry de-listed-pair cleanup + stale-flag
  Telegram, magic-number pinning test, SL/TP Telegram alerts with emoji/GIFs (`alerts.sltp_hit` +
  `notify.send_animation`), engine-loop test suite, conftest Telegram mute for tests.

**RISK_SCALE RE-DECISION (user delegated): 1.0 stays FOR DEMO ONLY. Going LIVE at 1.0 is NOT
approved.** 3 hard gates before any real deposit (memory `golive-gates.md`, module_meta comment):
(1) BlackBull Negative Balance Protection **in writing**; (2) gap-tail study + exposure-cap decision
— peak exposure 82.5× equity → a 1.2% adverse weekend gap = **−100% of the account**; (3) micro
pilot (small deposit → test withdrawal → scale).

**Also this day:** F6 **6-regime edge hunt = ALL 6 NULL** (agent per regime × 9 assets, shared
no-lookahead labeler + full gauntlet; no unowned edge in any regime; don't re-run — memory
`regime-edge-hunt-6null.md`). Drought defense shipped: RV scaled to k=2 (1.50%) + negative-swap
carry pairs dropped (commit 147b466). Live risk map memorized (23 modules, ~16.3% total theoretical
budget; memory `live-risk-allocation.md`). Gold 0.10→0.20% buff REJECTED (lever = global RISK_SCALE,
never per-module fiddling). Near-miss TP pain confirmed as a structural property of a fat-tailed
18%-win book — not a rules violation.

**LANDED (all three former in-flight items, 2026-07-02 late):** (a) **GAP-TAIL STUDY DONE**
(`docs/GAP_TAIL_STUDY.md` + research/gap_tail/): NO exposure cap (caps don't defend the tail;
re-confirms the caps null). Worst-ever stacked gap = Brexit 2016 -45.7% (partly 11h-feed-closure
artifact); worst live-realistic weekend -17.3% (2019 tariff Sunday; ~-23% w/ Friday sleeve);
-5% weekend ~1/6.6yr, -10% ~1/13yr; weekend risk net PAID +15.3pts/26yr — the tail is the price
of the ORB edge ("flatten before close" falsified: closure-spanning ORB trades carry ALL its
profit). Tail scales 1:1 with RISK_SCALE -> live sizing should be materially below 1.0; real tail
defense = NBP + minimal broker float (sweep profits monthly). Optional 40x gross cap = margin
hygiene (0.9% return cost, guarantees 1:200 fit). (b) **SECRETS SCAN CLEAN** (`docs/SECRETS_SCAN.md`):
no credential ever tracked/pushed (all 91 commits exact-value searched); LOW = Telegram chat id in
a doc (REDACTED same day); .gitignore hardened (broker caches, VPS backups, *.deployed) — both
remediations local, riding the next commit. (c) HTML-report fact-check/code-review: all fixes
applied (see the honesty section above).

## 🎯 2026-07-02 (late) — DROUGHT EDGE HUNT 2: 8 NEW-POND FAMILIES = ALL NULL + ❌ THE RV EDGE WAS AN ACCOUNTING ARTIFACT ⭐⭐⭐
User mandate: "full freedom, find the drought edge." Ran an ultracode workflow: 8 caged hunters
(CAGE.md = banned list + honest sim + real BB costs + gates G1-G7 + pre-registered WHYs), 3-lens
adversarial verify per survivor, 296 logged trials, 12 agents. Report: `docs/DROUGHT_EDGE_HUNT_2.md`;
per-family: `research/drought_hunt2/*_FINDINGS.md`; memory `drought-edge-hunt2-8null.md`.
**RESULT: zero deployable drought payers.** Nulls: macro-trend (USDX = the 2014-15 rally in a costume;
bonds drought-NEGATIVE + no BB CFD), metals-RV (gross 0.03R/trade < costs), intl-index momentum
(JPN225 drought-positive but no modern edge + $12K-unfloorable), intl-index RV (4 pairs dead), commodity
seasonality (curve prices the flow; BB softs costs untradeable), calendar equity (TOM dies on carry;
quarter-end nothing), vol-structure (CLOSED FOREVER — BB VIX is spot-pegged, XIV profit was roll-down),
commodity-RV (copper swap -299.74/night; BRENT-WTI killed in verify). PARKED (real but sub-scale):
NatGas Sep-Nov winter-build long; pre-FOMC drift (t~2.0-2.3, +0.033R/trade — too small).

**❌ THE BIG CATCH (bigger than the hunt): the RV spread family's edge was a DRIFTING-BETA ACCOUNTING
ARTIFACT — VERIFIED BY HAND.** The research P&L (`relative_value_hunt.py` + everything parity-locked to
it) books `sp_exit - sp_entry` on the time-varying-beta spread; a real fixed-lot 2-leg position (what
SleeveManager/EAs hold — beta frozen at entry) earns `(A_i-A_ei) - beta_ei*(B_i-B_ei)`. The difference
is an untradeable rebalancing-ghost the z-exit systematically banks. Diagnostic
`research/drought_hunt2/check_deployed_rv_fixed_beta.py` (I re-ran it myself): replicates the published
+67.0R/82%-win EXACTLY, then re-books the SAME 68 trades fixed-lot -> **USTEC-US500 -1.3R / 50% win**;
XAU-WTI +35.5R -> +2.4R; BRENT-WTI +68.1R -> -24.5R. All RV cost gates were gating a P&L that never
existed; the k=2 scaling (147b466) was decided on the inflated ledger. **EXECUTED (user: "go do it
and save it push"): MODULE_RISK_PCT RV_Spread_MR 1.50->0.0 + RV_Spread_XAUWTI 0.75->0.0 (KILLED),
SleeveManager skips RV at risk<=0, deprecated RV EAs + regenerated templates in lockstep (guards
green), engine restarted. RV was FLAT live at kill — $0 damage, the sleeve never traded.** An
independent user-launched session CONFIRMED the artifact (same numbers) before the cut. Memory
`relative-value-spread.md` updated to REJECTED. LESSON (binding): book multi-leg P&L on the POSITION
(entry-frozen hedge), never on the drifting indicator spread — parity must verify MONEY, not signals.

**Also from the hunt (desk follow-ups):** (a) Friday-long: under pessimistic percent-mode swap it looks
flat-to-negative 2011-26 — reconcile vs REALIZED swap on live demo tickets before trusting either number;
(b) EQ_Friday_Long's USTEC leg can never size at $12K (0.25% x 3xATR vs 0.1 min lot = $253) — silently
skips every signal (same class as WTI/GBPJPY floors); (c) durable cost facts: BB softs spreads/swaps
untradeable multi-week, NG short swap ~14%/yr, copper swap kills any multi-day copper leg.

## ❌ 2026-07-02/03 — "H1 COMPRESSION BREAKOUT RUNNER v1.0" (user spec) BACKTESTED + REJECTED
User supplied a full 30-section spec (research/breakout_runner/SPEC.md, verbatim) — tested EXACTLY
as written via workflow: engine build -> 2-lens adversarial engine review (PASSED: independent
re-implementation reproduced all 540 gold trades bit-exact; 60-bar truncation lookahead test = 0
mismatches) -> run fleet -> 2 independent verifiers (0 discrepancies) -> report
`docs/BREAKOUT_RUNNER_BACKTEST.md`. RESULT: gross +366R (3,870 trades, +0.09R/trade = thin momentum
beta) but DIES on costs: CM1 +97R PF 1.06 (inside estimation error), CM2 conservative portfolio
**-131R PF 0.92** ($12K->$8,460, DD -32.9%, 8.1yrs underwater), CM3 -469R. M15 refinement (Version
B) separately rejected (-80R vs matched A; skips the immediate runners -> re-confirms the pullback
null). Robustness = spike-not-plateau (opposite per-symbol gradients = noise). USOIL negative in
ALL 15 cells; US500 14/15. Repeats 4 settled desk nulls internally + the real-spread failure mode
that killed the gold short/NR7. **REJECT — settled; no re-tests/tweak-retries** (memory
`breakout-runner-rejected.md`). Reusable: the honest H1 multi-TF engine (research/breakout_runner/
engine.py) + the spec-frozen->build->adversarial-review->verify campaign shape.

## ⚖️ 2026-07-03 — GATE CALIBRATION AUDIT (user's "too strict" challenge, 9-agent trial) ⭐⭐
Verdict: **MIXED, leaning NOT-too-tight** — full report `docs/GATE_CALIBRATION_AUDIT.md`, evidence
`research/gate_audit/`, memory `gate-calibration-audit.md`. Stack-as-practiced is right (pseudo-
history: passers OOS t=+4.1 vs multi-failers t=-19; 0/~40 rejections ever contradicted vs 2/9
acceptances FALSE; zero false kills — all 6 re-derived kills reproduced, 2 got STRONGER; every
one-notch loosening admits ~145 marginals with 0 held-out winners; dollar asymmetry 15-110x favors
tightness). USER WAS RIGHT on 4 WRITTEN rules (recalibrate): every-block strict-positivity (~60%
false-reject on our OWN modules — use long-train geometry + materiality), short-window regime veto
(cost +2,669R OOS in pseudo-history — floor: >=5yr/>=100 trades to veto, else park), DSR>=0.95
kill line (never passed anything ever — two-tier: screen >=0.50, rank in-grid), 2x-stress as LONE
kill (9/9 solo-failers OOS-positive — solo fail -> park + re-measure). SCARIER, TOO-LOOSE finds
(fix FIRST): **pbf costs WTI at ZERO spread (missing SPREAD_PRICE key; live feed 0.12)**; BTC swap
1.7x + AUDJPY spread ~1.5x under-costed; **short-side SL exits unmodeled at ask** (both live short
stop-outs fired at 3.8x/4.7x spread spikes); the undocumented DSR waiver zone produced BOTH false
passes; grandfathered incumbents flagged lifetime-negative (list needs CUT_MODULES cross-check).
11-item recalibration list + a pre-registered 12-month paper track (ready to switch on).
**EXECUTED 2026-07-03 (user: "go and fix everything and commit and push"):** (a) pbf cost
rebalance — measured BB bar-median FX spreads w/ commission zeroed (AUDJPY was ~1.7x under),
WTI added to SPREAD_PRICE at 0.12 (was silently ZERO; root book unaffected — WTI is live/deep
only), BTC swap to spec, SHORT stop-outs pay one extra median spread (ask-side trigger; new unit
test pins it) => **golden master BASELINE 9: root SumR 4,726.2R (was 4,881.6), PF 1.39 (was
1.41), maxDD -39.9% (was -38.5%), USDCHF_MR -> MARGINAL, all else TRADE**; (b) CLAUDE.md gauntlet
rules recalibrated (money-accounting gate mandatory; block-materiality; regime-window floor;
DSR two-tier + waiver protocol; 2x-solo -> park; kill-scripts-on-disk); (c) edge-research
SKILL.md updated to match (secs 3, 3b, 4.5-6). Deep 26yr ledger regen under the new costs
in flight. Still open from the list: retro money-verify of live acceptances (Friday swap first),
incumbents portfolio-impact review, paper-track switch-on, annual backwards-gauntlet cron.

## 🏛️ ARCHITECTURE LAW (2026-06-29) — PYTHON IS THE BRAIN, MT5 IS ONLY THE HANDS
**User's binding decision:** ALL strategy/signal/portfolio/risk/filter/regime/sizing/selection/analytics logic stays in
**Python**. MT5 does ONLY bridge work: receive commands from Python, send orders, modify SL/TP on command, close on
command, report account/position/order/market status back. **Do NOT rebuild strategy logic in MQL5.** Reason: duplicating
logic in EAs = two systems that drift = the whole parity-debugging tax. Backtest is Python → live must be Python.

**STATUS: this architecture ALREADY EXISTS and is the live path.** `src/execution/` + `run_portfolio_live.py`:
- `mt5_client.py` = the "hands" — thin wrapper over the **`MetaTrader5` pip package** (installed v5.0.5735). Python calls
  `order_send` / `positions_get` / `copy_rates_*` / `close_position` directly. NO EA needed for execution.
- `portfolio_engine.py` (LivePortfolioEngine) + `src/strategy/portfolio_live.py` (`evaluate()`) = the "brain".
- `run_portfolio_live.py` — entry. `--mode dry-run|demo`, demo-only safety abort, single-instance mutex, magic **990001**.
- `live_config.py` already says it verbatim: "Python is the single source of truth; MT5 is only a broker terminal / pipe."

**THE MQL5 STRATEGY EAs ARE NOW DEPRECATED** (magic `26xxxxxx`, `VPS_Migration_Package/`). They were a PARALLEL track for
the (cancelled) VPS; they duplicate Python logic and are the source of the parity pain. KEEP for reference, do NOT extend.
The live engine is the Python one. (`mql5-parity` skill / EA-drift-guard now apply only to legacy, not the live path.)

**✅ BLACKBULL BROKER PARITY — CONFIRMED (2026-06-30).** Official broker = `BlackBullMarkets-Demo` (login 912225,
$12K, 1:500, USD). Ran the WHOLE main book on BlackBull data vs the canonical backtest (`run_mt5_backtest.py
--data-dir data/mt5_broker_blackbull`; puller + compare scripts in scratchpad). Result on all 3 axes — see
`docs/BLACKBULL_PARITY_REPORT.md`:
- **Data parity PERFECT**: BlackBull H1 closes vs canonical, close corr ≥ 0.99995 / mean abs %diff < 0.09% on all 8
  symbols → BlackBull feeds the exact prices the book was built on.
- **Edge parity PERFECT**: PF 1.62 (BB) vs 1.61 (canon), win 23.7% vs 22.9%, avgR 0.478 vs 0.482. Every symbol
  net-positive. Per-MODULE PF spread is date-window/regime driven (BB's longer per-symbol history samples more drought),
  NOT data error (bars match at corr ≈ 1.0).
- **Cost gate PASS**: re-costed BB ledger with BB's actual live spreads (2–6× wider than modeled on FX, but stops ~1 ATR)
  → PF only 1.62 → 1.58 (with comm) / 1.60 (Standard). Edge intact.
- History depth limit: US500 BlackBull H1 only 2024-08+ (~1.8y, thin sample); others 2013–2019 starts (deep).
- Carry swaps live-confirmed (AUDJPY/GBPJPY/USDCHF positive; NZDJPY/CADJPY drop); WTI min-lot 1.0 but a MICRO 1-barrel
  contract on BB → sizes fine at $12K, NOT dormant (corrected 2026-07-01, see the LIVE-VERIFIED FLOOR RE-RUN block below).
- NEXT: demo run (`--mode demo`) to place first real demo orders + bank the live track record. Run on the laptop 24/5
  (Conservation Mode capped at 80% — VPS only needed for real money).

**✅ LIVE ON DEMO (2026-06-30) + the honest $12K capital-floor caveat.** Engine went live on BlackBull demo
(`--mode demo --poll 30`): placed 4 carry positions (AUDJPY/NZDJPY/CADJPY/USDCHF) + EURUSD_MR filled; running in the
user's own terminal window via `START_ENGINE.bat`. **$12K runs the book and captures the edge — but it is at the floor
for the INDEX longs, and that is a broker min-lot limit, NOT the strategy.**
- **The line:** "$12K is enough" = the EDGE travels and **~91% of the book's trades size clean** (the measured
  broker-floor number). FX / carry / gold / EURUSD-MR all size fine (0.01 broker min lot). It was NEVER a promise that
  *every* module clears *every* signal.
- **The exception (= the ~9%):** the index longs (NAS100/USTEC, US500) have a broker **min lot of 0.10 = 10× the FX
  0.01**. At 0.10% risk on $12K the math wants ~0.08 lot, which rounds **below** 0.10 → the engine **rejects** it (logged
  as `REJECT computed lot 0.08 < broker min 0.1`). Correct + safe reject, NOT a bug — it's lot granularity, the same
  class as the GBPJPY-carry and XAU-WTI-RV floors already documented.
- **Worked example (why the user saw "only EURUSD"):** THREE different reasons stacked, only one about money —
  **gold** silent = D1 **downtrend gate** (NOT capital); **USTEC** = capital floor (0.08 < 0.10); **EURUSD** filled (FX
  0.01 min, 0.42 lot); **carry x4** open. Two unrelated causes, easy to conflate.
- **Fix = capital, not code:** ~**$15K** clears USTEC, **$20K** clears the index floors comfortably (fits the iron rule:
  start small, test a withdrawal, *then* scale). **Will NOT** bump the index modules' risk% to force the lot over 0.10 —
  that's a real risk increase on those modules and breaks the calibrated map (the live-weight fiddling already proven
  overfit). For the demo it's cosmetic; ignore it.
- **Visibility shipped:** `src/strategy/market_gates.py` (`gate_summary`) now logs a one-line GATE status each bar so the
  "why am I standing aside" is explicit, e.g. `GATES | gold: DOWNTREND (longs off; close<EMA200 4016/EMA200 4353) |
  Nasdaq: uptrend armed | S&P: uptrend armed`. So the log shows BOTH reasons: the GATE line (trend) and the REJECT line
  (lot floor). Wired into `portfolio_engine.evaluate_and_act`; LOCAL/uncommitted; needs an engine restart to load.

**🔧 LIVE-VERIFIED FLOOR RE-RUN (2026-07-01) — corrects the block above.** Ran the floor calc against LIVE BlackBull
specs at the real equity ($12,034), not the stale Jun-28 `capital_floors.csv` (which used PRE-risk-tune weights).
Scripts: scratchpad `blackbull_floors.py` (per-module %clean at live equity) + `wti_spec.py` (full WTI contract + real
ATR stop). Findings that **supersede the framing above**:
- **Book-wide: 93.1% of all trades size cleanly at $12,034** (→ $15K 95.1%, $20K 96.8%, $25K 98.0%). Close to the ~91%
  estimate but computed on live BB tick values + the live risk-tuned `MODULE_RISK_PCT`.
- **USTEC_NR7_Short is NOT the binder anymore.** The earlier note quoted a stale **0.05%**; the live risk-tuned map runs
  it at **0.10%**, so its floor halved and it clears **92.5%** at $12K (only the widest-stop ~7.5% floor). The USTEC the
  user saw rejected was one of that wide-stop tail, not a systematic block.
- **The real capital-hogs are the two GOLD modules** — `XAUUSD_InsideBreakout` 70.7% clean, `XAUUSD_EMA20_Reclaim` 81.8%
  — BUT both are **gated OFF by the D1 downtrend right now**, so moot. Caveat: those stops are from the ~$2K-gold
  backtest era; at **$4K gold today the dollar-stops are ~2× bigger**, so the real gold floor is HIGHER than the table
  shows — when gold flips bullish, ~20–30% of its trades will floor at $12K. That's the one genuine "want more capital"
  item, and only when gold re-arms. Everything else (US500, FX, BTC, USTEC_reclaim/ORB) clears ~100%.
- **WTI is NOT capital-dormant on BlackBull — the old "needs ~$50K" note was a bigger-contract assumption.** BB's WTI is a
  **micro 1-barrel contract**: `trade_contract_size=1.0`, `$/pt/lot=$1.00`, `min_lot=1.0`, `margin≈$0.70/lot`. A live
  Donchian-55 2×ATR14 stop = ~$1.08, so 1.0 lot risks ~$1 vs a $60 budget → sizes cleanly (budget wants ~55 lots).
- **BUT WTI won't trade in the live Python engine regardless — it's NOT wired into `portfolio_live.evaluate()`.** The
  `BUILDERS` list (portfolio_live.py:28-42) has no WTI signal generator (nor an ORB builder). WTI is in `MODULE_META`
  (so its data is refreshed each bar) and has an MQL5 EA (deprecated track), but the Python BRAIN emits no WTI signal.
  So the live single-symbol book actually traded = the 12 BUILDERS, a SUBSET of the backtest book (no WTI, no ORB).
  → To make crude drought-insurance live in the Python engine: add a `build_wti_trades()` to BUILDERS + backtest-parity
  it + re-baseline. NOT done (user's call). Same gap likely applies to the ORB indices modules.
- **Still genuinely capital-gated at $12K:** `RV_Spread_XAUWTI` (~$22K, gold leg over the tight z-stop) and the
  **GBPJPY carry leg** (0.06% rounds below 0.01 lot; other 4 carry pairs fill). These are the only true "$12K too small".

**✅ BROKER-SYMBOL MAP — BUILT + LIVE-VERIFIED (2026-06-29).** `BROKER_SYMBOL_MAP` in `src/execution/live_config.py`
(canonical `.a` → MEX `.ecn`/`US500`/`UT100`/`BTCUSD`/`USOUSD`); `to_broker()` applied INSIDE `mt5_client.py` at every
inbound-symbol boundary (`symbol_info`/`tick`/`rates_range`/`closed_bars`/`positions`/`send`). The brain (engine,
strategy) is UNCHANGED — still speaks canonical; only the hands translate. Switch brokers again = edit that one map.
- Verified on the live MEX demo: **10/10 symbols resolved** with real quotes; **`run_portfolio_live.py --mode dry-run
  --once` ran a full cycle clean** (connect→reconcile→refresh all single-symbol modules→evaluate→exit, equity $11.88K).
- `portfolio_engine.SYMBOLS` now skips **composite** placeholders (`"US500/USTEC"`, the Carry basket, RV pairs) — those
  multi-leg SLEEVES need dedicated handling the single-symbol order path doesn't do; they're NOT live-tradeable via this
  engine yet (broker-agnostic limitation, pre-existing). Core single-symbol book trades fine.
- DONE (2026-06-30): all 3 multi-leg sleeves wired into the live Python engine + dry-run verified on MEX.

### 🔌 LIVE SLEEVE WIRING (2026-06-30, ✅ DONE) — Carry/Friday/RV now trade live (demo)
**What shipped (Python brain, single source of truth — the deprecated MQL5 sleeve EAs are NOT used):**
- `src/strategy/sleeves_live.py` — PURE decision logic (no MT5): Friday trigger + ATR risk-unit, RV rolling-beta/z
  (`rv_compute`/`rv_entry_side`/`rv_should_exit`/`rv_gap`), beta-neutral 2-leg sizing (`rv_leg_lots`/`rv_leg_sides`),
  sleeve specs (FRIDAY/CARRY/RV_SPECS) + `risk_pct()` → `MODULE_RISK_PCT`.
- `src/execution/sleeve_manager.py` — `SleeveManager`, a per-cycle state machine (position-aware, magic-tracked,
  dry-run/demo-aware). Friday: enter when latest D1 is Friday (≤30h window + in-proc same-Fri guard + position dedupe),
  72h time-exit. Carry: reads `Common\Files\crude_stress.flag` (calm0→hold 5 longs / stress1|missing|>7d-stale→flatten,
  fail-safe OFF). RV: acts once per new D1 bar; flat & |z|≥entry→open both legs beta-neutral; in-position→close BOTH on
  z-revert/|z|≥3.5/held≥40 D1-bars. Naked-leg unwind if B fails after A.
- `portfolio_engine.py` — calls `self.sleeves.run()` after `evaluate_and_act()` (run_once + loop); `manage_timeouts`
  now SKIPS `SLEEVE_MAGICS` (RV's 40 is TRADING DAYS, would be mis-read as 40h).
- BUILDERS also gained EURUSD_MR + USDCHF_MR (single-symbol) earlier → live single-symbol book = 12 modules.
- **Parity proof:** `tests/test_sleeves_parity.py` (4) — the live RV machine reproduces research `rv_trades()` EXACTLY
  across 3 param sets; causal-rolling-z invariant; Friday-only-on-Fridays; beta-neutral identity. Full suite **74 passed**.

**Dry-run on MEX (2026-06-30, $11,900 demo) — verified + 2 HONEST CAPITAL FLOORS (correct, safe rejects, NOT bugs):**
- Carry fired (flag calm): opened 4/5 pairs; **GBPJPY rejected** — 0.06% rounds below 0.01 min lot at this equity.
- **XAU-WTI RV cannot size at $11.9K**: gold 0.01 lot over the tight 0.5-z stop risks ~$165 = 1.4% > the 0.75% target,
  so it rejects rather than oversize. Needs **~$22K equity** to place even one leg. USTEC-US500 RV sizes fine
  (sim: 0.03 short UT100 / 0.19 long US500, beta-neutral). → engine stays flat on XAU-WTI until equity grows.
- Friday is sized by the H1-ATR14 unit with NO hard stop (faithful to the backtest r=ret/atr convention) → real 3-day
  swing risk is a few % per trade, not 0.50%. By design; just know it runs hot.
- KNOWN nuance: Friday fills land near Fri-close / Mon-open depending on when the D1 bar closes vs index trading hours.

**LIVE == BACKTEST sizing/book fix (2026-06-30):** the live engine was sizing single-symbol modules off the STALE
`reports/risk_allocation.csv` (pre-risk-tune) instead of `MODULE_RISK_PCT`, and the live BUILDERS still emitted 3 CUT
modules (GBPJPY_Long, BTC_EMA50_Long, BTC_PDL_Sweep_Long via build_btc_trades/gbpjpy_long). FIXED both:
`portfolio_engine.risk_for()` + `run_portfolio_live` now resolve from `MODULE_RISK_PCT` (CSV is fallback only), and
`portfolio_live.evaluate()` filters `CUT_MODULES`. 23 modules re-sized to the calibrated map (mostly UP — e.g.
BTC_H4PDH2_Short 0.39→2.0, USDJPY_Short/BTC_D1Bear 0.5→1.0; ORB/MR/WTI modules that were defaulting now correct).
Guard: `tests/test_live_book_matches_backtest.py` (risk parity + CUT exclusion). Total live book risk is now meaningfully
higher than before — it matches the OOS-validated backtest weights, but watch the first live runs.

---

## ⭐⭐⭐ MAIN PORTFOLIO — LOCKED 2026-06-29 (PRUNED + RISK-TUNED) ⭐⭐⭐
**The canonical book = momentum/MR engine + crude short + Friday-long + carry + RV(USTEC-US500) + RV(XAU-WTI).**
Locked to git `master`. Headline on Dukascopy deep history (2000-2026, 26.4 yrs), $12K start, per-trade dollar
curve with broker max-lot realism (`research/new_portfolio_dollar_curve.py`).

**PRUNE 2026-06-29 (leave-one-out):** CUT 4 laggards — `GBPJPY_Long` (outright drag), `USDJPY_MR_DipFade_Long`,
`BTC_PDL_Sweep_Long`, `BTC_EMA50_Long` (neutral). KEPT `WTI_Donchian55_Short` (removing it deepens the drought
DD 10.6pp — it's the drought hedge, NOT a laggard). Coded as `DROP` set in new_portfolio_dollar_curve.py.

**RISK-TUNE 2026-06-29 (drawdown-based re-weighting, "tamed"):** re-sized 13 modules by drawdown (buff smooth /
nerf bumpy), RV spreads tamed to 0.75% (not the 2% test). **OOS-VALIDATED**: Sharpe 1.05→1.29 in BOTH 2000-2017
AND 2018-2026 (not a regime artifact). Applied to `module_meta._CALIBRATED_RISK_PCT` + curve + the 7 deployment EAs
(drift guard 12/12 green). Lesson: weight by DRAWDOWN (persistent), NEVER by return (noise).

| | PRUNED (pre-tune) | **RISK-TUNED (tamed, current)** |
|---|---:|---:|
| Realistic final ($12K→) | $399.1M | **$608.6M** |
| Realistic CAGR | 48.4% | **50.8%** |
| **Sharpe** | 1.05 | **1.29** |
| Max drawdown | −65.1% | **−47.8%** |
| Drought (2013-17) DD | −38.3% | **−32.1%** |
| Profit factor | 1.35 | 1.35 |

The honest anchors: **~51% CAGR, −48% max drawdown, Sharpe 1.29** (carry = ~0.30% monthly overlay, not in this $
curve). Dollar figure assumes a 2000 start, surviving −48%, near-perfect fills — live will be lower; start small.
**SCOPE:** module_meta + curve + 7 deployment EAs synced (drift guard green). Golden master `pbf` unchanged (Book C ref).

---

## 🔧 MT5 ↔ PYTHON FULL-PARITY EA BUILD (2026-06-29, IN PROGRESS)
**User decision: "make my MT5 match bit by bit with Python" → FULL PARITY (all 8 missing EAs + BTC fix).** VPS is being
cancelled, so the package must run the WHOLE locked book. Authoritative live roster = `MODULE_META` − `CUT_MODULES`
+ sleeves; risk source of truth = `module_meta.MODULE_RISK_PCT`; signal source of truth = the curve
(`new_portfolio_dollar_curve.py`) + `portfolio_backtest_full.py` (pbf) for the core modules.

**Coverage at audit:** 8 modules had a correct EA; **gaps = BTC_H4PDH2 risk + 8 modules with NO EA.**

**BUILD LIST (specs — all stops use simple-MA PyATR, entry = next bar OPEN, parity with fast_sim/sim):**
1. **BTC EA fix** (modify `BTC_H1_D1_Stacked_Portfolio_EA.mq5`): split single `RiskPercentPerModule` → per-module
   risk inputs. Momentum=1.00, D1Bear=1.00, **H4PDH2=2.00**, (EMA50/Sweep cut=off). Pass risk into SendLong/SendShort.
2. **EURUSD_MR_DipFade_Long** → add as **Module 2** to `EURUSD_FailedNR7_Short_EA.mq5` (restructure to M1/M2). risk **1.079**,
   side +1, magic 26230402. Sig: |d1_slope50|<0.10 (flat) & hour∈[16,23] & 3 consecutive down H1 closes. stop=1.5·ATR14, RR2, hold24h, overlap.
3. **USTEC_Reclaim_NR7_EA** (NEW, magic base 26260200): M1 **USTEC_D1EMA50_Reclaim** risk 0.10, +1, RR6, hold0 —
   sig d1_close>d1_ema50 & (low≤ema20 & close>ema20 & close>open) & hour∈[8,18], stop=max(1.25·ATR14). M2 **USTEC_NR7_Short**
   risk 0.10, −1, RR7, hold0 — sig prev-D1-was-NR7 & low<prevD1low & close<open, stop=max(1.25·ATR14).
4. **USDCHF_MR_StretchFade_Short_EA** (NEW, magic 26260300): risk 1.00, −1, RR2, hold12 — sig d1_close<d1_ema50 &
   hour∈[16,23] & close>ema20+2.5·ATR14. stop=1.5·ATR14.
5. **WTI_Donchian55_Short_EA** (NEW, magic 26270005): risk 0.50, −1, RR2, hold0, H1 — sig close<Donchian55-low(roll55 low,shift1).
   stop=**2.0·ATR14** (k=2). Symbol = broker crude CFD ("WTI").
6. **Equity_Friday_Long_EA** (NEW, magic 26270006): risk 0.50, +1. Enter long on last H1 bar of FRIDAY (≈ Fri D1 close),
   hold over weekend, exit at next-trading-day (Mon) close. Size to 1·D1-ATR14 = risk unit (no hard SL; time exit). Attach US500.a + USTEC.a.
7. **RV_Spread_USTEC_US500_EA** → copy `outputs\` → package, retune `RiskPercent 0.25→0.75`. magic 26270008. (logic already parity-built.)
8. **Carry_Long_EA** (NEW, magic 26270007): 5 long pairs AUDJPY/GBPJPY/NZDJPY/CADJPY/USDCHF @ **0.06%** each; hold for swap
   while CALM (reuses crude_stress flag = 0 → ON), flatten on risk-off flag. NOTE: Python carry = monthly-return OVERLAY (not
   trade-discrete) → "parity" here is STRUCTURAL (hold-for-swap when calm), documented in the EA header.
9. **Indices_ORB EA**: flip the "NOT DEPLOYED — parity test only" header → live-ready (risk 1.00 already correct).
10. **Drift guard** (`tests/test_ea_source_parity.py`): add risk-% checks for every new/modified EA + BTC per-module split.

**COMPILE+TEST INFRA:** terminal `C:\Program Files\MetaTrader\terminal64.exe`; data folder
`C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844` (compile target = `…\MQL5\Experts`);
compiler = `metaeditor64.exe /compile`. Headless tester = `reports\mt5_headless\run_all.ps1` (ini scaffolds already exist
for the MR EAs). Includes used by every EA: `PortfolioRiskOverride.mqh`, `TradeCostLogger.mqh`, `Trade/Trade.mqh`.

**PROGRESS:** [x] 1 BTC split  [x] 2 EURUSD_MR  [x] 3 USTEC  [x] 4 USDCHF  [x] 5 WTI  [x] 6 Friday  [x] 7 RV-MR
[x] 8 Carry  [x] 9 ORB header  [x] 10 drift guard (31/31 GREEN)  [x] **COMPILE — 14/14 locked-book EAs, 0 errors /
0 warnings**  [x] **PARITY — drift guard 31/31, 0 drift**. ✅ DONE 2026-06-29. Every locked-book EA in
`VPS_Migration_Package\MQL5\Experts\` now has a FRESH `.ex5` beside its `.mq5`.
SECURITY: VPS off-limits (user cancelling); local recompile authorized; **live terminal was RUNNING (terminal64
PID 9740) and was NOT touched** — compiled the repo `.mq5` IN-PLACE with `/include:` pointed at the MT5
`...\F762D69...\MQL5` root (resolves Trade/ + custom includes), so `.ex5` landed in the repo and the deployed live
EAs were left exactly as-is.

### ⚠️ DISCOVERY 2026-06-29 — existing MT5 EAs diverge from the curve (✅ RESOLVED below)
The MT5 data folder (`…\Terminal\F762D69…\MQL5\Experts`) ALREADY HAS source+ex5 for the "missing" sleeves, built
2026-06-27/28 (pre-risk-tune), never committed to the repo: `WTI_Donchian55_Short_EA`, `Equity_Friday_Long_EA`,
`Carry_Long_EA`, `RV_Spread_USTEC_US500_EA`, `EURUSD_MR_DipFade_EA`, `USDCHF_MR_StretchFade_EA`,
`USDJPY_MR_DipFade_EA`, `USTEC_H1D1_EMA20_Reclaim_EA`. The memory notes ("deployed …_EA") were TRUE; source just
wasn't in git.
**KEY DIVERGENCE:** the deployed **WTI EA is CREDIT-STRESS-GATED** (`StressOn()` reads crude_stress.flag; shorts only
when FRED Baa spreads widen, fail-safe ON) — and the deployed **Carry is calm-gated** — the complementary
"stress→crude arms / calm→carry collects" design (commodity_drought_hunt.py + CARRY_SLEEVE_FINDINGS.md). BUT the
LOCKED-portfolio curve `new_portfolio_dollar_curve.py crude()` models WTI **ALWAYS-ON** (no stress gate) and treats
carry as a separate overlay. So the $608M/Sharpe-1.29 locked backtest ≠ the deployed sleeve behavior. My from-scratch
rebuilds matched the CURVE (always-on), so adopting them would DELETE the deployed stress gate.
**FINAL RESOLUTION (2026-06-29) — REVERSED the earlier "Option A".** The literal user directive is *"match bit by
bit with Python."* The Python that produced the locked headline ($608M / Sharpe 1.29 / −48% DD) is
`new_portfolio_dollar_curve.py`, where crude/WTI is **ALWAYS-ON** (no stress gate) and carry is a calm-gated overlay.
→ Adopting the deployed STRESS-GATED WTI would make the EA *diverge* from the backtested curve, i.e. violate the
directive. So the canonical package = **MY from-scratch, curve-faithful rebuilds** (always-on WTI, calm-gated Carry),
which already pass the drift guard 31/31 and are now compiled. The deployed terminal's stress-gated WTI is a *more
conservative live overlay* (trades crude only when FRED Baa credit spreads widen) — a legitimate personal risk choice,
but NOT the bit-by-bit backtest. It is preserved untouched in the live terminal; the user can keep it as an overlay or
swap in the always-on `.ex5` if they want the package to mirror the curve exactly.

**WHAT SHIPPED (the repo `VPS_Migration_Package\MQL5\Experts\` is now the source of truth):**
- 14 locked-book EAs, each `.mq5` + a FRESH `.ex5` (compiled 0/0 this session). Coverage = every live module
  (MODULE_META − CUT_MODULES + sleeves). Risk%/RR parity = drift guard 31/31, 0 drift.
- KEPT my versions: `USTEC_Reclaim_NR7_EA` (current `USTEC_D1EMA50_Reclaim` + `USTEC_NR7_Short`; the deployed
  `USTEC_H1D1_EMA20_Reclaim_EA` is STALE), `BTC_H1_D1_Stacked` (per-module risk split, H4PDH2=2.0), `Indices_ORB`
  (live header), `EURUSD_MR_DipFade_Long_EA`, `USDCHF_MR_StretchFade_Short_EA`, `WTI`(always-on), `Friday`, `Carry`
  (calm-gated), `RV_Spread_USTEC_US500`, `RV_Spread_XAUWTI`.
- Deployed-folder leftovers that are STALE / CUT and should NOT be attached to charts: `USTEC_H1D1_EMA20_Reclaim_EA`
  (superseded), `USDJPY_MR_DipFade_EA` (CUT module), `XAUUSD_Donchian20_Short_EA` (gold short REJECTED on cost).

**REMAINING (user's call — touches a LIVE/running terminal, so NOT done by Claude):** to actually RUN the bit-by-bit
book locally post-VPS, copy `VPS_Migration_Package\MQL5\{Experts,Include,Profiles\Templates,Scripts}\*` into the MT5
data folder and run the setup script. Only attached EAs trade; mind the stale/cut leftovers above so nothing
double-trades. Headless trade-count reconciliation (`reports\mt5_headless\`) needs the terminal CLOSED — still open.

### 🧩 DEPLOY-TEMPLATE PARITY (2026-06-29) — the setup chart now matches Python
Discovered the EA `.mq5` defaults were parity-verified but the **`.tpl` deploy templates were never checked** — and a
template silently overrides the EA default. Found `EURUSD_FailedNR7_Short_EA.tpl` baking `RiskPercent=1.0` over the
locked **0.70** (real deploy bug). Fixed the whole layer:
- **`VPS_Migration_Package/generate_setup_templates.py`** — generates all 16 deploy templates with risk%/RR baked
  STRAIGHT FROM source (`MODULE_RISK_PCT` + pbf RR), not hand-typed. 16 charts (14 EAs; ORB + Friday each ×2 indices).
- **`tests/test_template_parity.py`** — new drift guard: 36 checks, deploy `.tpl` baked values == source. **36/36 GREEN.**
  Full suite `test_ea_source_parity` + `test_template_parity` = **67 passed.**
- **`Setup_Strategy_Charts_For_VPS.mq5`** — REBUILT for the real 16-chart book (correct EA names incl. `USTEC_Reclaim_NR7`,
  per-chart TF [ORB=M15, rest=H1], cut modules removed, risk-override CLEARED by default = per-module Python weights).
  Compiles 0/0. **`README_VPS_MIGRATION.txt`** rewritten with the full deploy map.
- All generated in the REPO package (live terminal untouched). Deploy = copy package + run the setup script.

### 🔁 BROKER MIGRATION → MEX ATLANTIC (2026-06-29) — symbols remapped
User switched brokers: **ICMarketsAU-Demo (`.a`) → MEXAtlantic-Demo (login 90478107, Hedge, $12K).** This broke every
symbol (IC `.a` is dead on MEX), which is why the headless test failed on USATECH.IDX/crude. Pulled MEX's real symbol
list via the in-terminal `Export_All_Broker_Symbols` script (`MQL5/Files/broker_symbols.csv`, 683 symbols). **Full
coverage confirmed — nothing dropped.** Verified symbol map (FX/gold = `.ecn`; indices/crypto/oil = NO suffix):

| book | MEX | | book | MEX |
|---|---|---|---|---|
| EUR/USD/CHF/JPY/AUD/GBP/NZD/CAD-JPY | `*.ecn` | | US500 (S&P cash) | `US500` |
| XAUUSD | `XAUUSD.ecn` | | USTEC / Nasdaq cash | `UT100` ("US Tech 100") |
| BTCUSD | `BTCUSD` | | WTI crude | `USOUSD` ("US Oil Spot") |

Remap applied to: EA symbol defaults (`Carry` 5 pairs, `JPY_ThreePair` 3 syms, `RV_USTEC_US500` SymbolB=`US500`,
`RV_XAUWTI` SymbolB=`USOUSD`), the `generate_setup_templates.py` SPEC → **16 templates regenerated**, the setup script's
16 chart symbols, and `README_VPS_MIGRATION.txt`. Recompiled the 4 changed EAs + setup script **0 errors**; both parity
guards still **67 passed** (symbol remap doesn't touch risk/RR). Python side UNCHANGED (backtests run on IC/Dukascopy
history; only LIVE deploy symbols changed). NOTE: the deployed-terminal Experts copies are still partly old — final step
is to copy the package into the terminal + run the (read-only-blocked) setup script; user runs it.

---

_Last updated: 2026-06-28. Two parallel tracks: (1) LIVE demo engine, (2) liquidity-sweep RESEARCH (CLOSED/REJECTED). Latest work: DROUGHT HUNT — brute-force found a validated GOLD SHORT drought-filler (see next section); preceded by verified broker specs + capital floors, the 26-yr DEEP institutional report + MT5↔Python reconciliation, and the $20K IC backtest._

## 31-AGENT FULL AUDIT + EA SYNC (2026-06-29) ⭐⭐
Ran a 31-agent background workflow (risk audit + edge hunt + code review + deep web research; ~2M tokens,
report = `tasks/w8bntpiak.output`, 113k chars). Verified the critical findings against the actual files myself.
- **LIVE EA STALENESS — FIXED LOCALLY THIS SESSION** (in `VPS_Migration_Package/MQL5/Experts/`):
  US500 NR7-short EA `M2_RiskPercent 0.17 → 0.085`; gold EMA20-reclaim EA `M2_RewardR 7.0 → 8.8`. Both were
  stale vs the Python source of truth (`module_meta.py:89` = 0.085; `portfolio_backtest_full.py:724` = 8.8).
  **USER must recompile (MetaEditor) + redeploy to VPS. Parity re-verify (MT5 tester) STILL PENDING.**
- **OVERRIDE FILE — USER VPS CHECK (off-limits to Claude):** `VPS_Migration_Package/Common_Files/portfolio_risk_percent.txt
  = 0.5000` EXISTS; via `PortfolioRiskOverride.mqh` it forces a FLAT 0.5% on every EA and IGNORES the per-module
  drawdown-parity weights → INVERTS sizing (weak shorts up 6-10×, strong sleeves down) IF deployed/active on the VPS.
  Only the user can confirm deploy state + intent. Single biggest live-capital question.
- **STATISTICAL REALITY (accept — cannot be tested away):** edge deflates avgR 0.41 → ~0.33-0.35 (multiple-testing
  over ~72k+ configs); ~5-7 effective edges (14/21 fail DSR<0.95); the "2025-26 forward holdout" is CONTAMINATED
  (all 21 modules built 2026-06-23..27, RR hand-tuned to the same window); drought is ~7 YEARS underwater (depth -56%
  + 87-month duration). Consistent with the edge-concentration + risk-sizing-drought-stress memory.
- **CONFIRMED code items NOT auto-applied** (would change source-of-truth + break golden master → need a deliberate
  re-baseline, all LATENT/low-impact): `portfolio_equity` entry/exit tie-break inverted vs its comment (~1.99%
  equity-path shift, `:861-862`); `load_h4` omits BTC_DIR so BTC_H4PDH2_Short is dormant (matches the "BTC H4 not
  found" warning, `:101`); H4-bear filter `close.shift(1)` extra lag.
- **2 GENUINE NEW EDGES to test** (everything else = momentum costume / rejected): (1) **XAU-WTI beta-neutral spread
  MR** — independently reproduced, BOTH legs net-profitable (mechanical proof it's NOT a gold-long costume); FIRST fix
  the confirmed lookahead bug in `research/relative_value_hunt.py:45-58` (add `exec_shift=1`) then re-test, then 2-leg
  real-spread tester. (2) **Cross-sectional yen-neutral carry** — base carry passed the real-swap gate; new gate = IC's
  TWO-SIDED swap (the short-funding leg is untested).
- **Sizing brute-force settled (this session):** per-module reallocation is OVERFIT (DD-parity wins OOS); only lever
  is the GLOBAL risk scale. Scripts: `research/risk_size_optimizer.py`, `drought_stress_test.py`, `drought_risk_dial.py`,
  `worst_regime.py`. Worst regime = low-vol chop (2004-06, 2011-17); ~15-25% odds next 1-2yr (macro currently
  anti-drought: VIX ~17, sticky inflation, hawkish Fed).
- **NEXT:** (a) ✅ DONE — RV "lookahead fix" + XAU-WTI verified (see below); (b) ✅ DONE — EA parity re-verified (see below);
  (c) USER (unchanged): override-file check on VPS + recompile/redeploy the 2 fixed EAs.
  (d) ✅ DONE — XAU-WTI cost gate PASSED + edge KEPT (registered); (e) ✅ DONE — built the EA-drift guard.

### Verification results (2026-06-29 cont.)
- **(a) RV / XAU-WTI — VERIFIED, with a twist.** The audit's recommended "lookahead fix" (next-bar `exec_shift=1`)
  is ITSELF a lookahead on close-only legs (banks the post-z-stop reversion bounce): it inflated every spread 2-5×
  and flipped losers→winners (XAU-WTI z>2.0: −5.8R→+170.8R). REJECTED + reverted (`research/relative_value_hunt.py`,
  shift=0 reproduces the prior doc EXACTLY, so the deployed USTEC-US500 edge is UNAFFECTED). Agent "edge #1" =
  **XAU-WTI spread**: under the honest market-on-close model it survives ONLY at z≥3.0 — n=33, 82% win, +35.5R full,
  +12.7R drought, DSR 0.57, gold-corr +0.10, BOTH legs positive (long +21.7R / short-gold +13.8R@91%) → genuine
  market-neutral edge, NOT a gold-long costume; uncorrelated to deployed USTEC-US500 spread (+0.08). BUT thin
  (~2.4 trades/yr), works only at z≥3.0, SAME family as deployed. STATUS: validated deploy-CANDIDATE, gated by the
  real-spread cost test — NOT deployed, no EA. Writeup updated: `research/RELATIVE_VALUE_FINDINGS.md`, mem [[relative-value-spread]].
- **(b) EA parity — BOTH CONFIRMED, no re-run needed.** US500 risk 0.17→0.085 is RISK-only (lot size, not which
  trades fire) → parity unchanged by definition. Gold RR 7.0→8.8: the TERMINAL .ex5 was ALREADY 8.8 (Jun 27 04:38);
  the Jun 28 headless report records the tester USED M2_RewardR=8.8 (stale-.set risk resolved), and reconciliation
  = MATCH (MT5 4646 vs Py 4436, +4.7% count; 16.2% vs 18.0% win, −1.8pt). Python source confirmed: gold M1=RR7.0,
  M2=RR8.8 (pbf lines 706/724). The fix I applied was to the VPS_Migration_Package DEPLOYMENT copy (was stale 7.0);
  local terminal + Python were already correct. NOTE: did NOT launch a headless run — terminal is open + live-broker
  connected; harness uses ShutdownTerminal=1 which would close the user's live terminal.
- **(d) XAU-WTI KEPT (user: "if the edge is real we keep them all").** COST GATE PASSED (`research/rv_xauwti_cost_gate.py`):
  cost-immune $0.25→$1.50 (stays +35.x R, both legs +ve). REGISTERED `src/strategy/module_meta.py` → `RV_Spread_XAUWTI`
  (XAUUSD/WTI, 0.10%, metadata-only EA-only sleeve, golden master untouched). **EA BUILT + COMPILED 0/0 + PARITY-VERIFIED**:
  `RV_Spread_XAUWTI_EA.mq5` (magic 26270009; clone of deployed RV_Spread_USTEC_US500_EA; attach to GOLD chart, SymbolB=broker
  WTI; |z|>=3.0). `research/rv_xauwti_verify.py` regenerates 33/81.8%/+35.5R/+12.7R exactly. In terminal Experts + VPS package
  + outputs/; in the drift guard. ONLY gate left before live = live-terminal cost confirm on broker XAUUSD+WTI; deploy = user's VPS call.
- **(e) EA-DRIFT GUARD built — `tests/test_ea_source_parity.py`.** Deterministic pytest diffing every deployment EA's
  risk%/RR vs source-of-truth (risk→MODULE_RISK_PCT live; RR→pbf sim() regex). 11 checks, all green; proven to catch
  both pre-fix bugs (US500 0.17 vs 0.085; gold RR 7.0 vs 8.8). Runs in the pre-push hook → drift can't silently reach
  live again. This is the cheap mechanical net (recall, not judgment) the audit proved is the agents' real value.

## EDGE STRUCTURE — the book is ~3 edges, not 21 strategies (2026-06-28) ⭐
Classified the live book by UNDERLYING EDGE (`research/portfolio_edge_structure.py`, writeup
`PORTFOLIO_EDGE_STRUCTURE.md`). **MOMENTUM = 15 modules, 89% of trades, ~95% of P&L, −409R = 96% of the
2013-17 drought bleed.** Mean-reversion 4 (9% trades), sweep 2. The momentum block is ~5 recipes re-skinned
across instruments ("same strategy, different costume"). The book is **instrument-diversified but NOT
edge-diversified** → a momentum-hostile regime droughts all 15 at once; the 7-yr drought is STRUCTURAL.
**Research filter for every future idea: new EDGE or another momentum costume?** (a costume can't help the
drought). This is why the diversification campaign hit nulls and why the crude crash-short (a 2nd edge) helped.

## ✅ COMBINED PORTFOLIO TEST — the campaign IMPROVED the book (2026-06-28) ⭐⭐
Ran the full DEEP book (incl. drought) + the 3 new sleeves at deployed weights vs baseline:
| portfolio | Drought DD | Sharpe(ann) | 2020 | 2022 |
|---|---:|---:|---:|---:|
| BASELINE (21-module) | −56.3% | 1.17 | +127R | +122R |
| + crude short @0.5% | **−48.1%** | — | +127 | +122 |
| + crude + Friday @0.25% | **−47.1%** | **1.24** | **+154** | +111 |
| + carry (uncorrelated −0.06) | adds +12% drought cushion | 0.36 | — | — |
**Result: drought drawdown −56%→−47% (−9pts), Sharpe 1.17→1.24, crash protection stronger (2020 +127→+154).**
Full-curve −72% DD unchanged (ancient 2002-05 thin-FX era, not the drought). Backtest on Dukascopy deep history.

## COMMODITY DROUGHT HUNT (2026-06-28) — WTI crude short = best diversifier yet (INSURANCE) ⭐
The untested angle: deep commodity history (2010-2026) over the drought — crude/copper/natgas were only ever
tested on 2018+ data (drought never seen). Fetched deep (`research/diversifier/fetch_commodities_deep.py` →
`commodity_deep_data/`): WTI/Brent from 2010-11, Copper/NatGas from 2012. Drought moves are HUGE + uncorrelated:
Brent −75% / WTI −70% (2014-16 oil crash), Copper −48%, NatGas −50%, all corr ≈ −0.05 to the book.
Scan (`commodity_drought_hunt.py`, COST GATE BAKED IN: real spread + 2×/3× stress) → `commodity_drought_results.csv`.
- **Winner: WTI don_break_S55 k2 RR2.** Drought **+37R even @2× cost** (~breakeven @3×), corr −0.05, full +83R.
  Portfolio: drought DD **−56.3%→−48.1% @0.5%** (−8pts, best of campaign) WITHOUT worsening full-curve DD or crash
  protection. Walk-forward positive 4/7 two-yr blocks (pays multiple crashes: 2014-16, 2020) — NOT a one-off.
- **Caveats:** DSR=0 (multiple-testing thin, like gold); BLEEDS in calm/up-oil regimes incl. the live era
  (post-2018 ≈ −35R, 2024-26 −39R). Tight-stop (k1) crude shorts die at 2× cost (gold fragility); only wide-stop
  k2 survives. Brent not robust (1/7), Copper/NatGas weaker — parked.
- **What it is:** commodity-CRASH INSURANCE (pays in deflationary commodity crashes = the regimes that cause the
  drought; small premiums between), NOT a free edge.
- **✅ REAL-SPREAD TESTER PASSED** (the gate that killed gold): `WTI_Donchian55_Short_EA` on Dukascopy LIGHT.CMD,
  2012-2026 incl. drought → **PF 1.02, net +$1,053, win 35.9% (matches Python 38%), MaxDD 19.5%.** Survives real
  crude cost (gold was 0.96/loss). PF 1.02 = thin = insurance profile (profit is the crashes; bleeds small between).
- **✅ DEPLOYED 2026-06-28 at 0.50%** (user choice). Live EA `WTI_Donchian55_Short_EA.ex5` (donchian-55 breakdown,
  2×ATR, RR2, magic 26270005, symbol-agnostic → attach to broker's crude chart). Registered in module_meta
  (`WTI_Donchian55_Short`, 0.50%, magic 990023). IC book/golden master UNCHANGED (no IC crude data; validation =
  Dukascopy deep + real-spread tester). **VPS deploy is the user's.** FIRST diversifier to clear ALL gates incl.
  real-spread. Writeup: `research/diversifier/COMMODITY_DROUGHT_FINDINGS.md`.

## DROUGHT HUNT (2026-06-28) — brute-force found a validated GOLD SHORT drought-filler ⭐
Goal: find ANY signal that pays the 2013-2017 momentum drought (book's one structural weakness, −427R).
Autopsy (`drought_autopsy.py`): the drought wasn't edge-free — index NR7 SHORTS lost −348R shorting a
+88%/+140% melt-up; gold LONGS lost −198R fighting a −22.8% gold bear (book had NO gold short).
Brute-force (`drought_hunt.py`): 448 configs (7 drought-covered assets × 8 families × params) via a numpy
`fast_sim` **parity-validated to reproduce pbf.sim EXACTLY** (22s vs ~90min). Helpers in
`drought_hunt_helpers.py`; raw grid `drought_hunt_results.csv`; impact `drought_hunt_impact.py`; full
writeup `research/dukascopy/DROUGHT_HUNT_FINDINGS.md` + plan `DROUGHT_HUNT_PLAN.md`.
- **WINNER: a GOLD SHORT module (XAUUSD).** `don_break_S20` k1 RR3 @0.5%: drought DD **−56.3%→−45.3%**
  (−11pts), full-curve DD −71.8%→−69.1% (better), crash protection IMPROVED (2008 +89→+114, 2020 +127→+131,
  2022 held). Negatively correlated (−0.21), robust across all 8 param neighbours, post-2018 avgR +0.08
  (no bull-era bleed). `mom_S` variant shrinks drought even more (−45.1%) but slightly deepens full DD.
- **Why credible:** fills the exact autopsy hole (book traded gold only long; the short side was missing),
  pays in crashes (gold-down=risk-off → ADDS crash insurance), not a curve-fit. FIRST diversifier in the
  whole campaign to clear the portfolio-impact bar (squeeze/FX-MR/range-MR/crude were all null).
- **CONFIRMED on real IC `.a` data** (`drought_confirm.py`): gold short +102R over 2018-26 (positive 8/9 yrs,
  only 2025 −42R in a gold bull), corr −0.21, IC drawdown UNCHANGED −30.4% while return rises x23M→x39M @0.5%
  — purely additive. Gate #1 PASSED.
- **Trend filter on index NR7 shorts: TESTED & REJECTED.** Erases the module drought bleed (−348→−3R) but at
  portfolio level cuts drought DD only 2.3pts, surrenders +53R lifetime profit, costs ~10R of 2022 crash cover.
  Managing losers fails again; adding the gold short beats subtracting the index-short losers ~5×. The existing
  rebalance (NR7 sizing trim) is the right expression; no filter.
- **STRICT RE-CONFIRM PASSED** (`drought_reconfirm.py`): pervasive (100% drought+/81% full+), 10/11 two-yr blocks
  positive, t-stat 4.71, deflated Sharpe 0.75 — all 5 STATISTICAL gates cleared.
- **⛔ BUT REJECTED ON EXECUTION COST (2026-06-28).** Built the module (pbf+module_meta) + MQL5 EA (donchian-20,
  1×ATR, RR3, 0.5%), compiled clean, ran the headless tester on REAL IC gold spread → **PF 0.96 / net −$3,749**
  vs Python +99R. Edge sits on RR3's 25% breakeven, exists ONLY at the tight 1×ATR stop (wider stops have no edge),
  and real gold spread (~$0.40 all-in) eats it. The Python flat-cost model (0.023R/trade) under-counted gold spread.
- **REGIME-CONDITIONAL version TESTED & CLOSED:** gating to gold downtrends (close<EMA200) keeps the drought value
  (+71R) and gives the best real-cost drought-DD relief (−56%→−48% @0.5%), BUT post-2018 gets WORSE (−23R vs 0R) —
  "below EMA200" in a secular bull marks bounce-prone corrections, and drought-vs-bull-dip is unforecastable at
  entry. Bleeds live either way.
- **STATUS: gold short CLOSED — not deployable** (always-on: premium≈benefit; regime-filtered: still bleeds live).
  Drought value real but uncollectable going forward. Python at 21 modules; `.ex5` deleted, `.mq5` kept (banner).
  Net drought campaign = NO deployable diversifier. The METHOD (autopsy→parity brute-force→impact→re-confirm→
  real-spread tester→regime split) is the durable win — it drove a tempting +99R finding to an honest null.

## BROKER SPECS + MINIMUM CAPITAL (2026-06-28) — verified live, saved physically
Pulled the **real ICMarketsAU-Demo contract specs** off the live terminal (`DumpSpecs.mq5` →
`Common\Files\broker_specs.csv`) and preserved them in-repo so we never re-query:
`reports/broker_specs/` = raw `ic_markets_au_demo_specs.csv`, `BROKER_SPECS.md`, `capital_floors.csv`,
`compute_floors.py` (offline-reproducible); headline doc = root `CAPITAL_REQUIREMENTS.md`.
- **Verified min lots (NOT assumed):** gold XAUUSD.a **0.01** ($1/$1-move), indices US500.a/USTEC.a
  **0.10** ($0.10/pt, the coarse one), BTCUSD **0.01** (1-BTC contract), FX majors **0.01**.
  `USA500.IDX`/`USATECH.IDX`/`US100.cash` = other-broker names → NOT_AVAILABLE on IC.
- **Min capital (lot-granularity floor = min_lot×stop×$/pt ÷ risk%):** full 21-module book **~$11K**
  (binding = `USTEC_NR7_Short` 0.05%×0.10lot = $10,837); drop it → **~$6,260** (gold reclaim binds).
  % of 15,449 trades sizing cleanly: $6.3K→79.5%, **$11K→90.9%**, $20K→96.7% (so $20K is the ceiling,
  not the entry price). Margin non-binding at 1:500 (~$3.3K); only ~$55K at retail 1:30.
- These are **lot-sizing floors, not risk-of-ruin** — verified deep DD is −56% drought / −72% thin-FX.

## DEEP 26-YR INSTITUTIONAL REPORT (2026-06-28) — full 2000-2026, $20K
Built `reports/full_backtest_DEEP_2000_2026/build_report_deep.py` → same engine/metrics as the IC $20K report but on the
27,518-trade Dukascopy 2000-2026 list (`research/dukascopy/output/portfolio_trades.csv`). REPORT.md = per-year (27 yrs),
monthly grid 2000-2026, per-strategy, strategy×year, regime survival over 9 regimes. **Headline: PF 1.33, 7256R, win 23.3%,
full-curve MaxDD -71.8%, 55% profitable months.**
- **KEY drawdown reconciliation** (user flagged "you said ~56%"): the -71.8% full-curve DD is the **2002-06→2005-08 thin
  FX-only book** (indices/gold/BTC had no data pre-2005), NOT the drought. Within-era DD: early-2000s -58.8%, 2008 GFC
  -24.2%, **drought 2013-17 -56.3%** (matches the signed-off ~56%), IC 2018-26 -34.0%. Same `RISK_SCALE=1.0` throughout —
  nothing changed about live sizing; -71.8% just reflects a 2-3 module book that no longer exists. Report annotates this.

## MT5 ↔ PYTHON RECONCILIATION (2026-06-28) — headless Strategy Tester cross-check
**Goal:** prove the deployed MQL5 EAs reproduce the Python source-of-truth. Method: ran each live EA in the MT5
Strategy Tester **headless** (`terminal64.exe /config:*.ini`, build 5833, $20K, 2018-2026, M1-OHLC), parsed each
HTML report, reconciled vs `portfolio_trades.csv` on the **sizing-independent** metrics (N, Win%, PF).
Harness + report: `reports/mt5_headless/` (`MT5_RECONCILIATION.md`, `reconcile.csv`, `parse_all.py`, `run_all.ps1`,
`run_extra.ps1`, raw `.htm` in `out/` = gitignored, on disk).
- **RESULT: 9/13 EAs MATCH/CLOSE on clean data; all 21 modules covered.** Standouts: XAUUSD (biggest, 4646 vs 4436
  trades, win 16.2 vs 18.0, PF 1.79 vs 1.84), EURUSD_MR (311 vs 301, win 48.9 vs 48.8, PF 1.41 vs 1.42), USDCHF_MR
  (358 vs 356), AUDJPY (913 vs 964), both index ORBs + US500/USTEC modules CLOSE on the USA500.IDX/USATECH.IDX proxies.
- **The 4 non-matches are all explained, none a logic defect:** GBPJPY = per-pair EA trades a SHORT the live book
  zero-weights (long-only 299 vs 306 = MATCH); USDJPY×2 + BTC = sparse Dukascopy M1 history (24%/51% quality).
- **KEY LIMITS:** feed is Dukascopy (current login), not IC `.a` → cross-broker check (N/Win%/PF travel, $/DD don't);
  the tester isolates ONE EA per account → the shared-$20K PORTFOLIO is NOT reproducible (only per-EA logic parity is);
  multi-currency portfolio EAs (`JPY_ThreePair`) won't fire in the standard tester (used per-pair EAs instead);
  leverage shows account default 1:500 not the 1:30 requested (per-EA margin non-binding regardless).
- **Gotchas learned:** `Report=` writes to the DATA-folder root as UTF-16 `.htm` (absolute paths silently ignored);
  `Expert=` is relative to `MQL5\Experts\` (a `Experts\` prefix doubles → "not found"); a running terminal locks the
  data folder (close it first). For tick-exact IC match: log into ICMarketsAU-Demo + re-run with `Symbol=*.a`.

## DROUGHT-FILLER CAMPAIGN (2026-06-28) — acting on the Dukascopy deep-history drought finding
**Context:** the 26-yr Dukascopy backtest exposed a 2013-2017 momentum DROUGHT (-427R over the book; deep-history
worst-case drawdown ~-81% at current sizing vs the -30% we've seen since 2018). Phase A (PORTFOLIO_FIX_PLAN.md) already
validated: GBPJPY KEEP, gold is a DD-reducer KEEP; the one real problem = risk sized to the good times.

**B3 risk calibration** (`research/dukascopy/phaseB3_risk_calibration.py`):
- **Circuit-breaker REJECTED (all designs).** Hard-DD pause on NEW entries (peak/trough/time re-arm, 6 variants) ALL
  end the 26-yr run BELOW starting balance (x0.6-0.8) while pausing 96-99% of entries — a fat-tailed momentum book
  recovers THROUGH new entries; pausing sits out the rebound. Looks benign only on IC (never tripped → survivorship).
  Confirms exit-rules-rejected + loss-clustering. DO NOT build it.
- **Global risk SCALE is the only working lever.** Deep worst-case DD vs scale: 1.0→-81%, 0.7→-67%, 0.5→-53%,
  0.4→-45%, 0.3→-36%.

**User asked: before scaling down, can we ADD a strategy/asset that made money in the drought? → 3 experiments:**
- **Drought autopsy** (`drought_autopsy.py`): the -427R loss is CONCENTRATED — index NR7 SHORTS fighting the equity bull
  (US500 +88%, USTEC +140%) = -348R, + gold LONGS in the 2013 crash = -198R. 6/14 modules were GREEN (+234R): ORB longs,
  AUDJPY_Long, EURUSD_MR. FX was dead-range; equities a low-vol grind-up.
- **Exp 1 — REBALANCE to drought-winners = WIN** (`experiment1_rebalance.py` + `drought_lib.py`). The 2 ORB longs have
  the BEST return/DD in the book (11.2, 7.5) yet sit at 0.25% risk; AUDJPY_Long (best drought asset) at 0.42%. The 2 index
  NR7 shorts are the WEAKEST modules AND the biggest drought bleeders. Right-size winners + trim weak shorts →
  **drought DD -73% → -56%**, IC era unchanged (-30%), crash protection intact (2008/2020/2022 still +), returns HIGHER.
- **Exp 2 — FX mean-reversion sleeve = NULL** (`experiment2_fx_mr.py`, scanned Dukascopy FX 2000-26). All 16 MR configs:
  drought SumR NEGATIVE, avgR negative, 0 survivors, DSR 0. A generic MR sleeve loses in the drought too. The only MR
  that works is the EURUSD_MR module already owned (Exp 1 up-sizes it).
- **Exp 3 — new trending asset = NULL by DATA CONSTRAINT** (`exp3_probe_v2.py`). Dukascopy's diversifying trenders all
  start too late: DOLLAR.IDX 2017-12, BUND.TR 2016, UKGILT.TR 2017, USTBOND.TR 2018-12. The only drought-covering assets
  are equity indices (DAX 2013, Swiss/France/UK 2011, HK/Japan) — correlated with the index longs we already own. No new
  uncorrelated trending diversifier with 2013-17 history exists on this broker.

**SYNTHESIS** (`experiment_synthesis.py`): rebalance + a LIGHT global scale beats the heavy 0.5x haircut B3 first implied:
rebalance x1.0 → drought -56% (IC -30); x0.85 → -50% (IC -26); x0.70 → -43% (IC -22). All keep crash protection.

**APPLIED + COMMITTED (2026-06-28) — Python source-of-truth, all tests green:**
- **Rebalance** (commit ee696ca research, 723877e apply): bumped USTEC_ORB_Long+US500_ORB_Long 0.25→0.50, AUDJPY_Long
  0.42→0.70; trimmed US500_NR7_Short 0.17→0.085, USTEC_NR7_Short 0.10→0.05. These are now the `_CALIBRATED_RISK_PCT` map.
- **RISK_SCALE = 1.0 (user FINAL decision 2026-06-28): deploy un-trimmed everywhere.** Live `MODULE_RISK_PCT =
  _CALIBRATED_RISK_PCT x 1.0` (= the rebalanced map). Tried 0.80 trim, then user chose 1.0 for max growth ("can handle
  -56% easy"). Drought worst-case -56% (was -81% pre-campaign DEATH), IC era -30.4%, crash protection intact, returns up.
  Re-tune anytime = change RISK_SCALE in module_meta.py (one knob) → re-run backtest → re-baseline. Full sweep recorded in
  `research/dukascopy/RISK_SCALE_RESULTS.md` (replay-from-cache, no backtest needed to compare dials).
- Sizing only — trade list byte-identical (trades.csv hash unchanged), R-stats identical (PF 1.55, SumR 6332R, N 15,449).
  Golden master re-baselined; 5 parity+regression tests pass.

**LIVE MQL5 DEPLOYMENT — user-driven (read-only MT5; live EAs live in the MetaQuotes terminal folder, NOT this repo).**
At RISK_SCALE=1.0 only the 3 rebalanced LIVE-EA modules change vs what's currently deployed; everything else already matches:
- `JPY_ThreePair` EA → AUDJPY long risk **0.42 → 0.70**
- US500 EA (`US500_H1D1_PDL_Sweep`) → NR7-short (M2) risk **0.17 → 0.085**
- USTEC EA (`USTEC_H1D1_EMA20_Reclaim`) → NR7-short (M2) risk **0.10 → 0.05**
- (ORB longs 0.25→0.50 ONLY if/when the `Indices_ORB_Session_Breakout` EA is deployed — not currently live.)
User steps: edit those input defaults in MetaEditor → recompile (F7) → re-migrate VPS. `outputs/*.mq5` are generic
exports (RiskPercent=1.0); the per-module-locked copies are in `VPS_Migration_Package/` (stale — rebuild if Path-B used).

**LIVE MQL5 RECOMPILED (2026-06-28, done by Claude via metaeditor64.exe CLI — user said "you have access"):**
The 3 live EAs in the terminal folder (`F762…\MQL5\Experts`) were edited + recompiled (0 errors, fresh .ex5):
AUD_Long_RiskPercent 0.42→0.70, US500 M2 0.17→0.085, USTEC M2 0.10→0.05. terminal64 running → auto-reloads.
File-override `portfolio_risk_percent.txt` absent (good). **USER TO CONFIRM:** global var `PortfolioRiskPercentForAll`
unset (F3) or the per-module risk is ignored. **VPS NOT touched** (user does it). 12 commits pushed (4aacf32..eae834f).

## FULL $20K BACKTEST REPORT (2026-06-28) — `reports/full_backtest_20k/`
Capital $20K, leverage 1:30, live book at RISK_SCALE=1.0. PYTHON side done; saved to disk so no re-run needed
(`build_report.py` regenerates in seconds from the saved trade list). Files: REPORT.md + per_year.csv, monthly_R/USD.csv,
per_strategy.csv, strategy_by_year_R.csv, regime_survival.csv (IC named regimes + per-year flags),
regime_survival_DEEP_2000_2026.csv, headline_summary.csv.
- Headline: PF 1.55, SumR 6332R, win 27.2%, MaxDD -30.4%, equity R² 0.951, profit-months 76%. EVERY year green
  (2018-2026), best 2025 (+1861R), 2022 bear was PF 2.0. $-final is compounding FANTASY (label it).
- **Regime survival** (answers "strategies that didn't collapse in every regime"): IC 5/21 positive every year
  (gold EMA20 +2460R the king, US500_ORB, USDJPY_MR, 2 BTC). DEEP broadest survivors (active ≥6 regimes):
  EURUSD_MR_DipFade 7/8, gold EMA20 6/7 (only the gold-crash drought hurt it), AUDJPY_Short 6/7. Collapse-prone:
  USTEC_NR7_Short (drought -171), GBPJPY_Long (drought -42.7), index shorts in the 2013-17 bull.
- **LEVERAGE/MARGIN:** R-engine does NOT model margin; capital only scales $, 1:30 vs 1:500 changes nothing in Python.
  Rough margin check suggests concurrent stacked notional may EXCEED the 1:30 cap → live MT5 (margin-enforced) could
  take fewer trades = real Python↔MT5 divergence only the live book / MT5 tester can settle.
- **MT5 SIDE OPEN:** a portfolio-level MT5 backtest is NOT possible (MT5 tester runs ONE EA per isolated account, can't
  share the $20K across 21 modules; + Strategy Tester is GUI, computer-use is read-only). "Match" in this project = PER-EA
  logic parity (verified, 43 tests green in pre-push). Empirical per-EA MT5 = user runs tester GUI exports, OR headless
  terminal64 /config per-EA (heavy, needs terminal free). DECISION PENDING from user.

**Data for a future trending diversifier (Exp 3 was null on Dukascopy):** FRED (fred.py — USD index DTWEXM to 1973, Treasury
yields decades) for the regime check; Stooq/Yahoo (TLT, IEF, DX-Y.NYB) for tradeable OHLC. Live path exists (IC has bond CFDs).

## What we are testing
**Research only (isolated, never touches the live portfolio):** does a liquidity sweep
contain a systematic, after-cost, out-of-sample-robust edge across CFD markets?
Falsification-first — reject unless it survives costs + OOS + parameter plateau + multi-asset repetition.

## Current strategy rules (Research)
Generic sweep event = FRESH breach of a reference level by `>0.10*ATR14` that did not
breach on the prior bar. Two interpretations, two level sources:
- **Levels:** `swing` (pivots confirmed k bars late, no lookahead) OR `pdhl` (previous
  completed day's high/low, constant intraday, no lookahead).
- **Mode `reversal`:** close BACK INSIDE (`> buf*ATR` past level) → fade. High→short, low→long.
- **Mode `continuation`:** close BEYOND level → go with break. High→long, low→short.
- No-lookahead: event on closed bar `i`, **entry next bar open**. Stops: `sweep_extreme`
  (protective extreme ±0.25*ATR) or `atr` (1.25*ATR). Exits: RR 1.5/2/3, time stop 48 H1 bars,
  **SL wins** on same-bar SL+TP. Costs (spread+commission) deducted into `r_net`.
- HTF filter `d1align`: yesterday's D1 close vs its EMA50 (no lookahead).

## Assets / timeframes
- **Assets (9):** XAUUSD, US500, USTEC, BTCUSD, EURUSD, USDJPY, AUDJPY, GBPJPY, USDCAD (`.a`).
- **Done:** H1 (Stage 0 reversal + Stage 1 full matrix). **Pending:** M1/M5/M15/M30/H4 + Stage 2 robustness.

## Current files / scripts
- `liquidity_sweep_research/`: `config.py`, `run_research.py` (Stage 0), `run_stage1.py` (Stage 1), `README.md`,
  `lsr/{mt5_export, indicators, levels, sweeps, backtest, metrics}.py`.
  - NEW: `lsr/levels.py` (swing + PDH/PDL reference levels), `lsr/sweeps.py::detect_generic`
    (reversal+continuation), `backtest.py` now threads a `tag` label.
- `data/*.parquet` — 9 assets, H1 + D1 (fresh from MT5).
- `results/`: Stage 0 → `sweep_events_H1.csv`, `summary_H1.csv`; Stage 1 → `stage1_events_H1.csv`
  (1,378,944 trades), `stage1_summary_H1.csv` (432 config-runs), `export_audit.csv`.
- LIVE (separate, do NOT modify): `run_portfolio_live.py`, `src/execution/portfolio_engine.py`, `start_live.bat`.

## Latest results (Stage 1, H1, after costs)
**Faithfulness check PASSED:** generic `swing|reversal` reproduces Stage 0 `detect()` event
counts exactly on all 9 assets → continuation / PDH-PDL numbers are trustworthy.

| level | mode | status |
|---|---|---|
| swing | reversal | **REJECTED** (Stage 0; median exp −0.043) |
| swing | continuation | **REJECTED** (median −0.041, 3/9 OOS-pos) |
| pdhl | reversal | **REJECTED** (median −0.088, 3/9) |
| **pdhl** | **continuation** | **SURVIVES screening → Stage 2** |

PDH/PDL continuation, best contiguous plateau = **rr3 + d1align** (both stop methods agree;
rr3>rr2>rr1.5, d1align>none — a plateau, not a spike). Ex-BTC: median exp **+0.071R**, mean **+0.046R**,
7/8 full-positive, 5/8 OOS-positive. Per-asset OOS (best cfg): XAU +57 (pf1.40), US500 +49 (1.29),
AUDJPY +29 (1.19) clearly positive; USTEC/EURUSD ~flat positive; **USDJPY strong IS but −25 OOS**
(overfit smell), GBPJPY ~flat neg, **USDCAD negative throughout**.
**BTC excluded** on a documented structural-cost basis (wide spread 12.05 + tiny structure stops
→ cost_in_r explodes & time-stop losses >> −1R; needs a min-stop floor).

## Stage 2 results (benchmark + slippage)
- **Stage 2a — sweep gate vs naive PDH/PDL breakout** (`run_stage2_benchmark.py`,
  `results/stage2_benchmark_H1.csv`): sweep beats naive in **13/18 asset-cells**, median delta
  **+0.030R** (ex-BTC +0.034R). BUT the **naive breakout is itself weakly positive ex-BTC**
  (+0.030R best cell), and BOTH collapse to ~0 without `d1align`+`rr3`. **XAU prefers naive.**
  → The edge is ~mostly **trend-aligned breakout momentum**; the sweep gate is a small, inconsistent
  add-on, NOT the source of edge. The "liquidity sweep as a unique mechanism" claim is largely falsified.
- **Stage 2b — slippage fragility** (pandas on candidate cell): ex-BTC median exp degrades
  +0.071R → +0.038R at +1.0×spread slippage; stays positive on median & 6/8 assets, but OOS breadth
  falls 5/8 → 3/8. Survives costs+slippage on the median asset; OOS breadth is the weak point.

## Verdict so far
- **Reversal family: fully REJECTED** (both level sources). **Swing continuation: REJECTED.**
- **"Liquidity sweep as a distinct edge": effectively FALSIFIED.** What remains is a *weak,
  trend-conditioned PDH/PDL breakout-continuation* (RR3 + D1-EMA50 filter), small (~+0.04–0.07R ex-BTC),
  OOS-fragile (3–5/8 assets), asset-inconsistent (dies on USDCAD/BTC). The sweep filter adds ~+0.03R —
  real but minor and not essential. Not deployable as-is; not a sweep edge.
- **Open fork for the user:** (A) close out sweep research with this rejection + institutional writeup,
  or (B) pursue the residual reframed as **trend/breakout momentum** (multiple-testing correction,
  walk-forward, other timeframes). 432+216 configs tested → any further claim needs Deflated-Sharpe/White.

## NEW project — Failed-Continuation Reversal (counter-edge research, 2026-06-25)
Isolated in `failed_continuation_research/`. Question: when the PROFITABLE USTEC continuation long
fails, is there a separate diversifying SHORT edge? Original strategy = event-anchors only, never modified.
- Exact live trade found: USTEC.a BUY order 6752034, entry 29553.5 @ 2026-06-24 15:00, SL 29398.1, TP 30485.91,
  `USTEC_EMA20_Reclaim_Long` magic 26230101 (an MQL5 EA — NOT the python engine 9900xx), hit SL −1R 16:11.
- Exported full M15(+H1/H4/D1) for USTEC.a + US500.a back to 2012 (`failed_continuation_research/data/`).
- `run_failed_continuation_reversal_research.py`: anchors from portfolio_trades.csv (4 modules), triggers
  A/B/C/E on M15, counter opposite dir, stop{peak,atr1.5} target{1R,2R,orig_sl} tstop{16,32}, costs+slippage, IS/OOS.
- **CAUGHT 2 lookahead bugs in v1** (peak stop used post-trigger run_max; atr stop used entry-bar atr).
  v1 looked great (PF 2.3) BECAUSE of the bug. Fixed: peak captured AT trigger bar; atr uses completed bar.
- **HONEST RESULT (post-fix):** triggers A (no-follow) & B (level-reject) DEAD (−0.065, −0.086R). Only
  C (structure-break) & E (exhaustion) survive, ONLY with target=orig_sl (P−S). Best C·atr1.5·orig_sl·t16:
  +0.106R, PF1.30, OOS+259, win61.5%, n3057; positive 7/9yr pooled, ALL 9yr on USTEC_EMA20_Reclaim.
  US-session-only (ny_pm/overlap), USTEC-only (US500 flat/neg). corr −0.28 with original.
- **Verdict: WEAK BUT INTERESTING, NOT deployable.** Generic short (fixed RR) loses → it's a stop-cascade
  to the original stop cluster (Osler), not a reversal edge. Counter fires while original still open →
  on netting = early-exit (forbidden); on hedging = offsets original's own loss = mechanical hedge, not new alpha.
- Report: `failed_continuation_research/Failed_Continuation_Reversal_Edge_Report.md` (19 sections). Live untouched.
- Next-if-pursued: randomized-entry control, walk-forward, netting-vs-hedging execution reality.

## NEW — Diversifier brute-force (2026-06-25)
Isolated in `diversifier_scan/`. Goal: find a genuinely-independent asset + brute-force a strategy on it.
- Broker (IC Markets, 4462 symbols) genuine diversifiers: oil XTIUSD.a, Brent XBRUSD.a, gas XNGUSD.a (all
  ONLY ~16 months history → too short to brute-force safely), USDCHF.a (deep, to 1971), bonds via UST*_U6/TLT.
- `scan_usdchf.py`: reused `work/strategy_lab_h1d1.py` grid via monkeypatch + ADDED guardrails (costs ~0.00015/trade,
  2018+ window, 3-way split train<2023 / test 2023-24 / FORWARD 2025-26 holdout not used for ranking).
- **USDCHF result: NO edge.** 1096 configs; top-by-test are overfits (#1 nr7-breakout-long: test +0.49 but train
  −0.32 / forward −0.56 = DIES). Only 3/1096 positive in all 3 periods, all marginal (+0.01..+0.06R) = noise-level.
  Guardrails worked (caught the fantasy a naive scan would have sold). Verdict: do NOT add USDCHF.
- Oil = better diversifier conceptually but needs longer history (user to source). Standing advice unchanged:
  the real fix is trimming Gold+Nasdaq long concentration + leaning on shorts, not adding assets.

## Errors / bugs
- **FIXED:** FX H1 export `Terminal: Call failed` → `symbol_select` + retry/backoff in `mt5_export.py`.
- BTC structure-stop cost pathology (above) — needs min-stop floor before BTC is judged.
- Known (live side): cp1252 console crash in `portfolio_backtest_full.py` prints → run with `PYTHONIOENCODING=utf-8`.
- Open (live side, undecided): `portfolio_equity()` same-timestamp ordering (entries-before-exits).

## Status — CLOSED (2026-06-25)
Sweep research is **closed and REJECTED** — basic (`REPORT.md`) AND conditional (`REPORT_CONDITIONAL.md`).
Decision (user, 2026-06-25): close out + write report. No deployment, no live-portfolio integration.

### Stage 3 — conditional REVERSAL (range regime / level / session) — REJECTED
- `run_stage3_regime.py` + `lsr/{regime.py, levels.py(pwhl,session), indicators.py(adx)}`; min-stop floor added.
- 354,006 reversal trades, 324 cells. **Every level×regime×RR cell negative (−0.066 to −0.200R).**
- Hypotheses H1–H5 all falsified: range NOT better than trend (often worse); range_strict worse;
  textbook Asian-sweep-in-London is the WORST session; win rate stuck ~48% at RR1; all 9 assets negative IS+OOS.
- Min-stop floor fixed BTC (−4.3R → −0.25R) → rejection is real, not a cost artifact.
- 16/324 "positive" cells = ~5% = chance; land on control level (swing/mid), best one neg-IS/pos-OOS = noise.
- Microstructure backbone (Osler 2003/2005): stops cluster beyond levels → sweeps drive CONTINUATION not reversal.
- Diversification vs live = moot (no positive-expectancy candidate to add).
- Untested low-prior stones (§15): isolated exhaustion sweep, displacement-candle confirm, LTF confirm.

- Stage 2a (mechanism control) falsified the sweep as a distinct edge; residual is trend/breakout momentum.
- Stage 2b (slippage) — candidate survives on median ex-BTC but OOS breadth weak; does not change verdict.
- **Did NOT run** walk-forward / multiple-testing correction / BTC min-stop floor — deliberately, since
  the mechanism test already removed the reason to pursue them. These remain open ONLY if the residual is
  ever reopened as a separate **momentum** project (not a sweep project).
- **Live portfolio untouched** throughout. Research never integrated.

## NEW — Brute-force POWERHOUSE: 3 families in one lab (2026-06-25)
`work/strategy_lab_h1d1.py` now runs THREE families together (`family="all"`), closing the gap that
we had only ever brute-forced ONE branch of the family tree (Trend).
- **Trend** (unchanged, 1096 scorable on USDCHF): EMA reclaim/reject, PDH/PDL sweep, breakout/breakdown, low-vol.
- **Mean Reversion (NEW, §4, ~1726 configs):** FADE shapes — RSI extreme, stretch-from-EMA (k·ATR),
  single-bar shock, 2/3-bar exhaustion. Regimes `flat` (range) + `dip` (buy dips up-trend / sell rips down-trend).
  Tight ATR stop {1.0,1.5}, small targets {1,1.5,2}, fast time-exit {12,24}. No candle-color confirm (avoids empty-mask bug).
- **Seasonality (NEW, §5, ~108 configs, kept deliberately small):** day-of-week, turn-of-month, session-drift.
- All inherit guardrails via `diversifier_scan/scan_usdchf.py`: costs ~0.00015, no-lookahead (signal closed bar,
  enter next open), 3-way split train<2023 / test 2023-24 / **forward holdout 2025-26 never used for ranking**.
- scan_usdchf now labels family + prints best forward-survivor PER family so new-family winners aren't buried.

### USDCHF re-scan with powerhouse — 2930 configs (mean-rev 1726 / trend 1096 / season 108)
**Theory confirmed directionally: MR fits USDCHF far better than trend.** Survivors (train>0 & test>0 & fwd>0, n>=200)
= **30/2930, of which 24 mean-rev, 3 trend, 3 season.** (Trend alone earlier gave only 3/1096 marginal.)
- **BUT 4 red flags — NOT deployable yet:** (1) every MR survivor is SHORT = "sell the rally" in USDCHF's
  multi-year downtrend → partly a directional USD-down bet, not pure MR; (2) train≈0 / forward-big asymmetry
  (e.g. +0.012 train vs +0.582 fwd) → edge is RECENT-regime, not all-weather; (3) sample-thin ~200-260 trades
  (<300 bar); (4) clustered ONLY in US session + dip regime.
- **Best single candidate (most consistent across all 3 blocks):** `mr stretch>EMA20+2.5ATR short dip us`
  (train +0.082 / test +0.203 / fwd +0.167, t2.0, n207, win ~53%). The only one balanced across periods.
- Seasonality found nothing worth it (best `sea drift-asia long` +0.03R razor-thin, cost-fragile).
### Cross-asset powerhouse run (2026-06-25) — `diversifier_scan/scan_all_assets.py`, `all_assets_scan.csv`
Ran all 3 families on 10 assets (XAU/US500/USTEC/BTC/EUR/USDJPY/AUDJPY/GBPJPY/USDCAD/USDCHF), per-asset
ALL-IN cost in **basis points of notional** (1.2–5.0 bps; USDCHF 1.5bps ≈ prior 0.00015), 3-way split + fwd holdout.
- **Survivors-per-asset confirm the family/asset match:** trend dominates the TRENDING markets (XAU 346, USTEC 347,
  US500 131, AUDJPY 151, BTC 87); mean-rev only shows up on the RANGE FX pairs (EURUSD 20 > trend 19; USDCHF 26 > 6;
  USDJPY 14). So MR is genuinely an FX/range phenomenon — theory holds directionally.
- **KEY TEST — did the USDCHF MR-fade-SHORT generalize? NO.** MR-short survives on only **3/10** (USDCHF, USTEC, XAUUSD —
  and on USTEC/XAU it's a tiny minority vs hundreds of trend survivors). **The USDCHF short was NOT a portable edge.**
- MR-fade-LONG survives on more assets (6/10), and the most-repeated shape is `stretch<EMA50-2.0ATR long dip`
  (4 assets) = "buy the oversold dip in an uptrend" — but that **overlaps what the live trend book already does**
  (EMA reclaim / buy-dip), so it is NOT a new diversifier.
- **RED FLAG over the whole table:** nearly every "best per asset" winner has ~0 train (2017–22) and a huge forward
  (2025–26): e.g. EURUSD MR tr+0.016/te+0.381/fw+0.883; USDCHF MR tr+0.020/te+0.180/fw+0.609; US500 te+1.055 (n176).
  The edge is concentrated in the RECENT regime — MR is even MORE guilty of this than trend. Not durable.
- **VERDICT: no deployable new edge.** USDCHF MR-short = regime luck, did not travel. MR-long = buy-the-dip we already trade.
  Methodological win only: 3-family powerhouse now permanent; we avoided being fooled.
- **Only honest thread (LOW priority, if ever):** EURUSD + USDCHF are the sole pairs where MR genuinely beats trend.
  A dedicated range-FX mean-reversion sleeve could be researched later — but ONLY with walk-forward AND a rule that it
  must work in the OLD years (2017–22), not just 2025. Until then: do not pursue.
- Research only; live portfolio untouched. No integration.

### MR engine COMPLETED (6 shapes) + cross-asset re-run (2026-06-25)
Added the 2 missing canonical mean-reversion shapes so the family is now complete:
**VWAP reversion** (fade distance from intraday session VWAP, reset daily, causal cumulative) +
**Opening-gap fade** (day_open vs yesterday d1_close in d1_ATR units, act in first 3 bars, one/day).
Lab `work/strategy_lab_h1d1.py` MR section now: RSI / stretch / shock / consec / **vwap** / **gap** (6 types).
Re-ran `scan_all_assets.py` on all 10 (configs rose ~2274→2490 XAU, 2919→3317 EUR — proves the new shapes scored).
- **Completing the engine changed NOTHING structural.** MR survivors ticked up slightly (USDJPY 14→20 biggest,
  XAU 8→10, US500 6→8, USTEC 7→9, USDCHF 26→30) but: (1) NO vwap/gap config became the best on ANY asset
  (best-per-asset list identical to the 4-shape run); (2) NO vwap/gap shape repeats across multiple assets
  (the cross-asset repeat list is still all stretch/Ndown/shock/RSI — zero vwap, zero gap); (3) MR-fade-short
  STILL generalizes to only 3/10 assets. So the 2 "famous missing" shapes added nothing portable here.
- **MR lives ONLY on the 3 range-FX pairs:** EURUSD (20 > trend 19), USDCHF (30 > 6), USDJPY (20). DEAD on
  BTC / AUDJPY / GBPJPY (0). Minority on trending XAU/US500/USTEC. Coherent: MR is a range-FX phenomenon.
- **Same red flag persists everywhere:** every best config has ~0 train (2017–22) + big forward (2025–26) →
  recent-regime, not durable. MR winners worst offenders (EURUSD RSI fade tr+0.016/fw+0.883; USDCHF tr+0.020/fw+0.609).
- **VERDICT (now airtight): no deployable new edge; engine is complete so the rejection can't be blamed on missing
  shapes.** Sole follow-up if ever: a range-FX MR sleeve on EUR/CHF/JPY, validated with walk-forward + must-work-in-old-years.
- Research only; live portfolio untouched. No integration.

## MQL5 ↔ PYTHON PARITY AUDIT (2026-06-26) — ✅ COMPLETE (all 9 EAs), see `MQL5_PYTHON_PARITY.md`
User reports MQL5 EA backtests differ from Python. Task: make every EA's LOGIC match Python (Python = source of
truth, DO NOT touch). Found a SYSTEMATIC bug (all EAs) + per-EA bugs. ALL 9 FIXED:
- **Systematic:** MQL5 `iATR()` = Wilder smoothing; Python = simple MA of TR. Fix = self-contained `PyATR()` in each EA
  (+ `PyATRPctRank100/200` for the low-vol gates). iATR fully removed everywhere.
- **EURUSD** ✅ stop floor 0.5→1.25 + PyATR. **USTEC** ✅ M1 phantom 48h→0 + PyATR. **US500** ✅ M1 stop ask→close + PyATR.
- **XAUUSD** ✅ d1Bull missing slope200>0 (both mods); M1 stop ask→close-ll12; M1+M2 phantom 48h→0; risk 1.0/1.0→0.52/0.10.
- **AUDJPY** ✅ RR 4→7; Thu/Nov calendar filter removed (Python use_filter=False); overlap block removed (allow_overlap=True);
  risk→0.42/0.65. **GBPJPY** ✅ Long RR 3→7; **EnableShort=false** (Python disabled it); filter/overlap removed; risk→0.67.
- **USDJPY** ✅ Long+Short RR 4→7; Long stop ask→close-ll12; Short stop high-bid→high-close; filter/overlap removed
  (one-per-day kept); atr_rank200 on simple-MA; risk→0.68/1.00.
- **JPY_ThreePair** ✅ (already RR7/no-filter/overlap/GBPJPY-short-off) — PyATR ×3 + atr_rank200; USDJPY long/short +
  GBPJPY-short stops →close; single 0.5%→per-module 0.42/0.65/0.67/0.68/1.00.
- **BTC (5-mod)** ✅ **Module-3 PDL sweep was using d1[1].low — Python uses d1_prev2_low = d1[2].low (2 days back)**;
  stop-ref bug in ALL 5 (→signal-bar close); PyATR + PyATRPctRank100; risk 0.50→1.00.
- **⚠️ RECOMPILE all 9 in MetaEditor (F7)** — .mq5 edits do nothing until compiled.
- Residual nuances (NOT bugs): per-module risk only applies if the PortfolioRiskOverride global is UNSET; BTC mod-5
  h4_bear reference bar differs slightly (no locked risk); EMA-seed/engine diffs expected. Details in MQL5_PYTHON_PARITY.md.

## DEPLOYMENT (2026-06-26) — adding 2 MR modules to the LIVE (demo) Python engine
Drill-downs done on the 3 range-FX MR strategies (reports saved): `MR_FX_Full_Report.md`, `MR_RR_Sweep.md`,
`MR_Stress_Test.md`. Best per pair (most-consistent pick = max of worst train/test/fwd block):
- **EURUSD**: `3-down-bars fade LONG, flat regime, US session, stop 1.5ATR, hold 24, target 2R` →
  win 48.5%, PF 1.40, exp +0.209R, train/test/fwd +.21/+.21/+.21, 8/10 yrs green. **STRESS: PASS (strong)** —
  survives 3x cost (+0.076), wide plateau 23/27, survives 2-bar fill delay.
- **USDCHF**: stretch>EMA20+2.5ATR fade SHORT, US, hold12, 2R → PF 1.35 but **STRESS: MARGINAL** —
  DIES at 3x cost (-0.011), narrow plateau 19/27. **HELD BACK** (user decision after seeing stress).
- **USDJPY**: `2-down-bars fade LONG, flat regime, US session, stop 1.5ATR, hold 24, target 4R` →
  win 42.8%, PF 1.29, exp +0.173R. **STRESS: PASS** (best plateau 25/27) but had a NEGATIVE 2025 year (recency risk).

**Duplicate check (user-requested) — NEITHER duplicates the engine:**
- EURUSD live = `EURUSD_FailedNR7_Short` (a SHORT, failed-NR7). New = LONG dip-fade → different dir + trigger. NOT same.
- USDJPY live = `USDJPY_Long` (low-vol BREAKOUT, buys new highs in uptrend). New = LONG dip-fade (buys weakness in flat).
  Same dir+symbol but OPPOSITE mechanism, never fire same bar. NOT same. (Note: adds to USDJPY long exposure.)

**Decision (user, AskUserQuestion):** ADD EURUSD + USDJPY MR now; HOLD USDCHF; layer = Python source-of-truth engine.
Walk-forward NOT run (user chose add-now); acceptable because run_live.py is **DEMO-ONLY** (hard ALLOW_REAL_TRADING gate
+ is_demo() check). [2026-07-14: `run_live.py` is RETIRED to `archive/` — see the DONE+VERIFIED block below; the live
entry point is `run_portfolio_live.py`.] **Feature parity CONFIRMED**: src/data/indicators.py atr14/ema50/slope50 are byte-identical to the
research lab → transcription gives the exact validated strategy, no drift.

**Integration steps (Python engine pattern, mirrors EURUSD_FailedNR7):**
1. `portfolio_backtest_full.py`: add `eurusd_mr_dipfade_long()` + `usdjpy_mr_dipfade_long()` (source of truth) + main() calls.
2. `src/strategy/module_meta.py`: add `EURUSD_MR_DipFade_Long` + `USDJPY_MR_DipFade_Long` (long, hold 24, overlap True).
3. `src/strategy/eurusd_mr_dipfade.py` + `usdjpy_mr_dipfade.py`: build()/stop_dist_fn/NAME/SYMBOL/SIDE/RR/MAX_HOLD.
4. `src/strategy/registry.py`: register both. 5. parity tests. 6. run backtest + tests to verify.
NEW magic numbers auto-assigned (990018, 990019). Live still demo-gated.

### DONE + VERIFIED (2026-06-26)
- `tests/test_mr_dipfade_parity.py` **PASSES** — live modules reproduce the monolith trade-for-trade
  (EURUSD 301, USDJPY 480 identical). Registry serves 3 strategies. No drift.
- Full portfolio backtest re-run: **16→18 modules, 13,279→14,060 trades.** `portfolio_trades.csv` regenerated.
  - `EURUSD_MR_DipFade_Long`: n301, win 48.8%, avgR **+0.214**, PF **1.42** (≈ research +0.209/1.40 → CONFIRMED).
  - `USDJPY_MR_DipFade_Long`: n480, win 43.8%, avgR **+0.336**, PF **1.60** (> research +0.173 because the monolith
    assumes a TIGHTER USDJPY spread (0.002) than the conservative 1.2bps research cost; truth is in between).
- Both comparable to existing book (PF 1.41–1.84). USDCHF NOT added (stress-fragile; user held it).
- ~~Live run (demo only): `python run_live.py --mode demo --strategy EURUSD_MR_DipFade_Long` (and USDJPY variant).~~
  **RETIRED 2026-07-14 — `run_live.py` is ARCHIVED (`archive/run_live.py`), DO NOT RUN.** It never consulted
  CUT_MODULES (its default `--strategy` was a cut module), had no single-instance mutex (it co-ran with the live
  engine), and stamped orders with `live_config.MAGIC = 990001` = AUDJPY_Long's magic (silent mis-attribution).
  The ONLY live entry point is `run_portfolio_live.py`. Guard: `tests/test_magic_collision.py`.
- OPEN/optional: walk-forward (user chose add-now); per-strategy live process orchestration (engine runs one --strategy
  per process — to run all live you need a process-per-module or a portfolio runner; not built here).

### USDCHF ADDED too (2026-06-26) — user reversed the hold after a cost re-check
- User asked to add USDCHF anyway, reasoning real costs < my conservative 1.5bps. **Verified (usdchf_cost_check.py):**
  the earlier "dies at 3x" was 3x of 1.5bps = 4.5bps (unrealistic). At REAL costs (0.8-2bps) USDCHF is +0.10..+0.16R,
  PF 1.28-1.46. Cost concern was overstated; only the narrower plateau (19/27) remains as a mild "watch it".
- New asset needed extra wiring: converted `USDCHF.a_{H1,Daily}.csv` into CANDLE_2018 (52,760 H1 bars 2018+,
  `diversifier_scan/export_usdchf_to_candledir.py`); added USDCHF to the 4 cost dicts (spread 0.00005, tick 1e-5,
  tickval 1.10, comm 7.0 → ~1.25bps); `usdchf_mr_stretch_short()` source func + `src/strategy/usdchf_mr_stretch.py`
  + registry + module_meta (magic 990020) + parity test. **Parity PASSES (356 trades identical).**
- **PORTFOLIO NOW: 9 assets, 19 strategy modules, 14,416 trades.** USDCHF_MR_StretchFade_Short in-portfolio:
  n356, win 56.5%, avgR **+0.180**, PF **1.64** (best win-rate of the 3 MR adds; user's cost instinct confirmed).
- **FIDELITY NOTE:** all 3 MR live modules use `allow_overlap=True` (book default) → MORE trades than the
  single-position research test (USDCHF 356 vs 207, EUR 301 vs 200, JPY 480 vs 265). Still positive/better, but it's a
  more-active, more-stacking-exposure variant than what was stress-tested. **User chose to KEEP allow_overlap=True**
  (2026-06-26) — final. Live still demo-gated; walk-forward still not run.
- **LOSS-PATTERN BRUTE FORCE + REGIME-PAUSE TEST (2026-06-26) — REJECTED.** `loss_pattern_study.py` scanned 529
  slices (session/dow/month/vol/trend/stop/streak) with IS+OOS-both-negative guard: 27 flagged = 5.1% (chance).
  Only coherent signal = LOSS CLUSTERING (after-loss / 2+ streak negative across ~9 strategies, IS+OOS, huge n); rest
  scattered noise. Then `regime_pause_test.py` tested it END-TO-END (pause after K losses, resume on shadow recovery;
  K{2-5}×resume{1,2}, IS/OOS, + random-pause placebo): **every variant LOST money** (OOS −1,720R best … −2,732R worst);
  DECISIVE — after-loss pausing (+765R OOS) is WORSE than random same-size skipping (+921R) by −2.7σ. Only 2/19 improved.
  Why: recovery glued to drawdown; pause dodges the bounce = the edge. Loss-clustering real but NOT exploitable.
  Then tested 2 more "manage the losers" levers (`exposure_and_vix_test.py`, `cap_vs_downsize.py`):
  (A) VIX regime filter (real CBOE data, yesterday's close): high VIX = your BEST regime (+1.26R OOS vs +0.45 calm);
  filtering on fear throws away profit → DEAD. (B) Exposure cap on concurrent open risk LOOKED like it cut DD
  (compounded) but head-to-head vs uniform downsizing (honest non-compounded risk-weighted R) it LOSES at every level
  IS+OOS (MAR 49 baseline vs ≤37 capped; uniform@same-DD returns ~2x); cap removes the big-move trades = the edge.
  **FINAL: the ONLY honest risk lever is UNIFORM position sizing. Nothing selective (filter/exit/pause/VIX/cap) beats it.
  Edge = fat-tailed momentum; participation in big moves IS the edge. Confirmed ~5 independent ways.**
- **EXIT-RULE STUDY (2026-06-26) — break-even / trailing REJECTED.** `exit_rule_study.py` replayed all 14,416 trades
  bar-by-bar (instrumented sim, MFE tracked, faithful: baseline reproduces +5,708R) under BE@1R/BE@2R/Trail@1R/Trail@2R.
  **Every rule LOST money:** BE@1R −1,514R, BE@2R −840R, Trail@1R −3,015R (nearly halves profit), Trail@2R −1,967R.
  They cut max DD (−179R→ −70..−149R) but at a brutal profit cost. WHY: of 10,626 losers 38% first touched +1R (BE
  would rescue), BUT of 2,603 TP winners 33% would be KILLED by BE before target — and a +7R runner killed costs 7×
  a −1R loser saved. The 1:7 runners ARE the edge. Big engines hit hardest (XAU_EMA20 +1894→+428 under trail).
  A few modules showed +4..+18R blips (BE@2R/Trail@2R) = noise. **VERDICT: keep fixed SL+TP; do NOT add BE/trailing.**
  EXTENDED (user pushed to test higher triggers): swept BE+Trail armed at EVERY level 1R-6R. Monotonic — damage shrinks
  with higher trigger (BE@1R −1,514R … BE@3R −555R … BE@6R −9R) but **NEVER flips positive**; at 6R it's a near no-op
  (DD −173 vs −179, ~unchanged) because only 1% of losers reach +6R. Trailing same/worse. Conclusion now airtight: NO
  level 1R-6R beats fixed SL+TP.
  Drawdown was already solved correctly via per-strategy risk sizing (−88%→−33%, no expectancy lost). Saved: exit_rule_study_trades.csv.
- **PER-STRATEGY FIXED RISK set (2026-06-26, user request):** new `MODULE_RISK_PCT` map in src/strategy/module_meta.py
  holds a fixed risk% per module (XAU_EMA20 0.10 … US500_PDL/EURUSD/USDCHF/BTC/USDJPY_Short 1.00; full table in code).
  Engine (src/execution/engine.py) resolves `MODULE_RISK_PCT.get(NAME, --risk)` → these OVERRIDE the CLI/default so each
  strategy ALWAYS risks exactly its set %. Verified: 19 entries, all names match module_meta, no typos.
  SCOPE: enforced by the PYTHON live engine only → the 4 Python-live modules (EURUSD_FailedNR7 + 3 MR) use it now; the
  other 15 still run as MQL5 EAs (their risk lives in the EA / portfolio_risk_percent.txt, NOT this map) until migrated.
  Backtest NOW reflects it too (2026-06-26): main() tags each trade with `trades_df["risk_pct"]=module→MODULE_RISK_PCT`
  (fallback BASE_RISK); portfolio_equity already reads a per-trade risk_pct col. Stress grid kept UNIFORM (drops the col).
  Report fixes: header now says "per-strategy fixed (0.10-1.00%/trade)"; blow-up cells show "BLOWN UP"/"BLOWN" not a
  complex CAGR (compute_stats guards final_eq<=0 → cagr=-100). **Result: per-strategy sizing cut max DD from ~-88%
  (uniform 1%, see stress grid) to -33.1% while keeping all R-stats identical. PF 1.52, +5,707R, every year green.**
- **LIVE overlap cap REMOVED (2026-06-26, user request):** the engine's duplicate-position guard
  (src/execution/engine.py) is now gated by new flag `LC.ALLOW_OVERLAP` (default **True**). The live engine will now
  STACK positions on the same symbol (matches the backtest). **Open risk stacks: N concurrent trades = N*risk_pct.**
  Live risk_pct default still 0.25%/trade. Flip ALLOW_OVERLAP=False to restore the one-position-per-symbol cap.

## USTEC DROPPED from live portfolio (2026-06-27)
User decision after reviewing MT5 backtest reports (`ustech.html` / `xausd.html`, period 2018.01.16–2026.06.19, H1).
**Reason — thin standalone edge:** USTEC PF **1.13**, ~**37%** steady-state drawdown, a 105-trade losing streak;
profit rode on a handful of runners only. **XAUUSD KEPT** (workhorse: PF 1.63, ~15–20% DD, +$29.5k on $3k).
**Parity confirmed FIRST (this is a quality call, not a bug-fix):** combined win rates matched Python within ~1pt on
every module — XAUUSD +2.8% count / −1.3pt win; USTEC long +11.6% count but −0.6pt win, short −5.4% / −0.8pt.

**Removed from (all 2026-06-27):**
- `portfolio_backtest_full.py` `main()`: USTEC registration commented out. **`build_ustec_trades()` logic LEFT INTACT** (uncomment to restore). Syntax-checked OK.
- MQL5 live `Setup_Strategy_Charts_For_VPS.mq5`: USTEC `AddItem` commented out (both branches); recompiled **0/0**.
- MQL5 files: `USTEC_H1D1_EMA20_Reclaim_EA.{ex5,mq5,log}` + `.tpl` → moved to `MQL5\Experts\_Retired_2026-06-27\`.
- Verification: `compare_final.py` (USTEC magic map commented out) + `python_baseline_per_module.csv` (2 USTEC rows removed).
- `VPS_Migration_Package/`: USTEC EA files deleted, setup script edited + recompiled **0/0**, README updated (9→8 EAs + symbol list), `VPS_Migration_Package.zip` rebuilt (verified 0 USTEC entries).

**STILL LIVE until the user acts** (read-only MT5 access — cannot click/type): USTEC keeps trading on local MT5 +
VPS until the user **either** re-runs `Setup_Strategy_Charts_For_VPS` (CloseExistingChartsFirst=true rebuilds charts
without USTEC) **or** closes the `USTEC.a` chart, then **re-migrates the VPS**. Safe to remove: USTEC SL/TP are
server-side, so any open USTEC positions still close at their stop/target after the EA is detached.

**NOTE — VPS package is otherwise stale:** it predates the 3 MR EAs (EURUSD/USDJPY/USDCHF MR sleeve) and still carries the
0.5% global-risk-override note. It is a Path-B (file-copy) backup only; the live VPS uses Path-A (MetaQuotes built-in
migration). Rebuild it fresh if Path B is ever actually used.

**Live MQL5 portfolio now = 8 EA files:** BTC_Stacked, JPY_ThreePair, US500_PDL, XAUUSD_Inside, EURUSD_FailedNR7,
+ 3 MR (EURUSD_MR_DipFade, USDJPY_MR_DipFade, USDCHF_MR_StretchFade).

## BRUTE-FORCE + FORWARD-VALIDATION of XAUUSD & USTEC edges (2026-06-27)
After dropping USTEC, user asked to brute-force search for the edge in XAUUSD + USTEC, then validate the top
candidates. Two stages, both reuse `scan_xauusd_all.py` / `scan_ustec_all.py` data+sim (CandleExports_2018 CSVs,
costs in: XAU 0.09px / USTEC 0.97px, no-lookahead, entry at signal-bar close).
- **Stage 1 — full scan** (39 strats × 9 RR, IS 2018-22 / OOS 2023-26). Outputs `xauusd_all_scan.csv`, `ustec_all_scan.csv`.
  Result: the TOP-ranked, most IS=OOS-stable edges on BOTH assets are the strategies already live — EMA20-reclaim
  longs + InsideDay(=InsideBreakout) + NR7. **No hidden better edge exists.** Gold edges PF 1.6-2.8 OOS; USTEC thin ~PF 1.2.
- **Stage 2 — strict 3-block forward holdout** (`validate_top_candidates.py` → `validate_top_candidates.csv`):
  train<=2022 / test 2023-24 / **forward 2025-26 = untouched holdout**; SURVIVOR = avgR>0 in all 3 blocks. 28/29 survived.
  Read the TRAIN block as all-weather truth (gold's huge forward = the 2024-25 rally, regime-inflated).
  - **XAUUSD = durable, top-tier.** InsideDay all-weather train avgR **+0.55 / PF 1.72** (quality king); EMA20-reclaim
    **+0.22 (RR7) → +0.34 (RR10)** — train avgR RISES with RR, so **gold genuinely wants higher RR (NOT just the rally)**;
    catch = win rate 19%→14%, deeper DD. H4Bull = recency-leaning (thin train).
  - **USTEC = real all-weather but THIN.** EMA20-reclaim train≈test≈forward ~+0.15-0.18 (NOT inflated → genuine, just
    low-octane, PF ~1.2). NR7_Short best (train +0.29, PF 1.34). `D1EMA50_EMA20_Reclaim_Hours` = cleaner M1 variant,
    8/9 yrs green. So USTEC drop was a QUALITY/DD call, not a validity call; re-adding small is defensible.
  - **RECENCY TRAP CAUGHT:** USTEC `InsideDay RR8/10` technically "survived" (train barely +0.03-0.14) but is a fraud —
    only 80 fwd trades, PF 3.5 all from 2025. Survivor flag ≠ real; flagged manually. Classic "fooled by recent regime".
- **Portfolio A/B test done** (`experiment_variants.py` → `experiment_variants_results.csv`, real engine): Baseline PF1.62/4358R/-31.6%;
  A gold RR10 PF1.73/5255R; B +USTEC PF1.55/5397R/-30.4%; C(A+B) PF1.64/6294R/-31.0%; MAX PF1.60/7677R/-35.4%.
  Full report written: `XAUUSD_USTEC_Edge_Report.md`. Gold RR sweep + break-even + heartbreak studies:
  `gold_reclaim_rr_detail.py`, `gold_breakeven_test.py`, `gold_mfe_heartbreak.py`, `gold_rr_sweetspot.py`.
  - Break-even REJECTED again (gold-specific, all triggers): never lifts PF, only chops SumR; sizing dominates it.
  - Gold near-miss ("+9R then -1R") = 0.76% of trades (~4/yr); once at +9R it finishes 92%. Fear > math.
  - Gold RR sweet spot = ~RR9 (shallowest DD -241R, streak 108 not 151, best train avgR). **User chose RR 8.8.**

## DEPLOYMENT — Book C (2026-06-27) — user decision: deploy all DISTINCT validated edges
**Final book = gold EMA20-reclaim RR 8.8 + re-added USTEC (D1EMA50-hours reclaim RR6 + NR7-short RR7, 0.10% ea).**
Portfolio backtest of final book: **PF 1.61, SumR 5,963R (+37% vs pre-USTEC baseline), MaxDD -30.9%, N 12,895** — PF held,
drawdown slightly better, +37% R. (NOT MAX: excluded the extra gold-long modules = concentration; excluded H4Bull = redundant;
excluded USTEC InsideDay RR10 = recency fraud.)

**PYTHON (source of truth) — DONE + verified:**
- `portfolio_backtest_full.py`: build_xauusd M2 RR 7→8.8; build_ustec M1 swapped to D1EMA50-hours (D1 EMA50 gate + hours 08-18,
  module renamed `USTEC_D1EMA50_Reclaim`); USTEC re-enabled in main().
- `src/strategy/module_meta.py`: MODULE_META USTEC_EMA20_Reclaim→USTEC_D1EMA50_Reclaim; MODULE_RISK_PCT USTEC_D1EMA50_Reclaim 0.10,
  USTEC_NR7_Short 0.16→0.10. Backtest reproduces the experiment numbers exactly.

**MQL5 (live EAs) — EDITED + COMPILED 0/0, parity-reviewed:**
- `XAUUSD_H1D1_Inside_Breakout_EA.mq5`: M2_RewardR 7→8.8 (only change; M2 logic already matched Python).
- `USTEC_H1D1_EMA20_Reclaim_EA.mq5` (un-retired): M1 rebuilt to D1EMA50-hours — D1 gate iMA EMA200→EMA50, added M1_StartHour=8/
  M1_EndHour=18 session filter (broker time, inclusive), tag→USTEC_D1EMA50_Reclaim_Long, M1 risk 0.19→0.10, M2 risk 0.16→0.10.
- `Setup_Strategy_Charts_For_VPS.mq5`: USTEC AddItem un-commented (both branches). USTEC template restored to Templates.
- Templates carry NO pinned inputs → compiled defaults (RR8.8, risks 0.10) take effect on apply.

**STILL TODO (user-driven, I have read-only MT5):** (1) EMPIRICAL parity = headless tester backtest of the 2 edited EAs vs Python
(needs MT5 CLOSED; logic parity already confirmed by review). (2) User re-runs Setup_Strategy_Charts_For_VPS + re-migrates VPS.
**Parity caveat to confirm empirically:** USTEC hours filter uses broker server-time hour of the signal bar — same broker as the
CSV export, so should match, but the headless backtest is the proof.
