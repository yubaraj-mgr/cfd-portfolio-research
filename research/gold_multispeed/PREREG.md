# PRE-REGISTRATION — Multi-speed gold-trend family study

Written 2026-07-11 BEFORE any family config was run. Amended once (Amendment 1, below)
after a 3-lens adversarial audit of this spec — still before any run. This file is the
receipt that the thesis, the family, and the kill lines were fixed in advance.

Registration scope: this is the un-park test named VERBATIM in `srb-slow-gold-break-park`
(its condition 1). `door1-gate-park` does NOT name this study — its own revisit condition
is "a 2nd independent gold drought gives n=2" — so Door-1 is informed by this study but
is never converted by it (see verdict mapping). NOT a re-run of a settled null
(`gold-doors-null` killed the 3-door COMBO; the SRB park names this study as the exit).

## Thesis (economic why, stated first)

Gold's trend edge is not one speed. The book harvests FAST gold trend (H1 EMA20 reclaim,
inside-bar breakout). Claim: a SLOW breakout speed (multi-week highs) harvests the same
underlying trend persistence on a DIFFERENT regime clock — it pays in slow-grind years
where fast whipsaws (2013-17 type) and underperforms fast in explosive years (2018-22 /
2023+ type). If true, slow speeds form a FAMILY: many settings work, the drought payment
appears across the whole slow region MATERIALLY (not hair-positive), and a slow member
earns a portfolio seat that simply scaling book gold cannot replicate. If false, SRB was
one-config luck and its park converts to KILL.

Honesty disclosure (pre-registered): adjacent Donchian-N members are heavily NESTED
(near-clone trade sets). "k of 5 members pass" is NEVER cited as independent replication;
the family claim rests on the REGION's joint behavior + the P4 seat-vs-control test. The
pairwise entry-day overlap matrix across slow members is a REQUIRED disclosure output.

## Family (fixed before running — no sweeps beyond this)

- Instrument/data: XAUUSD.a H1 Dukascopy deep 2004-2026, same loader as
  `research/sr_break_gold/sr_break_gold.py`.
- PRIMARY axis — Donchian speed: LONG close-break of prior N-bar high,
  N in {24, 55, 120, 240, 360, 480, 720, 1320}  (~1 day .. ~57 trading days).
  Signal: close[i] > max(high[i-N .. i-1]) AND close[i-1] <= max(high[i-N-1 .. i-2]).
- SECONDARY axis — pivot levels (the SRB parameterization): k in {10, 15, 20, 30, 40},
  close-cross above resistance, vol-OFF. Confirmation only; never the deployable rep.
- FROZEN mechanics (from the SRB receipt, not swept): stop 1.25xATR14, RR 7.0, max hold
  720 bars, long-only, no volume gate, allow_overlap=False, honest 0.19 spread,
  engine = pbf.sim + pbf.apply_costs with the identical call pattern to the
  sr_break_gold receipts.
- SLOW region (the thesis region): N in {240, 360, 480, 720, 1320}. FAST: {24, 55, 120}
  (reported for contrast, not gated).
- Money accounting: single-leg, market-entry, fixed-RR, position-booked by pbf.sim
  (entry-bar exit check, gap fills at open) — engine-native; no drifting-indicator risk.

## Pre-registered predictions -> kill lines

- MINSAMPLE rule: a config with train < 30 / test < 15 / forward < 8 trades is EXCLUDED
  from the P1/P2 denominators (insufficient data != fail). Max ONE exclusion in the slow
  region. TWO OR MORE slow exclusions = **UNTESTABLE at this speed**: the study returns
  no verdict, parks stand UNCHANGED (no deploy, NO kill). Untestable never feeds the
  THESIS-FALSE branch.
- **P1 family survival**: >= 4 of 5 eligible slow members pass the 3-block holdout
  (train <= 2022 avgR > 0; test 2023-24 AND forward >= 2025 each with no MATERIAL loss:
  block sum > -5R and block avgR > -0.02). If one member is excluded: >= 3 of 4.
- **P2 drought alternation (MATERIAL + not one-year luck)**: a slow member counts as a
  drought payer ONLY if its 2013-17 sum >= +10R AND its 2013-17 sum EXCLUDING its own
  single best calendar year > -5R. >= 4 of 5 eligible members must qualify (>= 3 of 4 if
  one excluded). Book gold in that window is -230R (known reference). Fast members
  reported for contrast, not gated. NOTE: all slow members share the same single
  2013-17 drought — P2 is member breadth on ONE episode, and can never substitute for
  the SRB park's condition (3), a second INDEPENDENT drought episode (see pass branch).
- **P3 plateau, not spike**: ALL FIVE slow members (no minsample escape — this clause
  needs no forward sample) have full-sample sum > 0 AND train avgR > 0; AND best/median
  full-sample sum ratio <= 3.0 across the ELIGIBLE slow members.
- **REP rule**: the representative = the MEDIAN-N slow holdout-survivor (even count ->
  the slower of the middle two). Chosen by rule, never by performance.
- **P4 seat**: book + REP @ 0.25 weight beats BOOK alone AND the same-added-return
  gold-scale control on ret/maxDD — on the FULL sample AND ex-recency (exit < 2024).
  Identical construction to the deep_dive_voloff.py receipt.
- **P5 DSR**: REP deflated Sharpe >= 0.50. n_trials = 24 = 13 (this family) + 8 (prior
  SRB grid) + 3 (gold-doors daily slow-break family — the closest prior trials on this
  same thesis). trials_sr_std recipe (pinned): per-trade Sharpes of all family configs
  with n >= 60 trades, pooled with the 8 prior SRB-grid SRs, np.std ddof=1. The 8 prior
  SRB-grid per-trade SRs, from the gauntlet_srb.py printed receipt (2026-07-11 session):
  [0.1073, 0.1613, 0.0653, 0.0923, -0.0323, 0.0514, -0.0005, 0.0158].
- **P6 REP regime-waiver bound (2018-22)**: slow members are EXPECTED to lose 2018-22 —
  that bleed is the premium side of the alternation, and this pre-registered why is the
  waiver the gate-calibration protocol requires. But the waiver is BOUND TO THE REP and
  CAPPED: it holds ONLY if (a) the REP itself qualifies as a P2 drought payer (>= +10R
  and ex-best-year > -5R), AND (b) REP 2018-22 sum > -60R, AND (c) if the REP's 2018-22
  sum is negative, |2018-22 loss| <= 3 x REP's 2013-17 sum. Any breach = the regime veto
  FIRES AS CALIBRATED -> stays PARKED (no deploy, no kill).
- INFO (reported, never gated): 2x-cost stress on REP (but see verdict mapping — a solo
  2x fail downgrades the pass branch to CANDIDATE-PARKED per calibration), REP per-year
  sumR table, REP entry-day overlap % + monthly-R corr vs book gold (expected HIGH — the
  claim is regime complementarity, not day-level independence; P4-vs-control is the
  arbiter), pairwise entry-day overlap matrix across the 5 slow members.

## Verdict mapping (pre-registered)

- UNTESTABLE (2+ slow minsample exclusions) -> no verdict; parks UNCHANGED.
- ANY of P1-P3 fail -> THESIS FALSE -> family CLOSED. Convert `srb-slow-gold-break-park`
  to KILL. `door1-gate-park` is NOT converted (this study is not its registered exit);
  it is annotated with the family-null cross-reference and stays on its own n=2
  condition. Memory: slow-gold-trend standalone family NULL, do not re-run.
- P1-P3 pass but P6 fails -> the 2018-22 regime veto fires as calibrated -> stays
  PARKED (no deploy, no kill, no re-litigation without new data).
- P1-P3 + P6 pass but P4 or P5 fail -> thesis true but DOMINATED (or undeflatable) ->
  NO SEAT; family closed for deploy at this book size (revisit only on a capital-regime
  change, via the parked-edges playbook).
- ALL P1-P6 pass AND 2x-cost passes -> SLOW-GOLD SEAT VALIDATED: un-park to CANDIDATE.
  The deployable config = REP (Donchian), NOT the SRB pivot config, capped at the tested
  0.25 weight. CARRIED CAVEAT: the SRB park's condition (3) — a second INDEPENDENT
  drought episode — remains structurally unmet by this study (single-drought data);
  CANDIDATE status carries it. Still required before any live risk: real-spread MT5
  headless tester + realized-vs-modeled cost reconcile in the first weeks (waiver
  protocol).
- ALL P1-P6 pass but 2x-cost FAILS -> CANDIDATE-PARKED pending a live gold spread
  re-measure (per gate calibration: solo 2x fail = park + re-measure, never kill).

## Trap pre-check (named before believing any winner)

- Delete-a-regime: P3 forces whole-sample positivity for ALL slow members INCLUDING the
  2018-22 bleed; nothing is dropped, no minsample escape on the sign clauses.
- Recency: P2 is an ex-recency gate by construction (material, ex-best-year); P4
  repeats ex-2024.
- Real-spread: 0.19 gold spread in-engine; 2x stress branches the verdict; headless
  tester gated before live regardless.
- Oversized fat tail / min-lot: not applicable (research R units; sizing untouched).
- Multiple testing: 24-trial DSR deflation + family-not-config logic, with the nesting
  disclosure above (member counts are never independent evidence).

## Amendment log

- **Amendment 1 (2026-07-11, PRE-RUN)** — after a 3-lens adversarial audit (lookahead /
  gameable-kill-lines / graveyard; 14 issues, 5 blockers) and before ANY family config
  was executed: added the UNTESTABLE branch (was falling through to a false KILL);
  added P2 materiality floor (+10R) and ex-best-year (> -5R) sub-gate (was sign-only,
  single-episode launderable); added P6 REP-bound waiver caps (was an unbounded
  family-level waiver); P3 sign clauses now cover all 5 slow members unconditionally
  (minsample no longer escapes the plateau claim); n_trials 21 -> 24 (gold-doors trials
  included); pinned the trials_sr_std recipe + the 8 SRB-grid SRs as a citable receipt;
  Door-1 removed from the kill conversion (not this study's registered scope); solo
  2x-cost fail now downgrades a pass to CANDIDATE-PARKED; added the nesting disclosure
  + overlap-matrix and overlap/corr INFO requirements.
