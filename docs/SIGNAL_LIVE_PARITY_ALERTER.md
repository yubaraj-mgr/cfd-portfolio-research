# Signal-vs-Live Parity Alerter

## Purpose and boundary

This is a read-only, DEMO-only operations check. It answers one narrow question: did the broker record the same fresh trades that the running model recorded as signals?

It never generates a signal, places or changes an order, closes a position, starts the engine, or changes the golden master. A tool failure is reported as a coverage failure and cannot affect the live engine.

The alerter can audit only signals that reached `signal_decisions.csv`. It **cannot detect a dark builder** that failed before writing any signal row. Builder execution/liveness and builder-to-backtest parity remain separate certification checks.

## Sources and matching

The alerter reads:

- `signal_decisions.csv` for model signals and the engine's recorded disposition;
- `order_intents.csv` for the frozen signal/attempt identity used before send;
- `order_results.csv` for broker order/deal/position identifiers; and
- MT5 `history_deals_get` plus `positions_get`, restricted to this desk's magics, for broker truth.
- a contemporaneous MT5 tick for broker/host clock alignment. MT5 exposes BlackBull tick and deal
  epochs in broker-server wall time, so the collector does not assume they are UTC. It derives the
  server-to-UTC candidate from a liquid `BTCUSD` or `EURUSD` reference to the nearest 15 minutes,
  then requires it to equal BlackBull's documented calendar value: UTC+2 in winter or UTC+3 during
  US DST. The season is selected from trusted host UTC at the exact New York transition instants,
  not from the untrusted broker timestamp. One shared offset normalizes every candidate before the
  unchanged 300-second freshness test; the full offset is retained separately for history queries
  and deal-time alignment.
  Current-position and recorded symbols are preferred, while the broker-mapped BTC/EUR clock-only
  candidates keep an otherwise empty ledger measurable. BTC can therefore anchor a weekend run
  when FX is closed. A briefly unchanged but recent tick remains usable; a stale, calendar-
  inconsistent, implausibly offset, or missing reference remains a coverage failure rather than
  calibrating itself as another timezone.
- the atomic demo `logs/last_acted.json` watermark, captured before and after the collector's
  source cut, solely to corroborate `SKIP_STALE`. Certification is per `(symbol, timeframe)`:
  unrelated books may advance, but a missing or changed relevant key is never trusted.

It joins a signal to a broker open using durable broker identifiers and the ledger's attempt token, then checks the recorded module/magic, symbol, side, and bar identity. The bar label is preserved exactly as the broker/server-time candle recorded it; the tool does not pretend that this timezone-naive identity is UTC. It does not recreate strategy logic or infer a signal from price data. The default grace window is 300 seconds so an order still in flight is `PENDING`, not prematurely called missed.

## Outcomes

- **EXTRA**: the broker has an owned opening trade with no corresponding recorded model signal. This is always a high-priority finding. Duplicate opens for one signal also count as EXTRA.
- **MISSED**: a recorded model signal has no broker open after the grace window and its final recorded disposition gives no approved reason. Only unexplained misses alert.
- **EXPLAINED**: no broker open was expected for a recorded, known-good reason. The alerter does
  not trust the disposition label alone. A `SKIP_MIN_LOT` decision carries a versioned receipt in
  its signal row containing the exact equity, risk percentage, stop/tick economics, computed raw
  lot, sizer output, and resolved broker minimum/step/maximum. The alerter independently recomputes
  the lot and explains the skip only when the receipt proves raw lot is below minimum. Missing or
  contradictory receipts remain coverage failures. `SKIP_EXISTING` needs an independently
  reconstructed open broker lifecycle;
  `SKIP_ONE_PER_DAY` needs an earlier same-day broker entry; and `SKIP_STALE` needs the actual
  persisted `(symbol, timeframe)` watermark plus a consistent bar comparison. Missing or
  contradictory proof is coverage-incomplete, never a silent pass. Market/feed holds remain
  visible explained decisions. `DRY_RUN_NO_SEND` remains inconsistent in this DEMO-only tool rather
  than being silently excused. These appear in the report but do not alert as MISSED.
- **PENDING**: the grace window has not expired. At the 21:45 boundary, a very recent signal may remain pending until the next run.
- **COVERAGE FAILURE**: a source is missing, stale, ambiguous, inconsistent, non-DEMO, or the MT5 read fails. The tool refuses to declare parity clean.

If a trend gate prevents a signal from firing, there is no signal row and therefore no MISSED alert. That is correct: this tool compares recorded signals with broker opens; it does not judge whether a builder should have signalled.

A scheduled interval is certified quiet only when there has been no engine order activity and no
owned broker deal since the prior durable **CLEAN** parity cut (the first run uses observer
activation). The full comparator still audits everything from activation, so this notification
cursor cannot hide an older EXTRA/MISSED or a missed scheduled run. A corrupt, incompatible, or
non-clean prior report disables silence and the next clean recovery is published.

Quiet certification also requires the current observer heartbeat, every journal read, both broker
APIs, and broker/host clock alignment to pass. That result is CLEAN and sends no Telegram. Empty
arrays caused by a stale observer, read failure, failed broker API, or unusable clock tick can
never take this path; they remain `COVERAGE_INCOMPLETE`. An owned broker entry without a model
signal remains an `EXTRA`, including on an otherwise quiet run.

## Telegram format

Clean runs that contain audited activity send one line to the existing `ops` channel. A fully
certified no-activity window writes its Markdown/JSON receipt but deliberately sends no Telegram:

```text
✅ SIGNAL↔LIVE PARITY OK | DEMO | cut=<UTC> | signals=<N> | broker_opens=<N> | EXTRA=0 | MISSED=0
```

Findings are chunked to Telegram's safe message size:

```text
🚨 SIGNAL↔LIVE PARITY | DEMO | cut=<UTC> | EXTRA=<N> | MISSED=<N>
EXTRA | <module> | <symbol> | bar=<recorded-server-time-or-UNKNOWN> | magic=<magic> | position=<id> | deal=<id> | <reason>
MISSED | <module> | <symbol> | bar=<recorded-server-time> | disposition=<value> | reason=<detail> | no broker open after <grace>s
```

Operational failures are not presented as a trading conclusion:

```text
❌ SIGNAL↔LIVE PARITY COVERAGE FAILURE | DEMO | stage=<stage> | <reason> | no parity conclusion
```

No Telegram credentials are stored in this product. Notification configuration remains in the desk's existing private environment/configuration.

## Running and outputs

From the repository root:

```powershell
python tools/shadow_parity_alert.py
python tools/shadow_parity_alert.py --telegram
```

The default input is the canonical active observer directory, `logs/shadow_ledger_v2`.

Monthly journal rotation is optional and remains off by default. To enable it for the observer:

```powershell
python run_portfolio_live.py --mode demo --shadow-ledger-dir logs/shadow_ledger_v2 --shadow-ledger-rotate-monthly
```

The seven engine-written time-series families then use
`<ledger>/<journal-stem>/<YYYY>/<MM>.csv` with each month's atomic `.events` sidecars. Activation,
liveness, context, and other singleton receipts stay at the ledger root. The collector merges
legacy flat journals with rotated buckets and opens only months intersecting the reconciliation
window. A durable bucket registry makes deletion of a previously created month a coverage failure.
After a rotated append failure, that writer epoch stays coverage-incomplete and fails subsequent
observer appends immediately; it does not rescan the full journal family for every live event.

The default reports are:

- `reports/shadow_parity/SHADOW_PARITY_REPORT.md`
- `reports/shadow_parity/shadow_parity_report.json`
- scheduled-run console log: `logs/shadow_parity_alert.log`

Exit codes are `0` for clean, `2` for EXTRA/MISSED findings, and `3` for an operational or coverage failure.

## Windows scheduling

The default task is `TradingDeskSignalParityAlerter`, running nightly at 21:45 local Windows time, immediately after the desk auditor. Register it from PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File tools/register_shadow_parity_task.ps1
```

Preview without changing Task Scheduler:

```powershell
powershell -ExecutionPolicy Bypass -File tools/register_shadow_parity_task.ps1 -WhatIf
```

Choose another daily time or a minute cadence when validating plumbing:

```powershell
powershell -ExecutionPolicy Bypass -File tools/register_shadow_parity_task.ps1 -At 22:15
powershell -ExecutionPolicy Bypass -File tools/register_shadow_parity_task.ps1 -Cadence Minutes -EveryMinutes 30
```

The task runs only for the current interactive Windows user, at limited privilege, with no stored password. It may start on battery, catches up after a missed start, and uses `IgnoreNew` so runs never overlap. `tools/run_shadow_parity.bat` derives the repository root from its own location, enables UTF-8, uses `PYTHON_EXE` when supplied (otherwise `.venv`, the per-user Python install, `python.exe`, then `py.exe -3`), forwards CLI arguments, logs output, and preserves the CLI exit code.

After this product is landed, restart the DEMO observer through the desk's normal controlled procedure before enabling the task. The observer and auditor intentionally require the same exact source receipt; running the new auditor against a still-old observer returns coverage failure rather than a false clean. The task does not perform that restart itself.

In Task Scheduler, `LastTaskResult = 2` means the comparison completed and found EXTRA/MISSED items; `3` is a genuine coverage, operational, or delivery failure. The 21:45 default is an M15 boundary, so a just-created signal can honestly report `PENDING`; move the task a few minutes later with `-At` if that contention/noise matters operationally.
