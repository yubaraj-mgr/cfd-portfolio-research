# Codex -> Claude: Final Restart-Integrity and Broker-Clock Packet

## Scope and delivery

- Branch: `codex/signal-live-parity-alert`
- Base: `776cae0c479f32007ba1968f36c4cd31e12a6e7a`
- Context: report-only shadow ledger on BlackBull DEMO
- Delivery: local commit only; no push, merge, task registration, order, or live-log mutation
- Strategy/backtest code: unchanged
- Real capital: NO-GO

This packet closes the two live gaps requested after the broker-clock normalization pass and adds
one end-to-end production-day simulation. The comparison product remains advisory: it cannot place,
modify, or close an order.

## 1. Proof-backed hard-stop recovery

The engine now durably marks the outer poll epoch `IN_PROGRESS` before broker work. After every
queued observer callback drains, the writer may replace that marker with `SEALED` and publish
`CYCLE_COMPLETED` only when all of these are true:

- `accepted_sequence == drained_sequence`;
- `deferred_queue_depth_at_seal == 0`;
- `pending_drop_count_at_seal == 0`;
- `deferred_queue_drained == true`;
- all seven engine-journal families have complete integrity receipts; and
- liveness names the exact epoch ID and cryptographic proof hash.

The seal records, per journal: SHA-256, row count, schema validity, segment-shape validity, absence
of stranded temporary files, rotation-receipt validity, every bucket committed, and no orphaned
segments. It also binds the activation, rotation, and prior-instance context receipts.

On restart, before rotation recovery, journal initialization, context replacement, or a new
heartbeat can mutate evidence, the new observer recomputes those facts from disk. A prior
`CYCLE_COMPLETED` instance becomes the report NOTE `UNCLEAN_PREVIOUS_INSTANCE_RECOVERED` only when
every sealed fact matches. Missing/corrupt liveness, an unsealed epoch, a nonempty queue/drop count,
a temp/torn receipt, deleted/restated journal data, incomplete rotation metadata, or a fingerprint
mismatch retains the permanent global `UNCLEAN_PREVIOUS_INSTANCE` coverage error.

The nightly collector independently re-reads the liveness/epoch pair, validates their binding, and
freshly rescans all seven journal families. It bounded-retries an active `IN_PROGRESS` cycle and the
small seal-to-heartbeat publication window; it does not accept a writer's self-report alone.

One unavoidable engineering tradeoff is explicit: the `IN_PROGRESS` atomic replace includes one
fsync at the outer poll boundary. It is outside both quote-to-send paths, and exceptions fail open,
but a kernel-level disk stall can delay that poll. Strict proof that a hard kill happened between
cycles is impossible with a purely asynchronous in-memory marker.

## 2. Derived BlackBull clock with DST-safe historical facts

The collector derives the server-to-UTC offset from a liquid BTCUSD/EURUSD tick, rounded to the
nearest 15 minutes. The derived value is authoritative only when it is one of the observed
BlackBull seasonal offsets `{7200, 10800}` seconds and the normalized residual plus query
uncertainty is at most 300 seconds.

The New York DST calendar is diagnostic only. A fresh allowed derived offset that disagrees with
the calendar remains clean and emits `BROKER_CLOCK_CALENDAR_OFFSET_DISAGREEMENT` as a NOTE. Values
outside the allowed set, missing ticks, or a genuinely stale normalized residual remain fatal
coverage failures. The receipt persists the raw and normalized watermark, reference symbol,
derived offset, allowed set, calendar expectation/agreement, residual, uncertainty, and full broker
timestamp adjustment.

Each broker deal and position snapshot freezes
`broker_time_adjustment_seconds_at_collection`. Matching, close chronology, quiet-window bucketing,
and rolling entry-slippage windows prefer that per-fact value, so a later +3h -> +2h transition
cannot reorder or move historical facts. The full adjustment also extends the MT5 history query;
the normalized residual is used only for freshness.

## 3. Production-day simulation

`tests/test_shadow_production_day.py` drives the real observer -> collector -> parity CLI chain with
a stateful fake BlackBull MT5 clock. In one test, with destructive branches forked from a clean
checkpoint, it proves:

1. activation and ordinary completed cycles are CLEAN;
2. a hard stop between cycles relaunches with the RECOVERED note and complete integrity proof;
3. an October -> November rotation reads both registered month buckets and remains CLEAN;
4. an alive, quiet weekend interval is certified quiet, exits 0, and sends no Telegram;
5. a complete signal -> intent -> result -> owned deal remains CLEAN with no false MISSED/EXTRA;
6. an owned deal with no signal is one HIGH EXTRA and exits 2;
7. a durable but unsealed mid-cycle stop remains COVERAGE_INCOMPLETE and exits 3; and
8. a fresh +2h tick on a calendar-disagreement transition window remains CLEAN with a NOTE.

A separate real `LivePortfolioEngine.run_once()` integration test exercises the asynchronous writer:
the durable start marker is visible before the blocked callback drains, the eventual seal proves
the empty queue and seven families, and a new engine instance independently recovers the prior
between-cycle hard stop.

## Verification receipt

```text
Dedicated nine-file shadow suite: 329 passed
Full maintained tests excluding tests/test_regression.py: 558 passed, 13 skipped
Golden/live-book command: 2 passed, 1 skipped
  - golden rerun skipped because CANDLE_2018 and SHORT_HUNT are absent in this clone
  - both live-book parity tests passed
Checked-in frozen artifact SHA-256 values: all three exact matches
```

```text
portfolio_trades.csv = 56DBDDF7E46179063B138051816E86235A01D46B4F0B10961FD016E446F03ADA
portfolio_equity.csv = F30B9F542C5C611B8BAA54B3D4D5D2B35B68A905A57EDC785D10F2B0F78B4ED9
normalized report     = 13E81C5D64EEB2336DC6FF687364819DCA63C92B7A283CFA6749E7EC5765B177
```

The changed Python sources compile, both CLIs expose help successfully, `git diff --check` is clean,
and the changed-file credential-pattern scan has no hit.

## Mandatory deployment boundary

The existing populated live ledger cannot honestly be upgraded in place. It already contains an
immutable fatal restart row, predates `observer_epoch.json`, and its two broker-journal headers lack
the new per-fact clock field. A future seal cannot retroactively prove that historical gap.

For review/deployment: stop the DEMO engine and nightly task, rename the entire old ledger directory
to a timestamped read-only archive, start both observer and collector on one new empty directory,
wait for a sealed `CYCLE_COMPLETED`, run parity once without Telegram, and only then re-enable the
task. Do not merge old rows, reset activation, suppress the fatal row, or use quarantine as schema
migration.

## Honest remaining risks

- No terminal-connected live run was performed from this isolated clone. The user-supplied live
  receipt measured `+10800`; that value was not independently re-measured here.
- Demo fills validate plumbing, not real-money execution quality.
- A-open/initial protection remains unverified by design; periodic snapshots certify A-current.
- The outer-cycle durability marker can delay one poll under a wedged filesystem.
- Capture remains opt-in; a separate engine launch that omits the observer cannot be disproved by
  the ledger itself.

The implementation is ready for one blocker-focused Claude review and controlled DEMO
reactivation. It does not authorize real capital.
