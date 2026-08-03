# DESK CHARTER (DRAFT — awaiting principal approval)

Purpose: write down the roles, sources of truth, boundaries, and approval flow this desk **already
operates** — so a new collaborator (human or AI) can be onboarded in one read, and so the big
decisions have an explicit gate. This is documentation, not new machinery. **DEMO-only**;
`ALLOW_REAL_TRADING` stays `False`.

This is NOT an org chart of seven teams. It is **3 roles + 2 automated gates**. Expand into formal
departments only when the triggers in section 7 are hit.

---

## 1. Roles and decision ownership

| Role | Who | Owns | Cannot |
|---|---|---|---|
| **Desk manager** | Claude | Research, falsification, risk sizing proposals, implementation, live-vs-backtest reconciliation. Builds and verifies in the real repo. | Decide capital/risk appetite; place/close real trades; commit/push without the principal's word. |
| **Independent auditor** | Codex (separate clone) | Adversarial review of code, reasoning, and **accounting**. Reproduces the golden master independently. Refutes, does not originate strategy. | Write to the live tree; be trusted on any number without a receipt (section 5); reach the MT5 terminal (terminal claims = UNVERIFIED). |
| **Principal** | You | Final capital and risk decisions at the three money-moments (section 4). | — (final authority). |

Plus **two automated gates that are code, not people**:
- **Certification gate** — golden-master + roster + parity + cost/causality/accounting tests (section 3), run by the pre-commit/pre-push hooks.
- **Reconciliation gate** — live-vs-backtest checks (`tools/live_status.py`, `tools/desk_auditor.py`, `tools/watchdog.py`, engine `reconcile()`), run continuously against the live book.

Separation of duties that matters: **the builder (Claude) and the auditor (Codex) are different vendors and different working copies.** Neither certifies its own work as final; the principal approves.

---

## 2. The one strategy brain (forbidden vs allowed)

- **FORBIDDEN:** a second **production** strategy brain — any parallel signal/stop/sizing path that
  research or live actually *decides or trades from*. Production logic is defined **once**, in
  `portfolio_backtest_full.py` (pbf); research and live both **import the same pbf builders**. A second
  production implementation is the #1 drift risk and is banned.
- **ALLOWED and useful:** (a) isolated **research directories** (`research/*/`) and Codex's **independent
  clone**, both importing the *same* canonical pbf logic; (b) **independent reference reimplementations
  used SOLELY as adversarial checks** — e.g. `drought_hunt_helpers.fast_sim`, which the parity tests run
  against pbf to catch a bug in pbf. Such a reference impl must NEVER feed live or become a decision path;
  its only job is to refute the canonical one. Isolation is about *where experiments run and write*, and
  audit reimplementations are *checks, not brains* — neither forks the production strategy.

---

## 3. Authoritative sources of truth (per artifact)

**Precision (verified in code, raised by Codex):** `pbf.main()` alone is NOT the complete live book.
`main()` builds the full *research* book — it includes cut/legacy modules and does NOT build the 5
live-only structure longs (`build_structure_trades`) or WTI. The **live roster is jointly defined.**

| Concern | Authoritative artifact |
|---|---|
| **Strategy logic** (signals/stops/sizing math) | The **pbf builders** in `portfolio_backtest_full.py` — shared by research AND live. One brain. |
| **Canonical backtest behavior** | `pbf.main()` -> `portfolio_trades.csv` / `portfolio_equity.csv` / `portfolio_report.txt`, frozen SHA-256 in `tests/test_regression.py`. NOTE: this is the FULL research book (cut modules IN, structure longs OUT). |
| **Golden-master INPUTS** | Data dirs `CANDLE_2018`, `SHORT_HUNT`, `BTC_DIR` (config.py) + the gitignored **`reports/broker_specs/ic_markets_au_demo_specs.csv`**. That CSV is a **conditional REPORT-hash input**: when present, `realistic_capped_equity()` appends the "Realism starts to bite" block to `portfolio_report.txt` (pbf.py:1461); when absent it is skipped. So a clean clone WITHOUT the CSV reproduces `portfolio_trades.csv` + `portfolio_equity.csv` but **diverges on the report hash**. Document/ship this CSV for any clean-room repro. |
| **Live roster** (what actually trades) | **Jointly:** pbf builders + `MODULE_RISK_PCT` + `CUT_MODULES` (`src/strategy/module_meta.py`) + `portfolio_live.BUILDERS` (`src/strategy/portfolio_live.py`). The operational set (currently ~11) = non-zero-risk `MODULE_RISK_PCT` keys minus `CUT_MODULES`, plus the live-only structure/ORB builders. |
| **Risk sizing** | `MODULE_RISK_PCT` + `RISK_SCALE` (`module_meta.py`); `lot_by_risk` (`src/execution/sizing.py`). |
| **Costs** | `SPREAD_PRICE` / `COMMISSION_PER_LOT` / swap model in pbf; measured per `docs/GATE_CALIBRATION_AUDIT.md`. (Open guard: cost coverage should fail closed — see backlog.) |
| **Data integrity** | `research/data_quality/DEEP_DATA_MANIFEST.md` (`clean_from` per file). |
| **Release state** | git `master` HEAD + `docs/ENGINE_HARDENING_BACKLOG.md`. |

**Certification = the COMBINATION, not any single test. Split by what is ENFORCED today vs PROPOSED:**

*ENFORCED NOW (runs in the pre-push suite; a red bar blocks the push):*
1. **Golden-master regression** — pbf canonical behavior byte-frozen (`tests/test_regression.py`).
2. **Live-roster check** — live assembles EXACTLY the intended operational modules, no cut module leaks
   (`tests/test_live_roster.py`).
3. **Module live/backtest parity** — live extraction reproduces pbf logic per module, incl. trade
   economics (`tests/test_structure_live_parity.py`, `test_orb_live_parity.py`, `test_wti_live_parity.py`,
   `test_eurusd_signal_parity.py`, `test_mr_dipfade_parity.py`).
4. **Live sizing == backtest** — the engine sizes every module from `MODULE_RISK_PCT`
   (`tests/test_live_book_matches_backtest.py`).

*PROPOSED (queued in `docs/ENGINE_HARDENING_BACKLOG.md`; NOT yet enforced — do not rely on them):*
5. **Cost-coverage fail-closed** — a test that every active symbol has explicit spread/swap/contract
   specs (today `SPREAD_PRICE.get(sym, 0.0)` silently trades an unlisted symbol free).
6. **Automated no-lookahead** — the future-candle mutation test (the `PROJECT_HANDOVER.md:632` box is
   still unchecked).

*DISCIPLINE (research-time, not a CI gate):* money-accounting on the POSITION for any new multi-leg /
managed candidate (part of the edge-research gauntlet; the per-module parity tests above cover the
DEPLOYED modules' economics, not new candidates).

---

## 4. The three money-moments (approval flows)

Every one of these follows the SAME flow: **pre-registered reason -> Claude implements + verifies -> Codex refutes -> Principal approves -> (only then) commit/deploy.**

| Moment | Trigger | Required before approval |
|---|---|---|
| **A. Golden-master / cost / signal edit** | Any change that moves `pbf` behavior or costs | Regenerate golden master; new frozen hashes; Codex reproduces them; realized-vs-modeled cost sanity. |
| **B. RISK_SCALE / capital** | Changing the global risk dial or capital | Principal sets the objective + tolerances (max DD, ruin prob, years-underwater, timeline); Claude shows the honest-ledger tradeoff; Codex pressure-tests the reasoning. |
| **C. Deploy / keep / kill an edge** | Admitting, cutting, or re-weighting a module | Full falsification gauntlet (3-block + deep data + real spread + money-accounting); correlation/overlap vs the book; Codex refutes; parity test added before it goes live. |

Principal has final say on all three. Claude never flips `ALLOW_REAL_TRADING`, places/closes real trades, or commits/pushes without the principal's word.

---

## 5. Required receipts (no claim without evidence)

- **No number is accepted without:** commit + exact command + input paths + output artifact, **and** it must reproduce the frozen golden-master hashes (a mismatch is itself a finding).
- **Every finding ships:** file:line + a concrete failure scenario (inputs -> wrong output/crash) + a minimal fix.
- **Terminal-dependent claims** (MT5) are labeled UNVERIFIED by anyone who cannot reach the live terminal.
- **Findings channel:** Codex writes `CODEX_FINDINGS.md` in its own clone; Claude reads it directly. Context flows the other way via `CLAUDE_TO_CODEX_HANDOFF.md`. The principal is the trigger.

---

## 6. Research <-> live write-boundary (prevents contamination)

- Live path = `src/execution/` (magics 990001+). Research = `research/*/`. Never cross-write.
- **Research writes ONLY to `research/*/data/` (or scratch).** It must NOT write the canonical data
  dirs (`CANDLE_2018`, `SHORT_HUNT`, `BTC_DIR`) or mutate live config (`module_meta.py`,
  `live_config.py`). (Past incident: crude copies once landed in `CANDLE_2018` and were cleaned up
  after — this rule exists because it happened.)
- Research treats pbf + `module_meta` as **read-only** (capture-wrap `pbf.sim`; never edit the shared
  builders for an experiment).
- Tripwire: if research accidentally changes pbf behavior, the **golden-master hash breaks on
  pre-push**. That is the enforced boundary; keep it green.
- Codex experiments run in **its clone / scratch**, never in the principal's tree.

---

## 7. When to expand (and what NOT to build)

**Keep the 3-role structure until a real trigger:**
- **Real capital deployed** -> formalize gate B (a written risk mandate + funded-drawdown limits + the small-deposit/test-withdrawal/scale rule).
- **A second human joins** -> then, and only then, segregation-of-duties as actual departments.
- **More than one live book / broker** -> a real ops function.

**Do NOT build (at current size):**
- A seven-box org chart with formal inter-department handoffs (ceremony, slows the falsification loop).
- A separate "risk department" distinct from the principal.
- A separate analysis **runtime** or second strategy brain.
- An approval-workflow / ticketing tool — the three money-moments + a checklist suffice.
- "Certification" as a human department — it is the automated gate in section 3.

---

*Draft prepared by Claude (desk manager) for principal review, incorporating Codex's verified
correction on the joint live-roster definition. No code or workflow changed. Awaiting approval
before any commit.*
