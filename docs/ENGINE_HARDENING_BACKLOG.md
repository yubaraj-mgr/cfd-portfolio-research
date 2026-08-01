# Engine hardening — external audit findings & fixes (2026-08-01)

Source: an independent ChatGPT-Codex audit of the live engine (commit `0395128`), rated **5.5/10**
with a **REAL-CAPITAL: NO-GO** verdict (which matches our own go-live gate). Every finding was
independently re-verified against the source by a 5-agent falsify-first workflow
(`research/` transcripts) — **12 CONFIRMED, 1 PARTIAL, 0 refuted** — then fixed. Severities below are
OUR verified assessment (several of Codex's CRITICALs are really HIGH/MED once the demo-only context
and trigger-narrowness are accounted for). **All fixes live in the execution/live path, tests, or
docs — the golden master / backtest is byte-identical (234-test suite green, regression hash matched).**

Nothing here threatened the demo book at rest (single engine, hedging demo account, flat); these are
correctness + pre-real-capital hardening. Real capital stays NO-GO until the go-live `RISK_SCALE` is
re-derived (module_meta.py) — unchanged by this work.

| # | Finding | Verified sev | Status | Fix | File(s) |
|---|---|---|---|---|---|
| F5 | Monday/post-holiday D1 context = NaN → the 5 D1-gated modules silently skip signals live | HIGH (live-now) | DONE | live D1 loader appends a synthetic forming daily so Friday's D1 forward-fills onto Monday H1 (live-only; backtest already covers it) | `src/strategy/portfolio_live.py` |
| F6 | Heartbeat stamped before cycle work → dead gate feed = book dark but watchdog "healthy" | HIGH | DONE | `_beat()` moved to AFTER core work; H1 gate fetch guarded per-symbol | `src/execution/portfolio_engine.py` |
| F3 | Persist failure swallowed + order still sent → crash/restart can resend on an overlap module | HIGH | DONE | `_save_last_acted()` returns success; loop fails closed (rollback stamp + hold) on failure; corrupt-state alerts instead of silent `{}` | `src/execution/portfolio_engine.py` |
| F2 | Mutex session-local (no `Global\`) + fails open → 2nd engine in another Windows session double-trades | HIGH | DONE | `Global\` mutex + fail-closed on NULL handle / exception (non-Windows still allowed) | `run_portfolio_live.py` |
| F1 | `positions_get()==None` (API error) treated as flat → transient error + re-fire = 2nd position | HIGH | DONE | `_positions_or_error()` distinguishes error from empty (raises on error); `try_order` holds when it can't confirm flat; `our_positions` stays lenient | `src/execution/mt5_client.py`, `portfolio_engine.py` |
| F4 | Demo checked only at startup; hedging/netting mode never enforced | MED | DONE | `assert_send_safe()` re-verifies demo + pinned login/server on every order/close; `connect()` refuses a non-hedging account | `src/execution/mt5_client.py` |
| F7 | Non-atomic feed CSV writes + `==` (not `≤`) dedupe → rolled-back timestamp can retrade | MED | DONE | feed writes tmp+`os.replace`; stale-signal dedupe now monotonic (`prev >= cur`) | `src/data/feed.py`, `portfolio_engine.py` |
| F8 | Dry-run shares demo heartbeat; watchdog matches any engine → a dry-run can mask a dead demo | MED | DONE | heartbeat file mode-scoped (peak stays shared — benign); watchdog process-match requires `--mode demo` | `portfolio_engine.py`, `tools/watchdog.py` |
| F9 | Live loads 400 D1 bars → EMA200 ~1.8% under-warmed vs backtest | LOW | DONE | live `d1_bars` 400 → 1200 (seed weight < 1e-4) | `src/execution/portfolio_engine.py` |
| F10 | Missed bars not replayed *or reported* | MED (obs only) | DONE | `_report_downtime()` alerts on restart when the engine was down across bars (no stale-entry replay — deliberate) | `src/execution/portfolio_engine.py` |
| F11 | `test_regression` silently PASSES (bare `return`) when data absent | LOW | DONE | now `pytest.skip()` | `tests/test_regression.py` |
| RC-4 | timeout-parity "trade-for-trade" wording overstated (count + 0.5R, not exact rows) | LOW | SKIPPED | cosmetic text in a read-only research script; no behavior — left as-is | `research/timeout_parity/timeout_parity.py` |
| RC-count | brief said `MODULE_META − CUT_MODULES = 11`; it is 13 (2 zero-risk RV) → 11 operational | LOW | DONE | brief corrected | `CODEX_ENGINE_AUDIT.md` |

## Verification
- `pytest tests/` → **234 passed** (same count as pre-fix); golden-master regression hash matched → backtest untouched.
- Engine loop suite 49/49; all changed modules import clean.
- One over-reach found & corrected during testing: equity-peak was needlessly mode-scoped (a test + the verification both said peak-sharing is benign) → reverted to shared, heartbeat-only scoping kept.

## Round 2 (2026-08-01) — second Codex pass 6.7/10 (+1.2), incomplete fixes completed

The re-audit on commit `fd884b5` rated **6.7/10**, NO-GO, and flagged four Round-1 fixes as
fixed-but-incomplete (primary path closed, a secondary path left open). All were re-verified against
the diff and closed:

- **F1** — every `positions_get()==None` now HOLDS (only a tuple is authoritative "flat"); removed the
  RES_S_OK/absent-code path that could still read an error as flat. `mt5_client.py`.
- **F3** — corrupt STARTUP dedupe state now FAILS CLOSED: blocks entries for one cycle, re-stamps the
  current bars, then resumes — not just an alert. `portfolio_engine.py`.
- **F6** — (a) all-gates-dark feed-health alert (a dead feed can't masquerade as a healthy idle);
  (b) stale-symbol signal gating (hold a symbol whose feed window failed to refresh). `portfolio_engine.py`.
- **F10** — persisted gate-bar timestamps → restart reports exactly which bars closed while down,
  replacing the coarse elapsed-time heuristic. `portfolio_engine.py`.
- **dry-run peak** — equity peak now mode-scoped (a dry-run on a non-demo account can't contaminate
  demo drawdown-band alerts). `portfolio_engine.py` + `tests/test_engine_loop.py`.
- **parity portability** — structure parity tests SKIP (not error) on a clean clone missing the
  gitignored refs/candles. `tests/test_structure_live_parity.py`.

Verified: full suite **234 passed** (golden master byte-identical); engine/parity 107/107.

**Deferred to the go-live project** (not chased on a demo, per the "stop at safe" call): the
irreducible timeout weekend-gap execution-model difference (live fills at the first tick after the
final bar vs `pbf` books the bar's close), targeted fault-injection tests, and the allowlisted
real-account path. Real capital remains NO-GO pending the honest-ledger `RISK_SCALE` derivation.

## Round 3 (2026-08-01) — third Codex pass 7.0/10 (+0.3), secondary paths closed

The pass-3 re-audit on commit `ec02106` rated **7.0/10**, NO-GO, confirming F1 + dry-run peak FIXED
but flagging that three Round-2 "closes" shut the front door and left a real side path. All three
were re-verified TRUE against the source and closed:

- **F3** (P1) — the corrupt-startup `_dedupe_unhealthy` flag cleared on ANY non-empty batch, even
  when a book was held by `HOLD_STALE_FEED` (skipped BEFORE the reseed stamp) or its reseed persist
  failed. Now the flag clears only once EVERY signal-bearing book this cycle was durably reseeded
  (`reseed_deferred` gate); a held-stale or non-durable book keeps the guard set and retries next
  cycle. `portfolio_engine.py`. (Residual: a signal-less book that later reveals a same-bar
  pre-crash signal is bounded by the `SKIP_STALE` monotonic guard once the bar rolls — documented,
  not chased.)
- **F10** (P1) — `_save_gate_bars()` ran BEFORE `refresh`/`evaluate_and_act`, so a mid-cycle crash
  persisted an unprocessed bar as "done" and restart under-reported the miss. Moved to AFTER the
  cycle's core work in all three sites (`run_once`, baseline branch, new-bar branch). Observability
  only — no trade behavior; the `_last_acted` dedup stamp was always durable per-signal.
  `portfolio_engine.py`.
- **F6** (P2) — the M15 gate loop reused the last value on failure but never incremented
  `gate_failed`, so the all-dark counter ignored a dead ORB feed. Now M15 failures count too and the
  all-dark threshold is `len(GATE_SYMBOLS)+len(M15_SYMBOLS)` (every H1 AND M15 feed dark = true total
  outage). A partial M15-only outage stays caught by `refresh()`'s per-window `FEED DARK` alert, so
  it won't false-trip the total-outage counter. `portfolio_engine.py`.
- **parity portability** — the `deep_wti` parity fixture ERRORED on a clean clone (WTI deep CSV is
  gitignored `*.csv`); now SKIPs, like the structure parity tests. `tests/test_wti_live_parity.py`.
  The golden-master data itself stays gitignored by design (never committed) — full-suite parity is a
  LOCAL-data gate, not a clean-clone one.

Verified: full suite **234 passed** (golden master byte-identical); engine loop 49/49.

**Still deferred to the go-live project** (unchanged): the irreducible timeout weekend-gap execution
model (live fills at the first tick after the final bar vs `pbf` books the bar's close), targeted
fault-injection tests for F1/F3/F6/F10, and the allowlisted real-account path. Real capital NO-GO
pending the honest-ledger `RISK_SCALE` derivation.

## Round 4 (2026-08-01) — fourth Codex pass 7.2/10 (+0.2), cross-cycle F3 hole + test honesty

The pass-4 re-audit on commit `6769e06` rated **7.2/10**, NO-GO, confirming F10 + F6 + WTI-skip
FIXED but finding the Round-3 F3 fix had a **cross-cycle** hole (verified TRUE with Codex's own probe):

- **F3** (P1, real duplicate risk) — when a reseed's `_save_last_acted()` FAILED, Round 3 set
  `reseed_deferred` but LEFT the bar stamped in `_last_acted`. Next cycle that in-memory stamp tripped
  `SKIP_STALE` (`prev >= cur`) **before** the reseed retry ran, so `reseed_deferred` stayed False and
  `_dedupe_unhealthy` CLEARED while the book was never durably on disk → post-restart duplicate on an
  overlap module. Fix: **pop the stamp on save failure** (matching the normal pre-send path at the
  rollback site), so the reseed is retried every cycle until durable. `portfolio_engine.py`. Locked by
  a regression test replaying Codex's probe (`test_corrupt_reseed_persist_failure_stays_unhealthy`).
- **test honesty** — four older CSV-dependent parity tests still did `print("SKIP…"); return` (a
  silent PASS on a clean clone, the F11 anti-pattern). Converted to real `pytest.skip()`:
  `test_eurusd_signal_parity.py` (1) + `test_mr_dipfade_parity.py` (3). Clean clone now reports
  honest skips, not false passes.

**By design, NOT fixed** (Codex "STILL-OPEN: broad portable parity"): the golden-master regression +
structure-ledger + WTI parity gates cannot run on a clean clone because their datasets are gitignored
(`*.csv`, `data/mt5_broker_blackbull`) and MUST NOT be committed (CLAUDE.md safety rule). Full parity
is a **local** gate — the pre-push hook runs it on the machine that has the data (234 passed). Making
it clean-clone-portable would require committing banned data; declined.

Verified: full suite **235 passed** (was 234 + the new F3 regression test); golden master byte-identical.

**Still deferred to go-live** (unchanged): F1/F6/F10 fault-injection tests, feed-timestamp age
validation, the timeout weekend-gap execution model, the allowlisted real-account path, and the
honest-ledger `RISK_SCALE` derivation. Real capital NO-GO.

## Not changed (by design)
- No strategy/signal logic, no risk sizing, no `RISK_SCALE`, no golden master.
- Real-capital go-live remains NO-GO pending the honest-ledger `RISK_SCALE` derivation.
