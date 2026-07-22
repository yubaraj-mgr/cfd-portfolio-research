# PRE-REGISTRATION -- USDJPY_Long stacking study (Agent A: stack anatomy)

Written BEFORE any result was computed. Recorded verbatim from the brief so the
study cannot be moved after the fact.

Date: 2026-07-22
Module under test: `USDJPY_Long` -- `MODULE_META["USDJPY_Long"] = ("USDJPY.a","long",48,True)`,
`MODULE_RISK_PCT["USDJPY_Long"] = 0.68` (% equity per position), `allow_overlap=True`.

## The question

USDJPY_Long has allow_overlap=True, so it STACKS: it opens a new position on every fresh
signal bar even while previous ones are open. The user observed 3 live positions opened on
consecutive H1 bars (2026-07-17 00:00 / 01:00 / 02:00) at 162.303 / 162.331 / 162.459 --
entries within 0.156 (0.10%) -- with stops ALL at ~161.986-161.994, i.e. effectively THE
SAME STOP. So one adverse move kills all three at once: it behaves as ONE ~2.06% bet, not
three independent 0.68% bets. Historically USDJPY_Long has stacked up to 12 deep = 8.16% of
equity on one instrument with (probably) one shared stop.

USER'S QUESTION: are the stacked USDJPY entries genuinely UNIQUE trades, or the same trade
in N pieces -- and is the stacking worth it?

## PRE-REGISTERED DECISION RULE (fixed BEFORE results; do not move it after)

This desk's standing findings that set a HIGH bar for any change:

- memory `overlap-is-leverage`: book-wide overlap ON vs OFF = +6,256R/-216DD (ret/DD 28.9)
  vs +1,901R/-64DD (ret/DD 29.8). Stacking multiplies return AND drawdown ~3.4x;
  risk-adjusted return is UNCHANGED. It is a SIZE dial, not an edge. Per-MODULE overlap
  improves that module's ret/DD, but book-level CORRELATED drawdown eats the benefit.
- memory `risk-sizing-drought-stress`: PER-MODULE REWEIGHTING IS OVERFIT (wins in-sample,
  loses OOS). Capping ONE module's stack is per-module tinkering -> strong prior it fails OOS.
- the ISOLATED-vs-PORTFOLIO trap (memory `gold-fast-trend-gate-null`): a change that looks
  great for the module alone can HALVE book return. Judge at BOOK level, always.

ADOPT a stack cap ONLY IF ALL of:

  (a) it improves the BOOK's return/maxDD ratio (not merely USDJPY's), AND
  (b) it survives the 3-block holdout (train <=2022 / test 2023-24 / forward >=2025) with no
      MATERIAL loss (block sum < -5R or avgR < -0.02R = fail), AND
  (c) the benefit is not concentrated in one regime/window (a window may VETO only if it
      spans >= 5 years or >= 100 trades), AND
  (d) it is not a data-quality artifact.

Otherwise the honest answer is KEEP STACKING AS IS, and say so plainly. A clean "no change"
is a complete, high-value result.

## Scope of THIS agent (Job A -- stack anatomy)

Job A is DESCRIPTIVE, not a change proposal. It measures whether the stacked entries are N
independent bets or 1 bet in N pieces. It does NOT by itself adopt or reject anything; the
adopt-rule above binds any cap proposal that follows from it.

Pre-registered measurements (fixed before running):
1. Stack-depth distribution: trade-weighted and TIME-weighted (fraction of open-position
   hours at depth >= 2 and >= 4); max, median, p95.
2. Entry clustering per stack episode: first-to-last entry spread in price, in %, and as a
   MULTIPLE OF THE MODULE'S STOP DISTANCE.
3. Stop clustering per episode: spread of stop levels as a % of the mean stop distance.
   Pre-registered threshold from the brief: stops within ~10% of each other = "shared stop".
4. Shared fate: fraction of episodes where ALL positions exit on the SAME bar; correlation
   of r_net between positions in the same episode (pooled within-episode pair correlation);
   fraction of pairs sharing the same exit reason and the same P&L sign.
5. True concentrated risk: distribution of TOTAL simultaneous risk (% of equity) and of the
   loss actually realised if one adverse move sweeps the shared stop. Max and p99, compared
   to the nominal "0.68% per trade" framing.

Pre-registered verdict wording:
- "1 BET IN N PIECES" if entries span a small fraction of one stop distance AND stops cluster
  tightly AND within-episode r_net correlation is high AND most episodes exit together.
- "N INDEPENDENT BETS" if entries are spread over multiples of a stop distance, stops differ
  materially, and outcomes decorrelate.
- Anything in between is reported as the measured number, not rounded to a story.

## DATA-QUALITY WINDOW (mandatory gate, resolved BEFORE running)

`research/data_quality/DEEP_DATA_MANIFEST.md` (regenerated 2026-07-11) records:

    | USDJPY.a_H1.csv | dukascopy | H1 | 2000-01-03..2026-07-06 | clean from 2000 | CLEAN |

MEMORY (`deep-data-manifest`) warns "USDJPY H1 fake pre-2023 / daily-bar backfill 2018-2022
-> only ~3.6yr real H1". That warning describes the OLD file and is **STALE**:
`research/dukascopy/data/USDJPY.a.PROVENANCE.txt` records that on 2026-07-06 the truncated
Dukascopy pull (started 2018-01-24, 2018-22 synthetic) was REPLACED by a clean IC Markets
export covering 2000-01-03..2026-07-06; the old file is kept as
`USDJPY.a_H1.csv.dukascopy_trunc_bak`. The manifest was re-run 2026-07-11 against the new
file and marks it CLEAN from 2000.

This study **independently re-verifies** that claim (bars/day per year, zero-range %, max
weekday hole) and prints the check in its output. It does not take provenance on trust.

Ledger choice, forced by the above:
- USE `research/dukascopy/output/portfolio_trades.csv` (mtime 2026-07-07, i.e. built AFTER
  the 2026-07-06 data refresh; 1,563 USDJPY_Long trades, 2000-11..2026-07). It carries
  `entry_px`, `stop_dist`, `side`, `reason` -- required for stop/entry clustering.
- DO NOT use `research/stop_audit/ref_mini_v5_deep_trades.csv` for USDJPY (mtime 2026-07-04,
  i.e. built on the OLD dirty file; only 391 USDJPY_Long trades starting 2019-04). Using it
  would put the whole study on the known-fake 2018-22 backfill.

Analysis window: **2000-11-15 .. 2026-07-01** (full clean span of the post-refresh ledger).
If the independent DQ check contradicts the manifest, the window is cut to the verified-clean
years and that is stated LOUDLY in the output.
