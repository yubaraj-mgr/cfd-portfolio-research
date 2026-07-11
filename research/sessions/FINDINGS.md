# Gold intraday session-long — REJECT-CONFIRM on deepest data (2026-07-11)

**Ask:** with the new Dukascopy gold M1/M5 files (from the user's desktop) and a PROPER
session box, re-confirm the gold lower-timeframe reject at the finest resolution.

**Result: NULL, as expected.** Gold intraday session-long is cost-dominated; the 0.19
spread over tight M1/M5 stops eats any gross edge. Confirms [[gold-lower-timeframe-rejected]]
at M5 (clean 2007+) and M1 (clean 2009+), now with correctly-anchored sessions.

## First: the session box (why the prior NY hunt was sloppy)
The 2026-07-09 NY hunt used a hand-waved "17:00-21:00 server" window with no idea what
timezone the candles were in. Fixed here: `research/sessions/tz_probe.py` pins it from
the data — the daily gold break sits at **00:00 stamped** and Friday's last bar at 23:00,
both = **17:00 New York**. So our MT5 candles are **GMT+2 (EST) / GMT+3 (EDT), DST-aligned
to America/New_York** (00:00 server = 17:00 NY = gold rollover). NOT UTC. Same clock as
live BlackBull -> the box is live/backtest-consistent.

`research/sessions/session_box.py` ports the LuxAlgo Sessions logic onto that verified
clock: server->UTC, tag Sydney/Tokyo/London/NY (LuxAlgo UTC windows) + a DST-correct
ny_equity session, and build per-session OHLC boxes (open/high/low/close/mean/session-VWAP/
range). Self-verify (2024-03-14) reproduces the right UTC spans incl. the DST-shifted
ny_equity 14:00-19:00Z. This is the reusable session infrastructure the desk was missing.

## The reject-confirm (research/sessions/gold_intraday_reject.py)
XAUUSD M5 (1.34M bars, 2007-2026) and M1 (2009-2026), 4 non-ORB LONG families fired in the
PROPER NY / London sessions, source-of-truth pbf.sim + pbf.apply_costs (honest **0.19** gold
spread), 3-block holdout, one/day, stop 1.25*ATR14, RR5. Reports the per-trade cost drag.

### M5 result: 0 of 8 survivors. avg cost tax +0.154 R/trade.
| session | family | net avgR | gross | costR | PF | note |
|---|---|---|---|---|---|---|
| NY  | sess_momentum  | -0.257 | -0.080 | 0.177 | 0.72 | negative gross |
| NY  | ema20_pullback | -0.231 | -0.074 | 0.157 | 0.73 | negative gross |
| NY  | vwap_reclaim   | -0.143 | -0.029 | 0.114 | 0.83 | negative gross |
| NY  | sess_breakout  | +0.022 | +0.140 | 0.118 | 1.03 | only real gross edge; spread -> breakeven; **train<=2022 NEGATIVE (-0.04)** = recency/momentum costume |
| LDN | sess_momentum  | -0.200 | -0.025 | 0.175 | 0.78 | negative gross |
| LDN | ema20_pullback | -0.170 | +0.003 | 0.173 | 0.81 | spread eats it |
| LDN | vwap_reclaim   | -0.169 | +0.011 | 0.180 | 0.81 | spread eats it |
| LDN | sess_breakout  | -0.051 | +0.090 | 0.141 | 0.94 | spread eats it |

**Reading:** the ONLY positive-gross families are the breakouts (a momentum costume) and two
London reclaims at ~+0.01 gross. Every one nets negative after the 0.19 spread. The single
breakeven (NY breakout, PF 1.03) has a NEGATIVE training block and only earns 2023+ =
recency mirage, fails the survivor gate. Nothing new, nothing diversifying.

### M1 result: 0 of 4 survivors (NY). avg cost tax +0.294 R/trade (~2x M5's).
| session | family | net avgR | gross | costR | PF | note |
|---|---|---|---|---|---|---|
| NY | sess_momentum  | -0.393 | -0.000 | 0.392 | 0.65 | gross breakeven, cost tax +0.39 |
| NY | ema20_pullback | -0.281 | +0.012 | 0.294 | 0.73 | spread buries it |
| NY | vwap_reclaim   | -0.253 | +0.011 | 0.264 | 0.75 | spread buries it |
| NY | sess_breakout  | -0.129 | +0.096 | 0.225 | 0.86 | best gross (+0.096) STILL nets negative — worse than M5 (where it was breakeven) |

**Reading:** on M1 the finer bars mean tighter ATR stops, so the fixed 0.19 spread is a
BIGGER fraction of each trade (cost tax +0.294 avg vs M5 +0.154). Every family nets
negative — including the breakout that reached breakeven on M5. The cost tax scales up
exactly with the timeframe, which is the whole reason lower-TF gold is dead.

**Combined M5+M1: 0 of 12 survivors.** Cost tax M5 +0.154 -> M1 +0.294, monotone with TF.

## Verdict
NULL at the finest resolution. Gold trends on the daily/H1 and is TIGHT intraday relative to
its 0.19 spread — lower timeframes just multiply the cost tax. The data being available
(M1 clean 2009+, M5 clean 2007+) does NOT reopen the edge; the blocker was always COST, not
data. Joins [[gold-lower-timeframe-rejected]] [[monthly-bias-null]] [[ny-session-us500-null]].
Kill scripts: research/sessions/gold_intraday_reject.py (+ tz_probe.py, session_box.py infra).

---

# Live-book SESSION AUDIT (2026-07-11, live_book_session_audit.py)

**Ask:** on the live book's own backtest (frozen mini-v5 deep trades, 16,030 trades
2000-2026), which session does each module earn in, and where inside the session —
first 1-3h, mid, or end? DESCRIPTIVE (hour-FILTERING already null, [[monthly-bias-null]]).
Entries tagged with the VERIFIED server clock (tz_probe) -> UTC -> exclusive partition
(Asia 00-07Z / London 07-13Z / LDN+NY 13-16Z / NY-late 16-22Z / Off 22-24Z) + LuxAlgo
session thirds.

## Headlines (all-history)
- **Book by session: Asia is the quiet king** — Asia +0.311 avgR (n=4,642) > London +0.276
  > LDN+NY +0.255 > **NY-late +0.150** > Off +0.124. Our book is a swing/momentum desk:
  its entries taken in Asia hours (mostly gold reclaim + AUDJPY at Tokyo) run the best;
  the US afternoon is its WORST window, not its best.
- **Inside NY: the money is the FIRST 3 hours** (+0.252, n=4,534); mid-NY (~NY lunch,
  17-18Z) is the dead zone (+0.089; 17Z +0.06, 18Z +0.08); last 3h recovers (+0.23).
  Tokyo: open+mid good (+0.30/+0.33), last 3h fades (+0.19). London: FLAT thirds
  (+0.28/+0.29/+0.24) — no timing structure.
- **Gold reclaim (the P&L engine): monotone decay through the day** — Asia +0.46 (n=2,249)
  -> London +0.23 -> overlap +0.22 -> NY-late +0.07 (n=1,746). Big-n and a clean gradient.
- Small-n sparkle (do NOT trade on these): structure modules' overlap avgR ~+1.0-1.2 on
  n=28-58; GBPJPY_BOS NY-late +1.06 (n=32).
- ORB is CLOCK-BOUND by design (85% of entries 14-16Z = the NY open) — the book already
  owns the "best NY hours" via ORB's trigger.

## The stability check kills any gating idea (again)
Block split (<=2022 / 23-24 / >=2025): the session RANKING does not hold. NY-late goes
+0.044 train -> +0.300 test -> +0.714 fwd; in 2025-26 ALL partitions sit ~+0.70-0.82 (gold
bull lifts everything, no gap). Gold reclaim's NY-late weak spot (-0.105 train) FLIPPED
POSITIVE in test (+0.446) AND fwd (+0.858) — cutting late-NY gold entries would have cost
real money in 2023+. Exactly the rank-instability that killed skip-bad-hours
([[monthly-bias-null]], rank-corr -0.25). **No session/hour gate. Levers stay capital +
global risk dial.**

## Honest summary for the user
Best session all-history = Asia entries; best NY slice = first 3 hours; NY lunch = dead;
London = flat. But the pattern is NOT stable era-to-era, so it's a map of where the book
HAS earned, not a dial to turn. Script: research/sessions/live_book_session_audit.py.

## Per-module WIN/LOSS anatomy (module_winloss_by_session.py, same day)
Where each module's win-R is earned vs its loss-R bleeds (share of module totals):
- **XAUUSD_EMA20_Reclaim**: earns OVERNIGHT — Asia 29% of wins vs 24% of losses, best 3h
  03-06Z (+0.51); US afternoon treads water (18-21Z +0.03, 18% of wins vs 21% of losses).
- **XAUUSD_InsideBreakout**: positive in EVERY session; best 15-18Z (+1.04) = NY open. No bleed zone.
- **AUDJPY_Long**: Tokyo-clocked by design; the tail that slips to 06-09Z loses (-0.21, n=112).
- **US500_ORB**: mechanical 14-16Z; fine.
- **USDJPY_Long**: London is its money (46% of wins, 09-12Z +0.55); **NY-late is its bleed
  (net -11.3R, win% 26 vs ~46-50 elsewhere, 8% of wins vs 18% of losses)**.
- **US500_CHOCH**: **London-morning entries NET NEGATIVE (-11.1R; 30% of losses vs 16% of
  wins)**; the LDN+NY overlap is its payday (+68.6R, 38% of wins) — US structure signals
  before the US open are premature; the real move needs NY.
- **US500_BOS**: same shape milder (London -4.0R net; NY-late best +39.5R).
- **GBPJPY_CHOCH/BOS**: London loss-heavy (41%/36% of losses vs 33%/29% of wins), pay in
  the overlap / NY-late.
- **AUDJPY_CHOCH**: Asia is its grind (34% of losses vs 24% of wins, net +2R); overlap pays.
- **EURUSD_MR_DipFade**: NY-late-clocked by design (76% of trades), pays there.

**Recurring motif:** pre-US-open London entries on US-linked structure bleed; US-afternoon
entries on JPY momentum bleed; gold reclaim earns overnight; gold breakout earns at the NY
open. **But**: every red cell is small-n (48-79 trades) and the block-stability check above
already showed these session skews flip era-to-era (gold's NY-late weakness was train-only).
Total net-negative-cell bleed is ~-30R against a +3,968R book = noise-sized. NO gating;
map, not dial.
