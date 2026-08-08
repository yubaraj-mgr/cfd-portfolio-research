# Codex Shadow Ledger - Final Isolated Review Candidate

Status: **built and source-tested; default-off, branch-only, undeployed, and not yet terminal-validated**.

Branch: `codex/shadow-ledger-prototype`
Base commit: `624005a1949d79875abd89266ede9d3f4d5a18b6`
Original design basis: `docs/SHADOW_LEDGER_DESIGN.md`
Implementation truth: this document plus the current source. Red-team review deliberately changed
several details from the original design.

## 1. Purpose

This is a report-only comparison layer for the existing Python portfolio engine. It freezes what
the engine actually knew and requested, collects immutable MT5 facts separately, and rebuilds a
deterministic execution report.

It answers:

1. For each durably observed signal, what happened: hold, skip, attempted send, fill, rejection, or
   unresolved outcome?
2. Does each broker fill have exactly one durable local intent, with the correct module, magic,
   symbol, side, and volume?
3. Did the frozen budget and planned risk math match the exact request?
4. What entry/exit slippage, spread, commission, swap, fees, latency, and timeout gap were observed?
5. Is the currently open broker position protected and carrying the expected remaining risk?

It does not implement or select strategies, compare cumulative equity curves, or take trading
action. It never closes, resizes, retries, throttles, or cuts a position.

## 2. Isolation and execution safety

- Activation is explicit: `run_portfolio_live.py --mode demo --shadow-ledger-dir <fresh-dir>`.
- Without `--shadow-ledger-dir`, no observer is constructed, no shadow files are written, and no
  observer-only MT5 calls occur.
- `ORDER_INTENT` and `CLOSE_INTENT` are fully frozen in memory and handed off with `put_nowait()`
  before the corresponding send. The prestarted writer performs flush, fsync, and atomic commit;
  the trading thread performs no shadow-ledger filesystem I/O in either quote-to-send path.
- The tracking token rides only after the bounded handoff succeeds. A full/dead queue keeps the
  exact legacy comment and sends anyway. A later disk failure is permanent coverage evidence; it
  can never suppress the trade.
- No observer-only MT5 call exists between the executable quote and `order_send`, or between the
  timeout-close quote and close send.
- Signal decisions and broker results are deferred until broker-critical work finishes. Continuous
  and `--once` modes use the same single nonblocking 1,024-batch FIFO writer.
- Rejected background handoffs are coalesced into one bounded in-memory coverage marker with lost
  batch/receipt counters. A completed-cycle heartbeat is withheld until every evidence callback in
  its batch succeeds. A normal shutdown spends at most five seconds draining accepted work and
  persisting every residual loss generation before stopping the writer.
- A clean shutdown seals the observer epoch only after that drain. The next process permanently
  records `UNCLEAN_PREVIOUS_INSTANCE` if the prior process had no clean seal, so the enqueue-to-fsync
  crash window cannot be hidden by a fresh heartbeat after restart.
- Cycle-completion time is frozen by the engine before enqueue, so a stalled writer cannot make an
  old cycle look newly alive when disk I/O recovers. Reconciliation also requires liveness to match
  a stable `current_context.json` engine instance and source receipt.
- The separate reconciler is DEMO-only, read-only versus MT5, account-bound, and report-only.
- Telegram is optional and never changes trading.
- The authoritative Claude/live checkout was not changed by this product. It already contained
  unrelated user/Claude modifications and untracked files; those were preserved.

## 3. Storage and identity

The ledger uses schema v2 and requires a fresh directory; there is no in-place migration.

Monthly rotation is optional and default-off. With `--shadow-ledger-rotate-monthly`, the seven
engine-written time-series journals are stored under
`<ledger>/<journal-stem>/<YYYY>/<MM>.csv`, bucketed by `event_ts` in UTC; every month keeps the
same atomic `.events` append contract. A root-level atomic registry records PENDING/COMMITTED
buckets so deleting an entire old month or family cannot look like an empty clean history.
Activation, liveness, contexts, and other singleton receipts remain at their fixed root paths.
Readers merge any legacy flat rows and open only rotated months intersecting the requested window.
If a rotated append fails, that writer epoch latches the coverage failure and rejects later observer
appends without repeatedly rescanning the full family. A restart revalidates durable storage before
writes resume; trading remains fail-open throughout.

Each CSV journal consists of:

- a durable main CSV header/legacy-row file; and
- a required sibling `<journal>.events` directory containing one immutable one-row CSV per event.

A new event is written to a same-directory temporary file, flushed, fsynced, and committed with
`os.replace`. The live append is O(1); reconciliation performs the linear merge. Missing either the
main header or the required event directory fails closed, even when that directory was empty.
Identical duplicate event IDs are idempotent. Conflicting payloads fail coverage. Order and close
results are additionally singleton by account namespace + attempt ID + result phase.

Every row is namespaced by server, login, currency, mode, engine instance, and source receipt. The
receipt binds the 40-character Git HEAD to a SHA-256 of the top-level live entry/config files and
every Python file under `src/`; generated ledgers/reports cannot invalidate it, while changed
runtime source does. Missing or `UNKNOWN` provenance fails coverage.
Positions use MT5 `POSITION_IDENTIFIER`; mutable tickets remain separate. `activation.json` is an
immutable first-coverage boundary. `observer_liveness.json` is an atomic current-state receipt: only
a fresh `CYCLE_COMPLETED` heartbeat from the same exact source and current engine instance can
support a clean report; initialization alone cannot.

The reconciler uses one nonblocking OS lock per normalized ledger path. Its hashed lock file lives
beside, not inside, the ledger, so an early collector run cannot poison first activation.

## 4. Record ownership

Engine-written journals:

- `signal_decisions.csv`
- `order_intents.csv`
- `order_results.csv`
- `close_intents.csv`
- `close_results.csv`
- `coverage_errors.csv`

`open_position_snapshots.csv` is initialized and required for schema integrity, but is deliberately
reserved/header-only in this integration. The engine does not make a post-fill observer MT5 query.

Reconciler-written broker journals:

- `broker_deals.csv`: immutable entry/exit deals by broker deal ticket.
- `position_snapshots.csv`: every complete collection writes present current positions with volume,
  entry, SL, TP, and accrued swap. A complete empty/current query writes one identity-only absence
  tombstone for a previously present position. Failed or incomplete queries never invent absence.

The reconciler also atomically replaces Markdown and JSON reports. A failed run replaces any stale
last-good report with a fresh failure receipt.

## 5. Deterministic joining and lifecycle checks

For each broker position, candidate attempts are unioned from broker deal ticket, order ticket,
stable position identifier, and the pre-sent comment token. A join is accepted only when exactly one
candidate remains. Time is never an identity key.

The token rides only when the frozen intent was accepted by the writer queue. If persistence then
fails, a broker token without a durable local row becomes
`BROKER_TOKEN_WITHOUT_DURABLE_INTENT` coverage after the grace window, never a false extra-fill
accusation. If MT5 strips the token and no broker IDs were returned, an identity-compatible
unresolved attempt becomes `AMBIGUOUS_FILL_JOIN` coverage, never a guessed match. A joined fill with
no durable RAW result also remains coverage-incomplete.

The comparator additionally detects or quarantines:

- cut-module intents (`CUT_MODULE_LEAK`);
- missing/extra/duplicate fills, two filled attempts for one frozen signal, overfills, partial
  fills, and partial closes;
- wrong side, magic, symbol, or close direction;
- broker-fact restatements, same-instant contradictory position snapshots, and immutable
  magic/symbol drift on an already-known broker position;
- positions missing without covered exits;
- current positions with no SL, including positions opened before ledger activation;
- stale attempts and missing signal dispositions.

A tombstone observed after the deal-history cut defers the missing-exit judgment until the next
collection. Broker/host chronology uses a contemporaneous tick/host midpoint. Positive broker-ahead
skew expands and repeats the history query before timestamps are aligned; negative last-tick lag is
reported but not used to shift facts forward. Account identity is validated around every MT5 query,
including the final broker-native cash-risk calculations.

## 6. B, P, A, and cost truth

- **B (budget):** independently rebuilt from frozen equity x frozen module risk percentage.
- **P (planned risk):** recorded by the engine and independently rebuilt from requested lot,
  requested price, rounded requested SL, and frozen tick size/value. No observer
  `order_calc_profit` call is allowed in the send-critical path.
- **A-open:** deliberately `UNKNOWN` in the current integration. Only an attempt-linked opening
  snapshot could certify the SL/protection state at fill, and the engine intentionally performs no
  observer-only post-fill MT5 read. A later collector snapshot cannot prove the position was never
  briefly naked.
- **A-current:** based on the latest complete present broker snapshot. If no cash-risk value was
  frozen in that snapshot, the reconciler may call broker-native `order_calc_profit` at report time.
  Flat current risk is zero; partial positions require a snapshot after the latest partial exit. A
  currently naked position is an immediate finding even when it predates activation and B/P remain
  unavailable.

This means the product truthfully measures B/P, actual fills, actual entry slippage, realized broker
costs, and current protection/risk. It alarms when A-current exceeds the pro-rata remaining frozen P,
including after partial exits. It does not yet certify A-open or enable an A-open/P alarm. That is an
explicit limitation, not a zero or inferred pass.

Measurements remain separate:

- model-to-request price gap;
- observed pre-send spread versus frozen modeled spread;
- request-to-fill entry slippage in cash, P-R, and B-R;
- timeout model-close to first executable request gap;
- close request-to-fill slippage;
- broker-SL stop-to-fill combined gap where opening SL evidence is proven;
- commission, closed-deal swap, current open/partial swap, and fees.

Historical cross-currency broker P&L is a measurement. A deterministic price-derived P&L
crosscheck runs only when the frozen profit currency equals the account currency; a later FX
conversion rate is never used to rewrite history.

## 7. Pre-registered thresholds

- Lot mismatch: 2.5% WARN; any proven overfill is IMMEDIATE.
- A-open/P: 2.5% signed WARN; 5% over-risk IMMEDIATE. This stays unavailable while A-open is
  unknown.
- A-current/pro-rata remaining P: 2.5% over-risk WARN; 5% over-risk IMMEDIATE. Reduced current risk
  after a legitimate stop tighten is not warned.
- P/B: 5% rounding/cap WARN; never IMMEDIATE by itself.
- Single adverse slippage/cost tail: 0.10R WARN; 0.25R IMMEDIATE.
- Systematic entry slippage WARN: 20-fill one-sided 90% lower bound above zero.
- Systematic entry slippage IMMEDIATE: two independent 20-fill windows whose one-sided 95% lower
  bounds are at least 0.05R.

Spread-model, commission-model, swap-model, and unmodeled-fee deviations are tested separately;
they are never blended into one flattering or alarming number.

## 8. Operation and exit semantics

Proposed demo launch for review:

```powershell
python run_portfolio_live.py --mode demo --shadow-ledger-dir logs/shadow_ledger_v2
```

Optional monthly storage (same observer behavior, different journal layout):

```powershell
python run_portfolio_live.py --mode demo --shadow-ledger-dir logs/shadow_ledger_v2 --shadow-ledger-rotate-monthly
```

Proposed read-only collection/report command:

```powershell
python tools/shadow_reconcile.py --ledger-dir logs/shadow_ledger_v2
```

The collector must run recurrently while the demo engine runs. Default liveness grace is 300
seconds. All grace inputs must be finite and non-negative. CLI exit codes are strict:

- `0`: complete comparison with no deterministic findings and no coverage gap;
- `2`: deterministic findings with otherwise complete coverage;
- `3`: any coverage, liveness, operational, quarantine, report-write, or Telegram-delivery failure.

If capture was requested but the observer never initialized, or the writer cannot drain and seal
within five seconds, the launcher logs `SHADOW COVERAGE INCOMPLETE` and exits with code `7`; it does
not falsely log a clean observer shutdown. Trading still continues after an initialization failure,
and an engine exception keeps its original exception rather than being masked.

Existing batch files and watchdog are intentionally untouched. They currently omit both the
observer flag and collector, so the product is **NOT ACTIVE** and a restart would disable capture.

## 9. Verification receipt

Current isolated-source receipt:

- Dedicated eight-file shadow suite: **280 passed**.
- Full maintained test directory excluding the separately receipted golden-master test:
  **509 passed, 13 skipped**.
- Data-enabled golden-master outputs matched all frozen fingerprints in a disposable output folder
  (about 313.5 seconds).
- `portfolio_backtest_full.py` and `tests/test_regression.py` have no diff.

Frozen hashes:

```text
portfolio_trades.csv = 56DBDDF7E46179063B138051816E86235A01D46B4F0B10961FD016E446F03ADA
portfolio_equity.csv = F30B9F542C5C611B8BAA54B3D4D5D2B35B68A905A57EDC785D10F2B0F78B4ED9
portfolio_report.txt (Generated line removed) = 13E81C5D64EEB2336DC6FF687364819DCA63C92B7A283CFA6749E7EC5765B177
```

Compile, CLI, diff, and secret-scan receipts are recorded in `CODEX_FINDINGS.md`.

## 10. Honest remaining risks

- No terminal-connected demo lifecycle has been run in this environment.
- A-open/initial-SL state is unverified by design; periodic snapshots prove only observed current
  state.
- A hard process kill can lose queued intents, results, or decision-only evidence before fsync. A
  missing fill/intention is detected from broker facts where possible, and every unclean restart is
  permanently coverage-incomplete; a rejected/no-fill attempt cannot silently inherit a clean
  epoch.
- Observer initialization failure deliberately preserves trading and disables the observer; the
  collector/liveness check exposes the missing current observer while that gap remains current.
- Because capture is default-off and is forbidden from blocking trading, the ledger cannot prove
  that no separate, sequential engine process ran without `--shadow-ledger-dir` between a prior
  clean seal and a later opt-in start. A clean report certifies the active observed epoch, not
  launcher/watchdog continuity. Deployment adoption or an independent process monitor is required
  for that stronger claim.
- Demo fills validate plumbing, not real-money slippage.
- Retired sleeve/wind-down lifecycle instrumentation remains outside this comparison.

Nothing here authorizes real capital. The honest state is **FINAL REVIEW CANDIDATE / DEMO PILOT
REQUIRED / REAL CAPITAL NO-GO**.
