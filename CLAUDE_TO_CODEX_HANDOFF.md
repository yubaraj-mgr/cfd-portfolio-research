# CLAUDE -> CODEX HANDOFF

Context handoff for the external ChatGPT-Codex auditor. **This file changes NO strategy or engine
code** — it is documentation only. It carries what an incoming reviewer needs that is not obvious
from a cold read of the tree.

- **SAFETY:** contains **no secrets** (no tokens, API keys, or passwords — none exist in the repo;
  real creds live only in a gitignored local `.env` and the running MT5 terminal). Everything here is
  **DEMO-only**; `ALLOW_REAL_TRADING` is and stays `False`.
- **Authoritativeness:** memory/prose can drift. **Verify every claim against source before acting.**
  Canonical truth = the code + the docs cited below + `tests/`.

---

## 0. Current state (as of this handoff)

- **Commit:** `8fff4e9` — "Engine hardening Round 4 (Codex pass-4 7.2/10): fix cross-cycle F3 hole + test honesty"
- **Branch:** `master`. Remote: `github.com/yubaraj-mgr/cfd-portfolio-research` (**PRIVATE**).
- **Live:** the MINI v5 book runs on **BlackBullMarkets-Demo, account 912225, ~$13K, 1:500**, launched by
  `start_live.bat` (auto-restart loop) -> `run_portfolio_live.py --mode demo`. Engine is **outbound-only**
  (zero listening sockets), behind home NAT. As of the last check: connected, demo-verified, flat, heartbeat OK.
- **Codex's clone** lives at `C:\Users\yubar\Documents\codex_engine_audit` (a **remoteless** local clone).
  It is refreshed by fast-forward from the main repo, NOT by `git pull`. Keep it at the same SHA as `master`.

## 1. Architecture (BINDING — do not violate)

- **Python is the brain; MT5 is only the hands.** ALL strategy/signal/risk/sizing/portfolio/analytics
  logic is in Python. MT5 only places/closes/modifies orders and reports status.
- **Live path** = `src/execution/` (MetaTrader5 pkg, our magics `990001+`). The MQL5 EAs are
  **DEPRECATED** — do not extend them; the Python live engine is the source of truth.
- **Golden master** = `pbf.main()` -> `portfolio_trades.csv` / `portfolio_equity.csv` / `portfolio_report.txt`
  (all gitignored; frozen SHA-256 in `tests/test_regression.py`). Any cost/signal change in `pbf` ->
  regenerate and re-baseline the hashes. A live-only builder not called by `main()` leaves it unchanged.
  **CLEAN-ROOM CAVEAT (verified):** the `portfolio_report.txt` hash also depends on the gitignored
  `reports/broker_specs/ic_markets_au_demo_specs.csv` (it toggles the "Realism starts to bite" block via
  `realistic_capped_equity`, pbf.py:1461). So a clean clone WITHOUT that CSV reproduces the TRADES and
  EQUITY hashes but NOT the report hash — copy that CSV in for a full 3-hash repro. See `DESK_CHARTER.md`
  section 3 ("Golden-master INPUTS").
- **Live vs backtest reconciliation is the whole point** — realized risk/lot must match intended; a
  mismatch is a bug, fixed in the Python path.
- Switching brokers = edit ONE map: `BROKER_SYMBOL_MAP` in `src/execution/live_config.py`.
- Sizing rounds to the **NEAREST** broker volume step (`src/execution/sizing.py`, `lot_by_risk`); a trade
  whose ideal lot is below broker minimum is **SKIPPED**, never floored up.

## 2. Engine hardening history (this is Codex's thread)

Four external Codex passes on the LIVE engine, each independently re-verified against source and fixed.
**All demo-safe; all fixes live-path + tests + docs only; golden master byte-identical every round.**
Full record: **`docs/ENGINE_HARDENING_BACKLOG.md`**. Re-audit brief: **`CODEX_ENGINE_AUDIT.md`**.

| Pass | Commit | Score | Verdict | What closed |
|---|---|---|---|---|
| 1 | (0395128 base) | 5.0 -> 5.5 | NO-GO | 13 findings F1-F11 (12 CONFIRMED / 1 PARTIAL / 0 refuted) |
| 2 | fd884b5 | 6.7 | NO-GO | 4 incomplete R1 fixes + dry-run peak + parity portability |
| 3 | ec02106 | 7.0 | NO-GO | F3/F6/F10 secondary paths |
| 4 | 8fff4e9 | 7.2 | NO-GO | cross-cycle F3 hole (pop stamp on reseed-persist fail) + 4 false-pass tests -> real skips |

- Suite: **235 passed** locally (golden-master regression included); engine loop 50/50.
- The F3 lesson worth carrying: a fix that shuts the OBVIOUS path can leave a rarer one. Re-probe each "done".
- **NO-GO is expected and correct** — it matches our own go-live gate. Real capital stays NO-GO pending the
  honest-ledger `RISK_SCALE` re-derivation.
- Division of labor (keep it): **Codex = independent adversary; Claude builds + researches + implements**
  in the real repo with the full parity/golden-master suite, then hands the diff back. **Codex CAN read the
  main repo's data** (golden ledgers, BlackBull + deep-data CSVs) and run `pbf.sim` / pytest; it **CANNOT
  reach the running MT5 terminal** (terminal-dependent claims = UNVERIFIED). No number is accepted without a
  receipt: **commit + command + input paths + output artifact, cross-checked against the frozen
  golden-master hashes** (running `pbf.sim` != running the full falsification gauntlet + gate calibration +
  graveyard check — research JUDGMENT still lands here). **No autonomous WRITE access to this folder** —
  Codex runs experiments in its own clone / scratch copy, never in Claude's original tree.

## 3. What the book actually IS (read before judging any strategy)

- **~3 edges, not 21 strategies. Momentum is ~95% of P&L** (and ~96% of the 2013-17 drought bleed). The
  book is **instrument-diversified, NOT edge-diversified** -> a momentum-hostile regime droughts all
  momentum modules at once. A multi-year drought is the *signature of a one-edge book*, not bad luck.
- **Live book = MINI v5** (frozen 2026-07-04): `MODULE_META` (32) minus `CUT_MODULES` = 13, minus 2
  zero-risk RV composites = **11 operational modules**. Source of truth for what's live/cut =
  `MODULE_RISK_PCT` + `CUT_MODULES` in `src/strategy/module_meta.py`.
- Fat-tailed: ~18% win rate; a few 1:7 runners carry all P&L. So filtering the loss/vol tail also kills
  the winners -> every entry filter / exit rule / loss-cluster manager tested has FAILED.
- **The only levers are CAPITAL and TOTAL (global) RISK SIZING** — not filters, exits, or per-module
  reweighting (reweighting is overfit: wins in-sample, loses OOS).

### True numbers (honest ledger — treat as the real ones)
- **Baseline 9 (2026-07-03 gate-audit re-cost):** root SumR **4,726.2R**, PF **1.39**, maxDD **-39.9%**.
- **Deep 26yr honest:** +4,263R, PF 1.18; **the 2013-17 drought is NET NEGATIVE (-136wR)**, drought DD
  -160wR, **~9.8 years max underwater**. The old optimistic %-DD anchors are FLOORS, not the truth.
- **MINI v5 deep:** ~ +4,304.4R / **-41.8% DD** (corrected).
- **Peak concurrent exposure = 82.5x equity** (capital-independent) -> requires >= 1:200 (1:500 ideal);
  1:30 is impossible and silently guts the edge. Min capital ~ $11K.
- Two honesty re-costs (2026-07-02 `docs/FABLE5_DESK_AUDIT.md`, 2026-07-03 `docs/GATE_CALIBRATION_AUDIT.md`)
  barely moved RETURN but revealed the RISK was understated (maxDD -22% -> -38.5% -> -39.9%).

## 4. Completed research + EXACT result files

Canonical distillation (read FIRST for any edge question): **`docs/PROJECT_TRADING_RESEARCH_MEMORY.md`**.
Other authoritative docs:

- `docs/GATE_CALIBRATION_AUDIT.md` — the 2026-07-03 gate recalibration (don't re-litigate the stack).
- `docs/FABLE5_DESK_AUDIT.md` — the honesty re-cost (entry-bar exit check, gap fills at open, scale-free swap).
- `docs/PARKED_EDGES_PLAYBOOK.md` — the un-park file: USTEC-IBS validated (~$32K), futures carry NOT
  validated (~$50-100K). Open when capital grows.
- `docs/STRATEGY_GRAVEYARD_CFD.md` — CFD strategy survey [F8] (cite papers, use OUR swap, REJECT its
  shorts-for-financing advice).
- `docs/PORTFOLIO_EDGE_STRUCTURE.md` — the "~3 edges, 95% momentum" classification.
- `docs/REGIME_SURVIVAL_AUDIT.md`, `docs/DROUGHT_DEFENSE_PLAN.md`, `docs/GAP_TAIL_STUDY.md`,
  `docs/CAPITAL_REQUIREMENTS.md`, `docs/BLACKBULL_PARITY_REPORT.md`, `docs/MQL5_PYTHON_PARITY.md`.
- `docs/DEPLOYMENT_RUNBOOK.md` / `docs/VPS_PYTHON_DEPLOYMENT.md` — ops.

Every kill/keep ships a script under **`research/`** (scratchpad-only kills are banned). Notable recent:
- `research/jpy_comovement/` — KEEP all 3 JPY crosses (sleeve ret/DD beats best single; N_eff ~2.1).
- `research/usdjpy_timeout/` — KEEP the 48-bar cap (pure SL/TP nearly doubles deep DD).
- `research/usdjpy_stack/` + `research/stack_cascade/` — KEEP stacking; cascade-close on first SL = NULL.
- `research/fx_value/` — FX value CLOSED (corr +0.009 vs OUR book; the -0.49 anti-corr is cross-sectional only).
- `research/gate_audit/`, `research/mini_v5/`, `research/prop_firm/`, `research/mc_forecast/`,
  `research/timeout_parity/`, `research/spread_audit/`, `research/stop_audit/`.

## 5. Rejected ideas (DO NOT re-run without a genuinely new angle)

The book has killed ~15+ edges that passed naive tests. Settled NULL/REJECTED families (each with a
kill script + memory receipt): entry filters (all), exit rules (break-even/trailing kill the runners),
loss-streak/vol/exposure caps, per-module reweighting, lower-TF/M15 gold, the gold short (real-spread),
squeeze, cross-asset MR, min-lot flooring, sweep/liquidity-sweep, NR7-short vol filter, MACD family,
ICT/FVG/OB/SMC family, S/R hunt, ORB regime-gating (catastrophic), NY-session, BTC-only, breadth
(72 configs 0 survivors), commodity carry via CFD, news events, regime-specialist/bear, martingale
(100% ruin), gold pyramiding, calendar/time filters, wide-ATR filter, regime/vol sizing on gold,
drought risk-dial (reactive), gold macro (contemporaneous not predictive), gold mean-reversion,
crude (8,500-config brute force NULL), RV drifting-beta (artifact -> parity must verify MONEY not
signals). The diversification campaign is **CLOSED** (2026-06-28): uncorrelation is easy, robust
positive-expectancy uncorrelated edges are rare; the book likely already captures most harvestable edge.

## 6. Open questions / go-live gates

1. **`RISK_SCALE` re-derivation (the real open decision).** `RISK_SCALE=1.0` predates the honest re-cost;
   the drought is net-negative at honest swap. The "accept the drought for max growth" call NEEDS the
   user's re-confirmation. This moves risk/return more than any new edge. `src/strategy/module_meta.py`.
2. **Parked diversifiers awaiting CAPITAL** (not research): USTEC-IBS is **VALIDATED** (~$32K); futures
   carry is **NOT validated** (~$50-100K) — do NOT call it validated (Codex caught this handoff error).
   `docs/PARKED_EDGES_PLAYBOOK.md` is authoritative.
3. **Engine go-live items (deferred, do NOT chase on demo):** fault-injection tests for F1/F3/F6/F10;
   feed-timestamp AGE validation (a successful-but-stale bar isn't caught yet); the irreducible timeout
   weekend-gap execution model (live fills at first tick after the final bar vs `pbf` books the bar's
   close); the allowlisted real-account path. See `docs/ENGINE_HARDENING_BACKLOG.md` "Deferred".
4. **Gold overnight receipt** — the one remaining cheap frontier thread (expected NULL at CFD spread+swap).
5. **Go-live operational gates:** broker NBP in writing; micro pilot; funding rule = small deposit ->
   test a withdrawal -> then scale (never lead with a big deposit).
6. **"Broad portable parity" is WONTFIX by design:** golden-master/structure/WTI datasets are gitignored
   and must not be committed, so full parity is a LOCAL pre-push gate, not a clean-clone one.
7. **Cost-coverage fail-closed (Codex, VERIFIED).** `cost_in_r` uses `SPREAD_PRICE.get(symbol, 0.0)` and
   `COMMISSION_PER_LOT.get(symbol, 0.0)` (`portfolio_backtest_full.py:386`) — a symbol missing from the map
   trades FREE silently (the exact footgun that hid WTI/gold costs). All 10 CURRENT book instruments are
   covered (no live hole today), but add a TEST asserting every active symbol has explicit spread + swap +
   contract specs. Test-only -> golden master unaffected. Good catch; queue for a test-only round.
8. **Automated no-lookahead assertion (Codex, VERIFIED).** `docs/PROJECT_HANDOVER.md:632` still has the
   lookahead-bias test UNCHECKED. Codex's future-candle mutation test (compute signals through T, append
   fabricated future candles, assert every signal/stop/trade through T stays bit-identical) proves causality
   mechanically vs `.shift()` inspection. Test-only -> golden master unaffected. Good catch; queue it.

## 7. Things I remember that are NOT (or only thinly) in the repo

- **Security / network posture (verified 2026-08-01, not in any repo doc):** engine opens ZERO listening
  sockets (outbound-only: Telegram/FRED over HTTPS + local MT5 IPC); machine is `192.168.1.102` behind
  home NAT (no public IP); Windows Firewall ON all profiles; RDP disabled + not listening; repo PRIVATE,
  0 forks, sole collaborator; real `.env` NEVER committed to history (only `.env.example` placeholder);
  no broker password in code (`mt5_client.connect()` attaches to the running terminal). Money blast
  radius = ZERO (demo-only). Only residuals = router port-forwards (user hygiene) + GitHub 2FA.
- **The user's real strategy-leak concern is CROWDING, not hacking.** Honest take on record: the book is
  ~95% momentum = the most-published anomaly in finance, public for 30+ years and still works; the moat is
  surviving the ~18% win-rate / ~9.8-yr-underwater drought, NOT secrecy. A leaked strategy would not kill
  the edge; only a structural momentum-regime change would.
- **Academic-paper program was assessed as LOW ROI (2026-08-02).** We already ran a large adversarial
  frontier sweep (frontier THIN — exact agent count is fuzzy in my notes and may conflate the frontier
  review with a separate FX-value run; do NOT cite a precise number) + an ~8,500-config diversification
  brute force (no new diversifier). The
  three walls papers can't relax: ~15 tradeable CFD instruments (most anomalies are equity cross-sectional),
  retail CFD costs, and a one-edge book (new winners tend to be momentum costumes). If a paper is read: ONE
  at a time, pre-register the economic mechanism, haircut Sharpe 26-58%, and the decisive gate is
  correlation + same-day overlap vs OUR time-series book (where FX value died).
- **Codex-clone sync gotcha:** earlier passes graded STALE code because the clone is remoteless and was not
  fast-forwarded. Always confirm the clone's `git log -1` matches `master` before auditing.

## 8. How to work in this repo (for the incoming reviewer)

- Shell is Windows/PowerShell: prefix Python with `PYTHONUTF8=1 PYTHONIOENCODING=utf-8`; ASCII-only in
  `print()` (cp1252 console crashes on non-ASCII; use `->`, no arrows/emoji/Greek).
- Hooks: pre-commit = fast tests (~1s); pre-push = full suite (~10-25 min, parity + golden-master). Don't
  skip hooks — fix the cause.
- Live engine restart: `start_live.bat` owns an auto-restart loop; KILL the python subtree and let the bat
  reclaim (~20s). Never launch a 2nd instance (there is a `Global\` single-instance mutex).
- `MEMORY.md` + the memory files are the fast index of every settled decision — grep them before proposing
  anything; re-testing a settled null is the most common way to waste a session.
- **Verify before asserting.** This file is a map, not the territory. The code and `tests/` win.
