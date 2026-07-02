# ASSUMPTIONS — H1 Compression Breakout Runner v1.0 engine

Binding spec: `research/breakout_runner/SPEC.md`. Engine: `research/breakout_runner/engine.py`.
Everything below is a judgment call the spec left open, a house honesty convention, or a data
fact. Nothing here changes a spec rule.

## 1. Data sources and ACTUAL coverage (honest)

H1 + Daily from `research/dukascopy/data/` (`{SYM}.a`), WTI from
`research/diversifier/commodity_deep_data/`. H4 = resampled from H1 (see sec 3).

**Data finding: two files are DAILY bars mislabeled as H1 in their early years.** The loader
trims any leading stretch until >=90% of the next 200 bar-gaps are exactly 1h. Post-trim
usable H1:

| spec symbol | data file  | usable H1 from        | note |
|-------------|-----------|------------------------|------|
| XAUUSD      | XAUUSD.a  | 2004-06-11             | full |
| BTCUSD      | BTCUSD.a  | **2023-05-19**         | file starts 2021-05 but is 1 bar/day until then (225 bars in 2021, 365 in 2022) |
| NAS100      | USTEC.a   | 2013-05-02             | sparse before |
| US500       | US500.a   | 2013-05-03             | sparse before |
| USOIL       | WTI       | 2011-09-23             | full |
| USDJPY      | USDJPY.a  | **2022-10-21**         | file starts 2018-01 but is 1 bar/day until late 2022 (~260 bars/yr 2018-2021) |
| GBPJPY      | GBPJPY.a  | 2000-01-03             | full |
| EURUSD      | EURUSD.a  | 2000-01-03             | full |

All end 2026-06-26/27. Spec asks 2018-01-01+; BTCUSD and USDJPY therefore have only ~3 and
~3.7 years of genuine H1 — their results must be reported with these actual periods, not
2018+. Summary JSON records per-symbol `data_range` + `trim_note`.

**M15 coverage (Version B):** on disk `US500.a_M15.csv` and `USTEC.a_M15.csv`
(2015-01-02 -> 2026-06-26, Dukascopy feed = same feed as the H1). The other six were
pulled READ-ONLY from the BlackBull terminal 2026-07-02 (`pull_m15_bb.py`, saved to
`data/mt5_broker_blackbull/{ds}_M15_bb.csv`, never git-added). The pulled files nominally
start 2008–2019 but have a daily-granularity head; **genuine sustained M15 starts
2020-06-17 on all six** (>=90% of the next 400 bar-gaps exactly 15min). BB server time
matches the Dukascopy file time at shift 0h (gold H1 join: median |dC| 0.255 at +0h vs
8.4 at +/-1h). Cross-feed basis (BB M15 vs engine H1 feed), median |H1-close diff| /
median ATR14: XAU 0.019, GBPJPY 0.022, EURUSD 0.023, BTC 0.074, USDJPY 0.077 — small;
**USOIL 0.55 — USOIL Version B results are feed-basis-polluted and unreliable**. Version B
runs and the window-matched A-vs-B comparison: `run_version_b.py` -> `out/RESULTS_B.md`.

**Volume:** the spec lists H1 tick-volume SMA20 as an indicator but NO score or rule uses
volume. Per instruction, nothing volume-dependent is implemented (Dukascopy tick volume is
present but ignored).

## 2. House honesty overlay (2026-07-02 re-cost conventions)

- Signals only on COMPLETED H1 candles; Version A enters at the next H1 open.
- Exit checks run on the ENTRY bar too.
- A bar whose OPEN is at/through the active stop fills at the OPEN (gap-aware), not the stop.
- Same-bar ambiguity is resolved PESSIMISTICALLY (details sec 5).
- Swap = `SWAP_FRAC_NIGHT` convention copied verbatim from `portfolio_backtest_full.py`:
  calendar nights x signed fraction-of-price x entry_px / stop_dist (scale-free, no 7/5
  factor). CM1 reported with and without swap.

## 3. Multi-timeframe alignment (zero lookahead)

- H1 signal close time `tc` = bar open + 1h (bars keyed by open time in the csvs).
- D1: bar dated D has close_time = D + 1 day 00:00; usable iff close_time <= tc.
- H4: resampled from H1, anchored to 00:00 server time (groups 00/04/08/12/16/20);
  close_time = grid open + 4h; usable iff close_time <= tc. On short sessions (early Friday
  close) this waits LONGER than strictly necessary — conservative, never lookahead.
- Equality (`close_time == tc`) counts as usable: a candle that closes at the same instant
  the H1 signal closes contains only past data. The dangerous direction (close_time > tc,
  bar still forming) is excluded.
- Cross-check (`engine.py selftest`): our H4 resample vs `BTCUSD.a_H4.csv` on the hourly
  zone = 6,668 joint bars, 99.99% exact OHLC match; the only mismatch is the reference
  file's final, still-forming bar.
- D1/H4 indicator values are taken AT the mapped completed bar (EMA200 "20 candles ago" =
  20 D1 bars before that mapped bar, etc.).

## 4. Indicator conventions

- **ATR14 (H1 and H4)** = 14-bar SIMPLE moving average of True Range — the house convention
  (`portfolio_backtest_full.py`, `drought_hunt_helpers.py`). Spec does not fix the smoothing.
- **ADX14** = standard Wilder (RMA alpha=1/14 on DM/TR, RMA of DX).
- **EMAs** = pandas `ewm(span=N, adjust=False, min_periods=N)`.
- **BB Width (20,2)** = (upper - lower) / middle = 4 x std20(population, ddof=0) / sma20.
  Only its RANK matters (25th-percentile test), so the normalization choice is immaterial.
- BBW percentile (sec 11.3): current BBW (at i-1, the candle before breakout) must be
  <= the 25th percentile of the rolling 100 completed values ENDING at i-1 (window includes
  the current value; `rolling(100).quantile(0.25)`).
- Wick ratio (sec 10.5): ((high-max(o,c)) + (min(o,c)-low)) / (high-low); candles with
  high==low are skipped, i.e. the 10-candle average is over the remaining candles.
- Any NaN in a required input (warm-up, <20 D1 history, <10 H4 history) invalidates the
  signal candle entirely (no trade), rather than scoring a NaN comparison as a free 0.

## 5. Same-bar / intra-bar tie-break rules (all PESSIMISTIC)

Signal candle index = i; entry bar = i+1; R = 1.8 x H1 ATR14 at the SIGNAL close (sec 18).

Per-bar processing order (mirrored for shorts):
1. **Pending time stop** -> exit all at this bar's OPEN.
2. **Open-gap checks** (the open is the bar's first print, so order IS proven):
   open at/through stop -> full exit at open; open at/beyond +3R -> partial fills at the
   OPEN (better than +3R: honest gap fill); open at/beyond +1.5R -> BE stop live for the
   REST of this bar.
3. **Intra-bar stop check FIRST**: if the bar's adverse extreme touches the active stop,
   the stop path wins EVERY ambiguity — even if the same bar also touches +1.5R/+3R.
4. **Intra-bar triggers arm with no same-bar benefit**: a +3R touch (stop not hit) fills
   the 50% partial at exactly +3R and moves the runner stop to BE effective from the NEXT
   bar's checks; a +1.5R touch arms BE the same way. A bar that touches +1.5R and also
   trades below entry does NOT get the BE exit that bar (order unprovable).
5. **Emergency failed-breakout exit (sec 21)** at the CLOSE, only if +1.5R was never
   touched. A same-bar +1.5R touch suppresses it legitimately: the close is by definition
   the LAST print, so the touch came first (order proven). Long: close < original
   range_high; short: close > original range_low; checked on the entry bar too.
6. **Runner trail (sec 20)** updated only at completed H1 closes, only after the partial:
   stop = tightest-of(current stop, highest_close_since_entry -/+ 2.5 x **current-bar H1
   ATR14**, breakeven). "highest close since entry" includes all completed closes from the
   entry bar on. Spec says "2.5 x H1 ATR14" without fixing the timestamp; the trail
   recomputes with the ATR of each completed close (never-loosen guard handles ATR swings).
7. **Time stop (sec 22)**: the entry bar counts as the 1st completed candle after entry
   (entry is at its open). If +1R was never TOUCHED intra-bar (high >= entry + 1R) by the
   close of the 8th candle, exit at the next H1 open.
8. **+3R partial**: books 0.5 x r_partial + 0.5 x r_runner (position accounting, sec 8
   below). The partial price is +3R exactly unless the bar OPENED beyond it.

Failed-breakout definition (secs 10.4/13.5): candle j closes beyond its own prior
20H range (range of the 20 candles before j); it FAILS if any of the next 3 completed
candles closes strictly INSIDE that old range (range_low < close < range_high). The event
is timestamped at the CONFIRMING candle (when it becomes knowable — no lookahead) and
counted in a 48-candle window ENDING AT (and including) the signal candle. Chop item 4
counts both directions; Fakeout item 5 counts only the signal's direction.

Score windows: Chop items include the signal candle (spec gives no "before breakout"
qualifier there): H1 ADX at i, wick average over i-9..i, 48-candle fail window ending i.
Compression (sec 11 says "before the breakout candle") uses i-1 values everywhere: ATR,
ATR-SMA50, BBW + percentile, 10/50 range averages, previous close; range_size < 3 x ATR14
uses ATR at i-1. Expansion/Fakeout (sections 12/13, "on the breakout candle") use ATR14 at
the signal close (includes candle i's TR — consistent with sec 12 item 5 "ATR current"
and sec 18's stop ATR).

Exit-reason labels: `stop` (initial), `be_stop` (BE armed, no partial), `fakeout_exit`
(sec 21), `time_stop` (sec 22), `runner_trail` (partial fired, runner stopped above/below
entry on the trail), `partial+runner` (partial fired, runner stopped exactly at BE),
`end_of_data` (mark-to-market at the final close; rare). `exit_price` on partial trades is
the RUNNER's exit; the partial price is in `partial_px`.

`dt_signal`/`dt_entry` = bar OPEN timestamps (csv convention). `dt_exit` = bar open for
open-fills (gaps, time stop), bar close (open+1h) for intra-bar/close exits.

## 6. Re-entry pause (sec 23) and signal gating

- "Loser" = **r_gross < 0** (pre-cost), so the trade LIST is identical across cost models
  and the CSV's five r-columns describe the same trades. Min-lot-skipped and M15-skipped
  signals are not trades and do not count.
- After the 3rd consecutive loser exits on bar e, signal candles e+1 .. e+20 are ignored;
  the first permitted signal candle is e+21.
- One trade per symbol; signals while a position is open are DROPPED (not queued). A signal
  on the same close where a position just exited is allowed (the book is flat at that
  close). A pending signal whose next-bar entry cannot happen (still open / caps) lapses.

## 7. Version B (sec 17) decisions

- The 4 observed M15 candles are those with open times in [tc, tc+1h); if fewer exist
  (session end), only those are used — no confirmation => skip (spec).
- Per M15 candle, in order: (a) if a pullback candle exists and this candle's high breaks
  above it (long) -> ENTER; (b) else if this candle CLOSES back beyond the breakout level
  -> invalidate, skip; (c) else if its low comes within 0.5 x H1-signal-ATR of the level
  (low <= level + 0.5xATR; a dip through the level without a close beyond still qualifies)
  -> it becomes the (latest) pullback candle. The trigger is the MOST RECENT qualifying
  pullback candle's high/low; the entry candle must be a LATER candle.
- Entry fill = pullback-high (stop order) or the candle's open if it opened beyond (worse
  fill, honest). A trigger candle that later closes back below the level still counts as an
  entry (the stop order fired intra-bar); management handles the rest.
- `dt_entry` for B = the trigger M15 candle's CLOSE time (intra-candle instant unknowable).
- Management runs on H1 bars from bar i+1 (which contains all 4 M15 candles), using the
  FULL bar's OHLC — its pre-entry range can count against the trade (pessimistic). Open-gap
  logic is skipped on that entry bar (its open predates the entry). Stop distance = same
  1.8 x signal-candle H1 ATR14.

## 8. Money accounting — on the POSITION

- Equity starts at **$12,000**, compounds; sizing at entry uses current equity.
- `risk_usd = equity x risk% / 100`; `lot_ideal = risk_usd / (stop_dist x USD_PER_UNIT)`.
- **Ideal lot < broker minimum => trade SKIPPED** (spec sec 19 + house rule — never force
  up to min). Otherwise lot rounds to the NEAREST volume step (house rule, commit 8580b).
- Realized P&L books the ACTUAL rounded lot: `pnl = r_net x lot x stop_dist x USD_PER_UNIT`,
  credited at the FINAL exit (partial cash-flow timing inside the trade is not modeled for
  equity; swap legs ARE timed, sec 9).
- R accounting with a partial: `r = 0.5 x r_partial_leg + 0.5 x r_runner_leg` — the
  position's R, not an indicator's.
- The signal/exit PATH is cost-model-independent; the equity path (and min-lot skips, which
  depend on compounded equity) uses the cost model selected with `--cost`.

Contract specs (from `research/drought_hunt2/blackbull_universe.csv`, per task instruction):

| symbol | USD per 1.0 price unit per lot | vol_min = step |
|--------|-------------------------------|----------------|
| XAUUSD | 100    | 0.01 |
| BTCUSD | 1      | 0.01 |
| NAS100 | 1      | 0.10 |
| US500  | 1      | 0.10 |
| USOIL  | 1      | 1.00 (1-barrel micro) |
| USDJPY | 100000/145 = 689.7 | 0.01 |
| GBPJPY | 689.7  | 0.01 |
| EURUSD | 100000 | 0.01 |

JPY-quote conversion uses a FIXED USDJPY=145 (pbf tick-value convention; sizing-only
approximation). NOTE a known conflict: pbf's `TICK_VALUE_USD` implies $100/point for
US500.a; the BlackBull universe csv says contract_size 1.0 => $1/point. The task binds the
universe csv, so $1/point is used for US500/NAS100 min-lot math here.

## 9. Cost models

All costs charged in R = price-units / stop_dist; round-trip spread+commission+slippage on
the TOTAL volume (both halves round-trip exactly once).

Spreads (price units):

| symbol | CM1 real (house-measured)            | snapshot (universe csv) | CM2/CM3 base = max |
|--------|--------------------------------------|-------------------------|--------------------|
| XAUUSD | 0.19 (429k-bar median, re-cost 26-07-01) | 0.20               | 0.20  |
| BTCUSD | 12.05                                | 12.00                   | 12.05 |
| NAS100 | 0.97                                 | 2.00                    | 2.00  |
| US500  | 0.41                                 | 1.12                    | 1.12  |
| USOIL  | per-entry-bar SPREAD col x 0.001; fallback 0.050 (median of nonzero; col populated only from 2023-12) | 0.12 | 0.12 |
| USDJPY | 0.002                                | 0.001                   | 0.002 |
| GBPJPY | 0.009                                | (0 in csv -> n/a)       | 0.009 |
| EURUSD | 0.00003                              | (0 in csv -> n/a)       | 0.00003 |

- **CM0**: zero cost ("edge before costs").
- **CM1** broker-realistic: CM1 spread + FX commission ($7/lot round-trip on USDJPY/GBPJPY/
  EURUSD, pbf convention) + swap. `r_cm1_noswap` = same without swap (spec sec 25).
- **CM2** conservative: max(CM1, current snapshot) spread + **slippage defined as 0.5 x
  that spread per round trip** (i.e. total friction 1.5 x spread) + commission + swap.
- **CM3** stress: 2x spread AND 2x slippage (= 3.0 x CM2-base spread total) + commission +
  swap (commission/swap NOT doubled — spec says 2x spread and slippage).
- **Swap**: `SWAP_FRAC_NIGHT` (long, short) fractions copied from portfolio_backtest_full
  (BlackBull 2026-07-02 snapshot, today's rate level applied to all history — forward-
  looking model; ZIRP-era true drag was smaller). Calendar nights per LEG: the +3R half
  pays nights(entry->partial) x 0.5 weight, the runner half nights(entry->final) x 0.5.
  Positive-swap sides (e.g. gold short, JPY-pair long) CREDIT.

## 10. Portfolio mode (sec 24)

- Max 2 open trades, max 0.50% total INITIAL open risk (initial risk% of each open trade
  counts until its FINAL exit — conservative), max 1 trade/symbol.
- Competing same-open entries ranked by Net Regime Score (side's trend + comp + exp - chop
  - fakeout), ties by the spec order XAUUSD, BTCUSD, NAS100, US500, USOIL, USDJPY, GBPJPY,
  EURUSD. Rejected candidates are dropped, not queued.
- Entries at a timestamp are judged against positions open BEFORE that bar (a position
  exiting during the same bar does NOT free its slot for that instant — conservative).
- Shared compounding equity; per-symbol pause rule as in single mode.

## 11. Known engine limitations (honesty)

- Max-DD% is computed at trade-close granularity (no intrabar open-equity mark), so true
  peak-to-trough is deeper than reported.
- H1 bars are assumed to close at open+1h for D1/H4 gating and dt_exit stamps (short
  session-end bars close earlier in reality — conservative for gating, cosmetic for stamps).
- Fixed USDJPY=145 sizing conversion (sec 8).
- Version B on symbols without local M15 requires an MT5 pull first (sec 1).
