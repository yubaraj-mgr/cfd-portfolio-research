# Shadow Ledger — Live-vs-Intended Execution Reconciliation (Design v1)

**Status:** APPROVED DESIGN, now implemented as an isolated review candidate on
`codex/shadow-ledger-prototype`. Current behavior and residual limits are authoritative in
`docs/CODEX_SHADOW_LEDGER_PRODUCT.md` and source. Report-only tooling. DEMO engine.
**Author:** Claude (desk manager). **Adversarial review:** Codex (2 passes: strawman → GO-with-changes;
written design → GO).
**Date:** 2026-08-05. **Reviewed against:** repo HEAD `36722f0`.
**Golden master:** untouched by this design (new tooling + a report-only fix; no strategy/`pbf` logic).

---

## 0. Purpose & scope

Close the forensic audit's **#1 open live risk (C2): realized-vs-modelled execution drift** — chiefly
slippage, but also sizing error, missed/extra fills, and cut-module leaks. The forensic receipt: adding
a flat **−0.05R per trade** cut weighted net R by **24.3%** (1,107.0R → 838.5R) and deepened DD
−41.8% → −64.8% (`PORTFOLIO_FORENSICS_REPORT.md:416`). So *systematic* execution drag is a top-tier
risk, and we currently **cannot measure it**.

**In scope (v1):** a per-signal, per-trade ledger that records what the model **intended** (frozen at
decision time) and what the broker **actually did** (from MT5 deal/position history), then diffs the two
on the dimensions where a mismatch is meaningful. Report-only, Telegram alerts, extends
`tools/desk_auditor.py`.

**Explicitly NOT in scope:** any change to strategy logic, sizing, or `pbf`; any automatic
close/throttle/resize; a second strategy implementation; tick replay / shadow backtest; equity-curve or
P&L "matching."

**Hard truth (banner on every report):**
> `DEMO PLUMBING: VERIFIED · REAL EXECUTION DISTRIBUTION: UNVERIFIED`
>
> Demo fills are broker-simulated and do **not** represent live fill quality (BlackBull's own demo
> guidance). This tool certifies the *plumbing* (IDs, joins, frozen sizing, lifecycle) on demo; it does
> **not** certify real slippage until a funded pilot. Real capital stays **NO-GO**.

---

## 1. Why this isn't redundant (verified against source)

Every claim below was verified in our code at HEAD `36722f0`.

| Existing mechanism | What it actually does | Gap it leaves |
|---|---|---|
| `reconcile()` (`portfolio_engine.py:308`) | Runs **once at startup** (called :1181, *above* the poll loop); logs open positions + rogue-magic check (`_check_rogue` :380). **No intended-order state, no per-poll compare.** | No intended-vs-actual layer exists at all. |
| `_detect_closes` / `_check_rogue` (per poll) | Broker SL/TP → alerts; foreign-magic alarm. | Doesn't compare fills to intent; can't see sizing/slippage. |
| `tools/live_status.py` | Status + realized-P&L view, LIVE/CUT tags. | Not reconciliation. |
| CI parity tests | Prove **source logic == pbf** and roster wiring. | Prove nothing about whether BlackBull *received, filled, priced, charged* the intended trade. |
| `tools/desk_auditor.py` | Audits **closed** positions only (`:118,:129`; skips still-open `:131-134` and partials `:137-138`). | (a) Over-sized **open** positions invisible until flat. (b) A signal that never became a deal is undetectable. (c) **Bug** — see §7. |

**Unique catches the shadow ledger adds:** expected signal but no order/fill; broker fill with **no
matching intent** (even under a valid magic); wrong side/module/lot/SL/TP; partial fill; late fill after
an ambiguous send; dropped leg from a batch; runtime cut-module / manual-EA leak; requested-vs-filled
price and each cost component (spread / commission / swap) separately.

---

## 2. Design principles (the corrections that shaped v1)

1. **Slippage, spread, swap, commission, latency are noisy *measurements*, not deterministic
   mismatches.** Only signal identity, side, requested lot, SL/TP, and fill-without-intent are
   deterministic. Alarm on the deterministic set; **accumulate a distribution** on the measured set and
   threshold on the *average*, never one noisy fill.
2. **There is no single "model entry price."** `pbf` enters at the **next bar's open**
   (`portfolio_backtest_full.py:334`), which does not exist when the signal bar closes (`:317`). Record
   **three prices**: (a) signal reference = last closed price known at decision, (b) pre-send tradable
   bid/ask + requested price, (c) actual broker deal VWAP.
3. **Every emitted signal needs a disposition** (§6). Otherwise a normal `SKIP_EXISTING`/`HOLD_CLOSED`
   looks like a missing fill.
4. **"Actual" comes from MT5 deal/position history — never the engine's booked object.** `_book_fill`
   substitutes the *requested* price/volume on any falsy broker field
   (`portfolio_engine.py:1002-1004`), which can manufacture requested-lot / zero-slippage / perfect-risk.
   A ledger built from that would certify a lie. Pull the truth from `history_deals_get(position=…)` /
   `positions_get`; **missing history → `UNKNOWN`, never "matched."**
5. **Freeze intent at decision time.** Intended risk = (equity **at order time**) × (risk% **in force at
   booking**). Never recompute from live equity or the current risk map (that is the §7 bug and the same
   drifting-indicator trap the RV-sleeve kill taught us).
6. **Do not delete expected mismatches — classify and measure them separately** (§5).
7. **Fail loud on coverage gaps.** If ledger persistence fails or history is missing, the report says
   `COVERAGE INCOMPLETE`, never "all clear."

---

## 3. Data model — four append-only event records

Joined by broker **order / deal / position IDs** (not timestamps). Each carries a stable
`signal_id = hash(module, symbol, side, bar_dt)` and, per send attempt, an `attempt_id`.

**To avoid two writers on one file, one record type per file** (engine writes 1–2; the reconciler/auditor
writes 3–4 from broker truth), joined at report time.

### 3.1 `SIGNAL_DECISION` — every signal + its disposition *(engine-written)*
`ts, signal_id, module, magic, symbol, side, tf, bar_dt, disposition, reason_detail`
Disposition ∈ §6. Written at each disposition branch in `evaluate_and_act` / `try_order`.

### 3.2 `ORDER_INTENT` — frozen pre-send economics *(engine-written, the key record)*
`ts, signal_id, attempt_id, module, magic, symbol, side,
 equity_at_decision, risk_pct_at_booking, requested_lot,
 B_budget_usd, P_planned_risk_usd,
 signal_ref_price, presend_bid, presend_ask, requested_price,
 model_sl, model_tp, stop_dist, sl_offset, tp_offset, modeled_spread`
Frozen from the final request-side locals and handed to a bounded FIFO writer **before
`c.send(req)`**. The writer fsyncs and atomically commits it off the trading thread. Queue acceptance
is not called durability: a failed handoff keeps the legacy comment, and an unclean process epoch
permanently marks coverage incomplete. This record is *also* the fix for §7.

### 3.2b `ORDER_RESULT` — the send outcome (the missing lifecycle link) *(engine-written)*
`ts, signal_id, attempt_id, retcode, order_ticket, deal_ticket, request_id, result_comment, disposition`
Captured **immediately after `c.send(req)`** at `portfolio_engine.py:919` — the engine already *logs*
these (`ORDER_RESPONSE` :920-922: `retcode / order / price / volume`), they are just not persisted.
**This is the join key that connects an `ORDER_INTENT` to its `BROKER_FILL_OPEN`** by broker ID —
without it the join has nothing to bind on.
- On `order_send() == None` (IPC-lost reply, ambiguous — `:907-917`): **no broker ID exists.** Record
  `retcode=NONE`, resolve via the existing `_resolve_ambiguous` → `positions_get` re-poll (`:962-982`),
  else mark the eventual fill `UNKNOWN`. **Never** declare a timestamp-based guess `MATCHED`.
- Attempt-token option: the installed MT5 Python binding accepts at most **29 comment characters**.
  Entry and close requests therefore carry only `SL:<16-hex-token>` or
  `SLC:<16-hex-token>`; module identity remains in the magic number and frozen intent row.
  Prefer the returned `order_ticket` as the normal join key and reserve the comment token for
  ambiguous/lost-reply resolution.

### 3.3 `BROKER_FILL_OPEN` — the authoritative open *(reconciler-written)*
`ts, signal_id?, order_ticket, deal_ticket, position_id, symbol, side,
 actual_fill_vwap, actual_volume, effective_sl, effective_tp,
 A_actual_risk_usd, broker_open_time, join_status`
Pulled from `history_deals_get(position=pid)` / `positions_get` — **not** `_book_fill`.
`join_status ∈ {MATCHED, FILL_WITHOUT_INTENT, INTENT_WITHOUT_FILL, UNKNOWN}`.

### 3.4 `CLOSE_COST` — exit economics *(reconciler-written)*
`ts, position_id, exit_price, exit_reason, commission, swap,
 realized_spread_r, close_slippage_r, execution_shortfall_r, expected_gap_tag`
`expected_gap_tag ∈ {NONE, EXPECTED_TIMEOUT_NEXT_TICK}` (model books final-bar close
`portfolio_backtest_full.py:292-294`; live closes at next tick via market DEAL `mt5_client.py:222`).
**Honest-measurement limit:** MT5 deal history gives the exit *fill price* but **not the contemporaneous
bid/ask** when a **broker-side SL/TP** triggered — so `realized_spread_r` **cannot** be separated from
gap/slippage there and MUST be recorded `UNKNOWN`. `close_slippage_r` is computable **only** for an
**engine-initiated** close, where `mt5_client.close_position` (`:222`) captured `tick.bid/ask` in the
request before sending. Do not fabricate a spread where no exit quote was captured.

---

## 4. The B / P / A risk triple (separates rounding from drift)

- **B** = budget = `equity_at_decision × risk_pct/100` (the target).
- **P** = planned risk of the **rounded requested lot** = `requested_lot × stop_dist × contract`.
- **A** = actual risk of the **filled volume** at the effective placed SL.

`B → P` exposes **intentional lot rounding** (a `ROUNDING` label, never an alarm alone).
`P → A` exposes **execution drift / sizing bugs** (alarms per §8). This is the decomposition our current
`desk_auditor` collapses into a single wrong number (§7).

---

## 5. Expected-mismatch classes (measure, don't alarm)

### 5.1 Timeout / weekend-gap
Model books timeout/END at the **final bar's close**; live fills at the **next executable tick**. Record:
- `model_timing_gap_R`: final-bar close → first executable quote (**expected, but real drag — must
  accumulate in the cost report**).
- `broker_close_slippage_R`: requested close quote → actual deal fill.
- tag `EXPECTED_TIMEOUT_NEXT_TICK`. *(Only bites modules with a live timeout cap, e.g. USDJPY 48-bar;
  several modules have TIMEOUT DISABLED.)*

### 5.2 Stale-but-successful feed
There is **no wall-clock age check** anywhere (verified `portfolio_engine.py:284-294`, `feed.py:69-94`,
`portfolio_live.py:96-107`) — staleness is derived only from feed-write *exceptions*, freshness only from
the newest CSV row. Classify:
- `EXPECTED_CLOSED_MARKET_AGE`: market closed, old bar, **no order attempted**.
- `HOLD_REFRESH_FAILED`: explicit feed failure.
- `UNVERIFIED_STALE_SUCCESS`: retrieval succeeded but candle age is abnormal (**finding, not exemption**).
- `STALE_ORDER_ATTEMPT`: an order attempted from an over-age signal (**finding**).

*(The weekend Friday-FX-replay path is real in source but the fill is blocked by `can_open()=False` for a
closed market + the Monday refresh superseding the bar — residual risk only if `can_open()` returns True
while the CSV is still frozen. A wall-clock bar-age veto would close it; logged as a v2 candidate.)*

### 5.3 Latency — split, never blended
- `engine_latency`: signal-bar close → request sent (engine/VPS/poll).
- `broker_latency`: request → deal time (broker/execution).

---

## 6. Disposition taxonomy (`SIGNAL_DECISION.disposition`)

`SENT` · `SKIP_EXISTING` · `SKIP_MIN_LOT` · `HOLD_CLOSED` (market shut, retries on reopen) ·
`HOLD_STALE` (feed refresh failed) · `SKIP_STALE` (dedupe: bar already acted) · `REJECTED` (broker
retcode) · `UNVERIFIED_STALE_SUCCESS` · `UNKNOWN`. A signal with no terminal disposition is itself a
finding.

---

## 7. The `desk_auditor` bug (confirmed) — and its fix

**Bug (verified `tools/desk_auditor.py:158-159, 181, 207`):** the docstring claims intended risk is
"frozen at booking," but the code computes `intended = current_equity × current MODULE_RISK_PCT` at audit
runtime. False-negative:

> Open at $12k → intended $36. Engine wrongly risks **$48**. Closes when equity = $16k → auditor computes
> "intended" = 0.3%×$16k = **$48** → deviation 0% → **reports PERFECT.** Over-risk invisible. (Also:
> changing `MODULE_RISK_PCT`/`RISK_SCALE` re-judges all past trades.)

**Fix (folds into this design):** the `ORDER_INTENT` record *is* the frozen-at-booking truth. The auditor
must read intended `B`/`P` from `ORDER_INTENT` (keyed by position/order) and compare `A` to `P`, instead
of recomputing from live account state. **Sequencing (Codex):** the honest fix can only land in **P2**,
after **P1** creates the frozen record — so **P0** does not "fix" the number, it **relabels today's
recomputed comparison `UNVERIFIED`** so the tool stops asserting a value it cannot trust in the interim.

**Coverage fix:** add a `positions_get()` pass so an over-sized **open** position is flagged now, not
after it closes.

---

## 8. Pre-registered thresholds (do not tune after seeing fills)

Adverse entry slippage is positive: long `(fill − request_ask)/stop_dist`, short
`(request_bid − fill)/stop_dist`.

| Metric | WARN | IMMEDIATE |
|---|---:|---:|
| Filled lot vs requested lot | ≥ 2.5% mismatch | any overfill, or ≥ 5% |
| Actual risk `A` vs planned `P` | ≥ 2.5% | ≥ 5%, or missing/uncomputable SL |
| Planned `P` vs budget `B` | ≥ 5% → label `ROUNDING` | never immediate alone |
| Systematic adverse entry slippage (n ≥ 20) | one-sided 90% lower bound on mean > 0 | one-sided 95% lower bound ≥ 0.05R **in two independent windows** |
| Single execution-tail event | ≥ 0.10R | ≥ 0.25R |
| Actual risk `A` vs planned `P` — **over-size** | ≥ 2.5% | ≥ 5% |
| Actual risk `A` vs planned `P` — **under-size** | ≥ 2.5% (WARN only) | only if lifecycle/partial-fill failure |
| Lifecycle invariant | unresolved after bounded retry | fill-without-intent, duplicate fill, wrong side/magic/symbol, required SL missing |

The **0.05R systematic red line** ties to the forensic receipt (§0), and applies to *persistent bias* —
**not** a raw rolling mean. A naive `mean ≥ 0.05R AND cum ≥ 1.0R` trigger fires on **one** 1R tail across
20 zero-slip fills (1R/20 = 0.05R), falsely labelling a single outlier "systematic." So: keep the
single-tail IMMEDIATE alert separately, and only declare **systematic drift** when a one-sided confidence
bound on the mean is above zero (confirmed in two independent windows). **Asymmetry:** over-sizing is a
ruin risk → the 5% `A/P` IMMEDIATE applies to **over-size**; equivalent under-risk is merely suboptimal →
stays WARN unless it is a lifecycle/partial-fill failure.

---

## 9. What we are NOT building

Second strategy implementation · tick replay / shadow backtest · cumulative equity-curve or P&L matching
· another dashboard · MAE/MFE or edge-decay stats (v1) · any automatic close / throttle / cut / resize ·
a single blended "cost" number (keep spread, request→fill slippage, exit gap, commission, swap separate).

---

## 10. Implementation plan (phased, each independently shippable)

Order matters: P0 cannot honestly "fix" `desk_auditor`'s intended risk before the frozen `ORDER_INTENT`
exists (P1). And the open-position pass is not a final polish — §3.3 already needs the effective SL and
`A` from the live position, so it belongs *in* the reconciler (P2), not after.

| Phase | Deliverable | Touch points | Test |
|---|---|---|---|
| **P0** (truthfulness) | Stop the false "PERFECT sizing": relabel `desk_auditor`'s recomputed `A/P` comparison **`UNVERIFIED`** until a frozen intent exists (do NOT keep asserting a number we know is wrong) | `desk_auditor.py:158-159,207` | the recomputed-risk row is emitted as `UNVERIFIED`, no breach/pass asserted |
| **P1** (intent) | `SIGNAL_DECISION` + `ORDER_INTENT` + `ORDER_RESULT` writers (append-only, atomic) | `portfolio_engine.py:885-901` (intent) + :919-922 (result) + disposition branches | engine emits intent+result per send; every disposition covered; join key present |
| **P2** (reconcile, incl. open pass) | `BROKER_FILL_OPEN` reconciler from `history_deals_get`/`positions_get`, join by broker ticket; **includes the open-position over-size pass**; then wire the real `desk_auditor` fix to consume frozen `ORDER_INTENT` | new `tools/shadow_reconcile.py`, extends `desk_auditor` | fill-without-intent + intent-without-fill detected on seeded cases; over-sized OPEN position flagged now; $12k→$16k drift case → breach fires against frozen intent |
| **P3** (report) | `CLOSE_COST` + the diff/threshold report + Telegram, with the DEMO banner | `desk_auditor` report | thresholds fire at pre-registered levels; `COVERAGE INCOMPLETE` on missing history |

Guardrails throughout: report-only, single-writer per file, atomic append (tmp + `os.replace`), never
interfere with the live engine, golden master byte-identical.

---

## 11. Open questions / v2 backlog

- Wall-clock **bar-age veto** in the engine (closes the residual stale-fill hole §5.2) — engine change,
  needs its own review.
- Should `_book_fill` itself be hardened to fetch the authoritative deal on falsy fields (engine change),
  or is measuring the discrepancy in the ledger enough for v1? (v1 = measure; flag for v2 = harden.)
- Storage: CSV per record type (simple, greppable) vs SQLite (joins) — start CSV.
- Retry model: `attempt_id` per send; join by broker order/deal/position IDs, not timestamps alone.

---

## 12. Verification receipts (Codex claims, checked at `36722f0`)

All CONFIRMED (none refuted):
- `reconcile()` startup-only, no intended state — `portfolio_engine.py:308-315, 1181, 1185-1218`.
- `_book_fill` requested-value fallback — `portfolio_engine.py:1002-1004`; emit `:1020-1021`; normal book
  path `:926-929` (no deal-history lookup); ambiguous re-poll `:962-982`.
- `desk_auditor` closed-only + recomputed intended risk — `tools/desk_auditor.py:118,129,131-138,158-159,
  181,207` (docstring `:40-44`).
- Intent capturable pre-send; existing durable trading state stores only `sym|tf→bar_dt`
  `:780-797`; signal identity `portfolio_live.py:167-175`.
- pbf next-bar-open entry `:334` / timeout-close `:292-294` / END `:366-368`; live close
  `mt5_client.py:222-240`.
- No wall-clock age check — `portfolio_engine.py:284-294`, `feed.py:69-94`, `portfolio_live.py:96-107`;
  weekend-replay path real, fill guarded by `can_open()` + Monday refresh `:588-590,645-649,1193-1202`.

*Verdict: GO-with-changes for demo plumbing. Closes the C2 observability gap. Does not certify real
fills; real-capital status remains NO-GO.*
