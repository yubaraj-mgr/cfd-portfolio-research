# CODEX_ENGINE_AUDIT.md — independent audit of the LIVE execution engine

**You are an independent, adversarial code auditor.** Your job is to read the *currently
deployed* live-trading engine and rate it honestly. Do not trust this document's claims — every
statement below is a pointer, not a fact. **Verify each one against the actual source and say so if
it is wrong.** A blunt low score with specific file:line evidence is more valuable than a generous one.

This is a re-audit. A prior pass (snapshot before 2026-07-14) scored the engine **5/10** and flagged
operational-safety and fidelity defects. Several of those defects were in code that has since been
**retired or fixed**. Your task: audit the CURRENT code, re-check each prior finding against it, and
give an updated rating using the same three dimensions so the two scores are comparable.

---

## 0. CRITICAL — audit scope (read this first, it is why the last audit was wrong)

**AUDIT ONLY the live path listed in Section 2.** Two things in this repo are NOT the engine and
must NOT be graded:

1. **`archive/` is retired dead code, kept only as a documented record of past bugs.**
   `archive/run_live.py` and `archive/engine.py` have banner headers reading *"RETIRED — DEAD CODE.
   DO NOT RUN."* Nothing launches or imports them (`archive/run_live.py` no longer even imports —
   `live_config.MAGIC` was deleted). The last audit's operational-safety findings (a launcher that
   trades a cut module, a magic collision, no single-instance mutex) describe **these archived
   files**. Grading them as if they were live is a category error. If you cite anything under
   `archive/`, label it explicitly as retired and exclude it from the score.
2. **The MQL5 EAs (`*.mq5`) are DEPRECATED.** The architecture is *Python brain, MT5 hands* — ALL
   strategy/risk/sizing/portfolio logic lives in Python. The EAs are not the source of truth and are
   not part of this audit except where a parity test references them.

The live engine is launched **only** by `start_live.bat` / `tools/watchdog.py` as:
`python run_portfolio_live.py --mode demo`.

---

## 1. What the system is

- **Demo-only, by hard gate.** `run_portfolio_live.py` aborts if the connected account is not a demo
  (`client.is_demo()`), and `src/execution/live_config.py` keeps `ALLOW_REAL_TRADING = False`. Going
  live on real capital is explicitly NOT approved. So do **not** rate "production-ready for real
  money" as the pass bar — instead rate (a) demo-plumbing correctness/safety, and (b) separately list
  what would have to change before real capital.
- **Source of truth = `portfolio_backtest_full.py`** (`pbf`). It defines every signal, stop, target,
  timeout and cost. The live engine must not re-implement any strategy logic — it *reuses* the pbf
  builders and only adds execution plumbing.
- **Deployed book = MINI v5, 11 operational modules.** Note the exact arithmetic: the raw
  set-difference `MODULE_META − CUT_MODULES` = **13** names, of which **2 are the zero-risk KILLED
  RV spreads** (`RV_Spread_MR`, `RV_Spread_XAUWTI` — composite `/` symbols, `MODULE_RISK_PCT == 0.0`).
  The **11** operational modules are the builder-emitted, single-symbol, positive-risk ones —
  which the code computes correctly (e.g. `research/timeout_parity/timeout_parity.py` asserts
  `len(LIVE_BOOK) == 11` after also dropping the `/` composites). Verify the roster from
  `src/strategy/module_meta.py` + the builder list in `src/strategy/portfolio_live.py`; do not assume.

---

## 2. Files to read, in dependency order

Read the whole file for the starred ones; skim the rest for interfaces.

**The live path (the engine itself):**
1. `run_portfolio_live.py` * — launcher: arg parsing, single-instance mutex, demo-only abort, mode wiring.
2. `src/strategy/portfolio_live.py` * — signal adapter: reuses pbf builders, appends a synthetic
   "forming" bar to detect a fresh signal on the last closed bar, filters `CUT_MODULES`.
3. `src/execution/portfolio_engine.py` * — `LivePortfolioEngine`: the main loop (manage timeouts ->
   evaluate -> dedupe -> size -> order -> reconcile), state persistence, retcode handling, the
   Algo-Trading / market-closed gates, swap-flip + rogue-magic alarms.
4. `src/execution/sizing.py` * — `lot_by_risk`: risk-% -> lots, rounds to the NEAREST broker volume
   step, SKIPS (never floors up) a trade whose ideal lot is below the broker minimum.
5. `src/execution/mt5_client.py` — thin MT5 wrapper: connect, is_demo, tick/candles, order_send,
   close_position, positions, history. The ONLY module that talks to MetaTrader5.
6. `src/execution/live_config.py` — `BROKER_SYMBOL_MAP` (canonical `.a` <-> broker symbol),
   per-symbol filling mode, `ALLOW_REAL_TRADING = False`.
7. `src/strategy/module_meta.py` * — `MODULE_META` (symbol, side, max_hold_bars, allow_overlap),
   `CUT_MODULES`, `MODULE_RISK_PCT`, `MODULE_MAGIC` (990001+), `M15_MODULES`, `ONE_PER_DAY`, `RISK_SCALE`.
8. `src/execution/alerts.py`, `src/execution/logging_setup.py` — Telegram + logging (side channels).
9. `src/execution/sleeve_manager.py`, `src/strategy/sleeves_live.py` — sleeve legs. NOTE: the mini
   roster has **no** sleeve modules (Carry/Friday/RV are all in `CUT_MODULES`). Verify the
   `SleeveManager` the engine constructs cannot open anything cut.

**Supervision / ops:** `tools/watchdog.py`, `tools/live_status.py`, `tools/desk_auditor.py`.

**Tests that lock the invariants (run/read these to check claims):**
- `tests/test_regression.py` — frozen SHA-256 hashes of the golden-master `pbf.main()` ledger.
- `tests/test_live_book_matches_backtest.py`, `tests/test_structure_live_parity.py`,
  `tests/test_orb_live_parity.py`, `tests/test_live_roster.py` — the DEPLOYED mini book reproduces
  its frozen reference ledgers trade-for-trade.
- `tests/test_magic_collision.py` — guards against resurrecting the archived launcher's magic bug.
- `tests/test_engine_loop.py`, `tests/test_sltp_alerts.py` — loop + alert behavior.
- `research/timeout_parity/` — a standalone harness comparing live timeout counting vs `pbf.sim`.

---

## 3. What to evaluate (score each 0-10, then an overall 0-10)

Use the SAME three dimensions as the prior audit so the scores are comparable:

**A. Strategy / parity design** — does the live path reuse pbf logic with zero re-implementation?
Are sizing, minimum-lot skipping, per-symbol filling mode, and `CUT_MODULES` filtering correct? Is
the "synthetic forming bar" fresh-signal detection sound (no look-ahead, no double-counting)?

**B. Operational safety** — crash/restart behavior, order dedupe, dry-run vs demo isolation,
single-instance protection, ambiguous-send handling, retcode handling, the Algo-Off / market-closed
holds. Can any path send a duplicate order, trade a cut module, or corrupt live state?

**C. Live / backtest fidelity** — does the live engine reproduce the backtest? Timeout timing,
missed-bar handling, and whether the regression/parity coverage actually pins the *deployed* book.

For each dimension: give the score, then list findings **worst first**, each with `file:line`, the
concrete failure scenario (inputs/state -> wrong outcome), and severity. End with an overall rating
and a **real-capital go/no-go** with the exact fixes that gate it.

---

## 4. Prior findings — RE-VERIFY each against the current code (confirm or refute)

The team asserts these were fixed after the last audit. Do not take that on faith — open the cited
location, decide whether the fix is real and complete, and report CONFIRMED-FIXED / STILL-BROKEN /
PARTIAL for each:

1. **Launcher can trade a cut module** — claim: the old single-strategy launcher is retired to
   `archive/run_live.py` (dead), and the live path filters cut modules twice (builders removed +
   `CUT_MODULES` check in `portfolio_live.py`). Verify the live path cannot emit a cut module.
2. **Order dedupe not crash-atomic** — claim: `portfolio_engine._save_last_acted()` persists via
   temp-file + `os.replace` (atomic), and the loop **stamps + persists the acted bar BEFORE
   sending** so a crash between send and stamp loses a signal rather than duplicating a position.
   Verify the write is atomic AND the stamp-before-send ordering holds on every entry path.
3. **Dry-run can poison live state** — claim: the dedupe state file is mode-scoped
   (`last_acted.json` for demo vs `last_acted_<mode>.json`), and dry-run never sends orders, never
   closes positions, and never consumes a signal bar. Verify a dry-run cannot alter demo state.
4. **Timeout timing differs from backtest** — claim: `manage_timeouts()` counts DATA bars
   (`dt > entry_bar_dt`, weekend-free), matching `pbf.sim`, and is called on new-bar events only
   (never on the wall-clock poll); `research/timeout_parity/` shows the deployed book reproduces the
   frozen ledgers trade-for-trade. Verify the counting method and the parity result.

Also independently probe the retcode/ambiguous-send logic (UNKNOWN_SEND / MIXED_BATCH /
REJECT_WITH_SKIP paths in `portfolio_engine.py`) — is "lose a signal, never duplicate a position"
actually guaranteed, or is there a residual double-send window?

---

## 5. Known-open items (disclosed — assess severity, do not just re-report)

The team already knows about these two; judge whether they matter and how they should be handled:

1. **Missed bars are not replayed.** The engine acts on the latest CLOSED bar when it wakes; if it
   was down for a bar (crash/restart/host offline), that bar's signal is not retroactively taken.
   This is a deliberate fail-safe (do not chase a stale entry) but it is a real live-vs-backtest
   divergence during downtime. Assess: acceptable design, or does it need a bounded catch-up?
2. **The "golden master" is not the deployed book.** `tests/test_regression.py` hashes the full
   research book from `pbf.main()`, which is NOT the 11-module mini roster. The deployed book is
   pinned separately by the mini-v5 parity tests (Section 2). Assess whether the coverage is
   sufficient or whether the naming/coverage should be unified.

New findings beyond these are welcome — that is the point.

---

## 6. Output format

```
OVERALL: X/10   (prior audit: 5/10 — state the delta and why)
A. Strategy/parity design: X/10
B. Operational safety:     X/10
C. Live/backtest fidelity: X/10

PRIOR-FINDING RE-CHECK:
  1 launcher/cut-module   : CONFIRMED-FIXED | PARTIAL | STILL-BROKEN  (+ file:line)
  2 dedupe crash-atomic   : ...
  3 dry-run isolation     : ...
  4 timeout parity        : ...

NEW / RESIDUAL FINDINGS (worst first):
  [severity] file:line — failure scenario — recommended fix

REAL-CAPITAL GO/NO-GO: <verdict> — required fixes before any real deposit.
```

Be specific, be adversarial, and cite the code. If the engine is better than 5/10 now, say why with
evidence; if it is not, prove it with a concrete failure path.
