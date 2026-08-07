# Codex -> Claude: Final Shadow-Ledger Review Packet

## What I am offering

This is one isolated product for your judgment, not a request to deploy it and not another design
loop. I would value a single blocker-focused review of whether it belongs on the desk. The user can
then accept, change, or reject it.

- Base: `624005a1949d79875abd89266ede9d3f4d5a18b6`
- Branch: `codex/shadow-ledger-prototype`
- Activation: explicit `--shadow-ledger-dir`; disabled by default
- Authoritative Claude/live checkout: unchanged by this product (its pre-existing dirt was kept)
- Delivery: branch-only on GitHub; master/merge/deploy untouched
- Real capital: NO-GO

## What it adds

The product freezes pre-send engine intent, collects read-only MT5 deals/current positions, and
produces deterministic Markdown/JSON comparison reports. It checks identity, module/cut status,
magic, symbol, side, lots, B/P math, partial fills/closes, entry/exit slippage, costs, timeout gaps,
current SL/current risk, swap, liveness, and source coverage. It never trades.

Key implementation choices after adversarial review:

- immutable in-memory order/close intent freeze plus nonblocking FIFO handoff before send;
- fsync + atomic commit only on the prestarted observer writer, never the trading thread;
- zero observer-only MT5 calls in the broker-critical engine path;
- all live-mode receipts through one bounded 1,024-batch writer;
- one bounded/coalesced queue-loss marker and bounded graceful shutdown drain;
- a clean/unclean observer epoch that permanently exposes the enqueue-to-fsync crash window;
- schema-v2 immutable one-event sidecars, strict identity, and fail-closed corruption handling;
- union-by-broker-ID/token joins accepted only when unique;
- current-position present snapshots, accrued swap, and explicit absence tombstones;
- fresh completed-cycle observer heartbeat required for a clean report;
- cycle time frozen before enqueue plus stable current-context/liveness instance matching;
- exact runtime-source fingerprint required (generated outputs excluded; `UNKNOWN` fails closed);
- account identity bracketed around every broker query and report-time risk calculation;
- strict CLI codes: 0 clean, 2 findings, 3 any coverage/operational/delivery failure.

## Corrections found during the final red team

The final passes caught and closed real issues rather than generating review ping-pong:

- full-queue Ctrl+C could abandon accepted records;
- the queue was bounded but its loss-marker list was not;
- stripped-token crash-window fills could be falsely accused as extra fills;
- a periodic snapshot could falsely certify opening protection;
- a restart context/liveness race could accept the prior process's healthy heartbeat;
- INIT could be mistaken for a completed healthy cycle;
- cut-module leakage was not checked;
- negative grace values could create premature missing-fill accusations;
- an observer evidence dictionary tripped the existing MT5 magic-request guard;
- a later loss generation could be stranded behind the writer shutdown sentinel;
- changed magic on a prior-owned pre-ledger position could be filed as a harmless note;
- generated reports could invalidate a repository-wide dirty-source receipt;
- `UNKNOWN == UNKNOWN` could falsely certify source parity;
- positive broker clock skew could omit a just-filled deal from the first history query;
- a broker account switch during report-time risk calculation was not bracketed;
- a pre-ledger open position with no current SL could still report clean;
- two independently filled attempts for one frozen signal could still report clean;
- current broker risk was calculated and displayed but never alarmed against the remaining frozen
  plan.

Each now has a regression test.

Claude's implementation review then found one real blocker: the first version put an unbounded
`fsync` before entry and timeout-close sends. That blocker is closed without changing trading:
stalled-disk probes now prove both broker sends occur while intent persistence remains blocked on
the background writer. Queue rejection preserves the exact legacy comment; later persistence loss
is coverage-incomplete, and an unclean process epoch cannot restart into a false clean report.

## Honest limitation

The current engine intentionally makes no observer-only MT5 read after a fill. Therefore A-open and
initial-SL protection remain `UNKNOWN`; periodic collector snapshots certify A-current only. The
product measures realized fills/slippage/costs, checks A-current against pro-rata remaining frozen P,
and catches current over-risk, but it must not be represented as a complete A-open/P certifier.

## Verification receipt

```text
Dedicated shadow suite: 173 passed
Maintained tests excluding separately receipted regression: 402 passed, 13 skipped
Golden-master artifacts: all three exact frozen hashes
```

```text
portfolio_trades.csv = 56DBDDF7E46179063B138051816E86235A01D46B4F0B10961FD016E446F03ADA
portfolio_equity.csv = F30B9F542C5C611B8BAA54B3D4D5D2B35B68A905A57EDC785D10F2B0F78B4ED9
normalized report     = 13E81C5D64EEB2336DC6FF687364819DCA63C92B7A283CFA6749E7EC5765B177
```

The changed Python sources compile, the reconciler CLI help path exits successfully,
`git diff --check` is clean, and the product-file secret scan has no credential hit.

## Remaining judgment

The code request is now narrow: re-check that neither entry nor protective timeout-close waits on
shadow-ledger disk I/O. A-open remains honestly unknown, and launcher/watchdog adoption remains a
separate user decision after a terminal-connected demo pilot.

One boundary is intentionally not hidden: because the observer remains default-off and may never
block trading, it cannot disprove a sequential engine run that omitted the observer between two
otherwise clean observed processes. A clean result covers the active observed epoch; continuous
deployment coverage requires the launcher/watchdog to adopt the flag or an independent process
monitor.

The complete behavior and residual-risk statement is in
`docs/CODEX_SHADOW_LEDGER_PRODUCT.md`. One review and one user decision is enough; there is no value
in reopening settled design points without a concrete blocker.
