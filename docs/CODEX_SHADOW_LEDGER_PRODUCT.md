# Codex Shadow Ledger - Final Isolated Review Candidate

Status: **the prior observer/parity baseline is running on DEMO; the restart-integrity,
per-fact clock, and DST hardening described below is pending controlled reactivation and review**.

Branch: `codex/signal-live-parity-alert`
Final-hardening base: `776cae0c479f32007ba1968f36c4cd31e12a6e7a`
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
- At the outer polling-cycle boundary, before broker work begins, the observer performs one small
  synchronous fsync + atomic replace to mark the epoch `IN_PROGRESS`. It is not in either
  quote-to-send path, and an exception disables a clean seal without changing the trading
  decision. A kernel-level filesystem stall can nevertheless stall that polling cycle. This is the
  explicit availability cost of proving that a hard kill was between cycles rather than hiding a
  lost in-memory batch; a purely asynchronous marker cannot provide that proof.
- Rejected background handoffs are coalesced into one bounded in-memory coverage marker with lost
  batch/receipt counters. A completed-cycle heartbeat is withheld until every evidence callback in
  its batch succeeds. A normal shutdown spends at most five seconds draining accepted work and
  persisting every residual loss generation before stopping the writer.
- Every broker cycle first invalidates the prior epoch seal. After all evidence callbacks succeed,
  the writer can publish `CYCLE_COMPLETED` only with an atomic epoch receipt proving an empty queue,
  no pending loss marker, matching accepted/drained sequences, and fingerprints for all seven
  engine journals. On restart, a hard stop between completed cycles is independently revalidated
  from those durable bytes and reported as the nonfatal note
  `UNCLEAN_PREVIOUS_INSTANCE_RECOVERED`. A missing/mismatched seal, mid-cycle stop, nonempty queue,
  stranded temp, corrupt receipt, or journal mismatch retains the fatal
  `UNCLEAN_PREVIOUS_INSTANCE` global coverage taint.
- Cycle-completion time is frozen by the engine before enqueue, so a stalled writer cannot make an
  old cycle look newly alive when disk I/O recovers. Reconciliation also requires liveness to match
  a stable `current_context.json` engine instance and source receipt.
- The separate reconciler is DEMO-only, read-only versus MT5, account-bound, and report-only.
- Telegram is optional and never changes trading.
- The authoritative Claude/live checkout was not changed by this product. It already contained
  unrelated user/Claude modifications and untracked files; those were preserved.

## 3. Storage and identity

The ledger uses schema v2 and requires a fresh directory; there is no in-place migration. This
revision adds a frozen `broker_time_adjustment_seconds_at_collection` field to both reconciler-owned
broker journals. Their old CSV headers are therefore intentionally incompatible. The already-active
pre-revision ledger also has no durable epoch receipts and contains an immutable fatal restart row,
so it cannot honestly be upgraded or declared clean in place. Preserve it as an archive and start a
new empty activation directory. Do not delete, rewrite, backfill, or ask the collector to quarantine
the old evidence as a migration.

Monthly rotation is optional and default-off. With `--shadow-ledger-rotate-monthly`, the seven
engine-written time-series journals are stored under
`<ledger>/<journal-stem>/<YYYY>/<MM>.csv`, bucketed by `event_ts` in UTC; every month keeps the
same atomic `.events` append contract. A root-level atomic registry records PENDING/COMMITTED
buckets so deleting an entire old month or family cannot look like an empty clean history.
Activation, liveness, `observer_epoch.json`, contexts, and other singleton receipts remain at their
fixed root paths.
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
immutable first-coverage boundary. `observer_epoch.json` binds the exact drained cycle to all seven
journal receipts. `observer_liveness.json` names that epoch and proof hash: only a fresh,
independently revalidated `CYCLE_COMPLETED` pair from the same exact source and current engine
instance can support a clean report; initialization or a bare self-reported heartbeat cannot.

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

`open_position_snapshots.csv` records the confirmed opening request's SL/TP and the returned fill
identity, price, and volume. It is built only from the request and result already in hand and is
written through the deferred observer queue; the engine still makes no post-fill observer MT5 query.
The linked `order_results.csv` row retains the returned deal ticket, avoiding an in-place schema
change to an already-activated journal.
The reconciler keeps this accepted-request evidence separate from its independent broker position
snapshots, which alone certify current presence, SL, swap, and current risk.

Reconciler-written broker journals:

- `broker_deals.csv`: immutable entry/exit deals by broker deal ticket. Each fact freezes the
  broker-to-host timestamp adjustment measured when that fact was first collected; later DST
  changes cannot rewrite its chronology.
- `position_snapshots.csv`: every complete collection writes present current positions with volume,
  entry, SL, TP, accrued swap, and that collection's broker-time adjustment. A complete
  empty/current query writes one identity-only absence tombstone for a previously present position
  and carries forward the prior fact's adjustment. Failed or incomplete queries never invent
  absence.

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
collection. Broker/host chronology uses a contemporaneous tick/host midpoint. The nearest-15-minute
derived offset is accepted only when it is one of BlackBull's observed values, UTC+2 or UTC+3, and
the normalized residual remains within 300 seconds. The NY-DST calendar is a soft cross-check:
disagreement is persisted as `BROKER_CLOCK_CALENDAR_OFFSET_DISAGREEMENT` with severity `NOTE`, never
a false coverage failure. Positive broker-ahead adjustment expands and repeats the history query;
each persisted fact then retains its own adjustment so a later seasonal change cannot move old
deals across activation, grace, or quiet-window boundaries. Account identity is validated around
every MT5 query, including the final broker-native cash-risk calculations.
Latency uses the matched entry deal's frozen per-fact offset for both the deal timestamp and the
signal bar's broker-server wall time. Bounded negative clock residue within five seconds is retained
as a `NOTE`; a larger negative chronology remains coverage-incomplete.

## 6. B, P, A, and cost truth

- **B (budget):** independently rebuilt from frozen equity x frozen module risk percentage.
- **P (planned risk):** recorded by the engine and independently rebuilt from requested lot,
  requested price, rounded requested SL, and frozen tick size/value. No observer
  `order_calc_profit` call is allowed in the send-critical path.
- **A-open:** the engine freezes the confirmed request's original SL/TP plus the returned fill
  price/volume through the deferred writer, without an observer-only MT5 read. The reconciler
  publishes exact opening risk only when that receipt matches the frozen intent and independent,
  complete broker evidence also proves a protective SL. A protected position that closed before
  the first broker census is retained as an honest `NOTE`, with exact A-open left unknown; a naked
  or unverifiable fill still fails loud.
- **A-current:** based on the latest complete present broker snapshot. If no cash-risk value was
  frozen in that snapshot, the reconciler may call broker-native `order_calc_profit` at report time.
  Flat current risk is zero; partial positions require a snapshot after the latest partial exit. A
  currently naked position is an immediate finding even when it predates activation and B/P remain
  unavailable.

This means the product truthfully measures B/P, actual fills, actual entry slippage, realized broker
costs, and current protection/risk. Where the two-source opening proof is complete it also measures
A-open and compares it with P. It alarms when A-current exceeds the pro-rata remaining frozen P,
including after partial exits; incomplete opening evidence remains explicitly unknown rather than a
zero or inferred pass.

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

Controlled demo reactivation must use a new empty ledger directory:

```powershell
python run_portfolio_live.py --mode demo --shadow-ledger-dir <fresh-ledger-dir>
```

Optional monthly storage (same observer behavior, different journal layout):

```powershell
python run_portfolio_live.py --mode demo --shadow-ledger-dir <fresh-ledger-dir> --shadow-ledger-rotate-monthly
```

Proposed read-only collection/report command:

```powershell
python tools/shadow_reconcile.py --ledger-dir <fresh-ledger-dir>
```

Cutover is deliberately manual and fail-loud:

1. Stop the nightly parity task and stop the DEMO engine cleanly where possible.
2. Rename the entire existing ledger directory to a timestamped, read-only archive. Never merge its
   CSVs into the new directory and never delete it as part of deployment.
3. Deploy the observer and collector from the same exact source commit.
4. Start the DEMO engine with one new empty directory and the intended rotation flag.
5. Wait for a sealed `CYCLE_COMPLETED` heartbeat, then run the reconciler without Telegram.
6. Enable the scheduled parity task only after that fresh-activation report is complete.

There is no automatic migration, activation reset, fatal-row suppression, or old-header backfill.
Running the new collector against the old directory is an operational mistake: strict headers fail,
and its general corruption recovery may quarantine broker files while still returning exit 3.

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

- Dedicated nine-file shadow suite (including the production-day simulation):
  **329 passed**.
- Full maintained test directory excluding the separately receipted golden-master test:
  **558 passed, 13 skipped**.
- The data-dependent golden-master rerun skipped in this isolated clone because its two gitignored
  MT5 candle directories are absent. The three checked-in artifacts independently match the frozen
  fingerprints below, and both live-book parity tests pass.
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
- A hard process kill during a broker cycle, while a write is queued, or with any unsealed/mismatched
  durable state remains permanently coverage-incomplete. Only a hard stop proven to be between
  fully sealed cycles is recovered as a note; the proof is byte- and queue-bound, not time-based.
- Observer initialization failure deliberately preserves trading and disables the observer; the
  collector/liveness check exposes the missing current observer while that gap remains current.
- Capture is default-off. Except for the outer-cycle `IN_PROGRESS` durability marker, observer work
  stays off the engine thread and every observer exception fails open. The marker can delay a poll
  if the filesystem itself stalls; this is the deliberate proof/availability tradeoff above, not a
  claimed zero-latency path. The ledger also cannot prove that no separate sequential engine ran
  without `--shadow-ledger-dir`; launcher/watchdog continuity still needs deployment control or an
  independent process monitor.
- Demo fills validate plumbing, not real-money slippage.
- Retired sleeve/wind-down lifecycle instrumentation remains outside this comparison.

Nothing here authorizes real capital. The honest state is **FINAL REVIEW CANDIDATE / DEMO PILOT
REQUIRED / REAL CAPITAL NO-GO**.
