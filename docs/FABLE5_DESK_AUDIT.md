# External Adversarial Desk Audit

**Date:** 2026-07-02 · **Auditor:** independent adversarial review (Fable 5) · **Scope:** research integrity, live engine, risk, operations, tests, go-live plan.
**Method:** full read of CLAUDE.md + memory system (36 files) + docs + live-path code; targeted falsification runs on the 26-year Dukascopy ledger (26,173 trades) and live BlackBull terminal specs. Every CONFIRMED finding below was verified by code-reading or computation this session; SUSPECTED items say what would confirm them.

---

## 1. EXECUTIVE VERDICT

**Not ready for real money today — but the gap is closable, and it is NOT because the edge is fake.** Three independent, *confirmed* execution-cost channels are missing from the golden master (entry-bar stop hits, gap-through-stop fills, swap), which together overstate the book's historical P&L by roughly **15–30% (conservative bracket)** and understate drawdown; every capital/risk decision to date was made on those optimistic numbers. Separately, the portfolio's **peak 82.5× concurrent exposure turns a ~1.2% adverse gap into −100% of equity** — a tail that has never been simulated and that stops do not protect against. And operationally, the engine has **died silently at least twice** (observed again today: ~3.5 hours dark with 6 open positions), a **zombie EA traded unnoticed**, and there is no watchdog. Minimum bar before a real deposit: re-cost the golden master with the three missing costs, price or cap the gap tail, verify BlackBull negative-balance protection in writing, install a process watchdog + rogue-position alarm, and run a micro-capital live pilot to measure real fill quality. The falsification culture here is genuinely institutional-grade; the blind spot is that it was aimed at *signals* while the un-audited risk lived in *fills, weekends, and uptime*.

---

## 2. SCORECARD

| Area | Grade | One line |
|---|---|---|
| A. Research integrity | **C+** | Discipline is excellent; the sim itself leaks ~15–30% of P&L through three unmodeled cost channels, and the hashes froze the leak. |
| B. Live engine correctness | **B−** | Clean architecture, verified sizing; but the bar-gate design provably diverges from the backtest (BTC weekends) and magics are order-fragile. |
| C. Risk | **C** | Per-trade risk verified to ±2% live (rare); portfolio tail (gap × 82.5× stacking, NBP status) entirely unpriced. |
| D. Operational resilience | **D** | Silent engine deaths observed, zombie EA traded, no supervisor/watchdog/dead-man alert, one machine, one human. |
| E. Test suite honesty | **B−** | 120 tests genuinely protect parity/reproducibility; almost nothing protects live-loop behavior, and the golden-master hashes certify an optimistic sim. |
| F. The go-live plan | **C+** | Right instincts (withdrawal test, staged capital); measures execution quality with demo fills, which is measuring the wrong thing. |
| G. Meta | **B** | The memory/falsification system is the desk's best asset; its coverage boundary (signals, not execution/ops) was invisible from inside. |

---

## 3. FINDINGS (ranked)

### CRITICAL-1 — The sim never exit-checks the ENTRY bar → ~14% of book P&L is phantom. **CONFIRMED**
- **Where:** `portfolio_backtest_full.py::sim()` — positions are appended *after* the manage-exits loop for bar *i*; the first SL/TP check happens on bar *i+1*. A stop hit inside the entry hour is invisible.
- **Evidence (26-yr ledger, all deployed modules):** **2,684 trades (10.3%) touched their SL within the entry bar.** Under the sim's *own* SL-first convention those become −1R: net impact **−1,010R on a +7,259R book (−13.9%)**. Gold modules alone: 981 touches, −478R of gold's +4,801R.
- **Honesty bound:** SL-first is the worst case (intrabar order unknowable on H1); the true bias lies between ~0 and −1,010R. But the sim *claims* SL-first as its both-hit convention, so internal consistency demands counting it. M1 data would resolve it exactly.
- **$ meaning:** every headline number (return %, avgR, win rate, module rankings) is inflated; tight-stop modules most.
- **Fix:** exit-check new positions against the entry bar's H/L in `sim()` (SL-first), regenerate, re-baseline hashes, re-rank modules. ~1 day incl. re-validation.

### CRITICAL-2 — SL fills at the stop price even when the bar GAPPED past it → −1,199R unmodeled. **CONFIRMED**
- **Where:** same `sim()` — `exit_px = p["sl"]` unconditionally.
- **Evidence:** **1,608 of 19,501 SL exits opened beyond the stop.** Real fills at the open cost an extra **−1,199R (−16.5% of book)**. Worst single trade: **−22.4R extra** (booked as −1R; reality ≈ −23R — at 1% risk that is −23% of equity in ONE trade). USTEC −519R, XAUUSD −422R, US500 −159R lead.
- **Note:** the LEAN review ran a stop-slippage *stress scenario* (desk partially aware), but the base ledger, the golden master, the DD numbers, and the risk map all exclude it. Overlaps partially with CRITICAL-1 (small); bracket the combined bias at **−15% to −30% of book P&L**.
- **Fix:** in `sim()`, fill SL at `min(open, sl)` for longs / `max(open, sl)` for shorts on the exit bar. Cheap, purely mechanical, unambiguous. Re-baseline. ~half day.

### CRITICAL-3 — A ~1.2% adverse gap at peak stacking = −100% of equity. Never simulated. **CONFIRMED (arithmetic)**
- **Basis:** desk's own number: peak concurrent exposure **82.5× equity** (capital-independent; `compute_margin.py`). 100/82.5 = **1.21%**. A uniform 1.21% adverse move *through the stops* (weekend gap, flash event, broker halt) at peak stacking is a wipe; 2% is a wipe plus potential negative balance. Stops do not protect against gaps — CRITICAL-2 proves gaps through stops are routine (1,608 occurrences), just usually small. CHF-2015 / COVID-open events are the tail.
- **Aggravator:** overlap stacking means the peaks are *correlated momentum* positions that reverse together (the desk's own overlap-is-leverage memory says exactly this).
- **Unverified dependency:** whether BlackBull provides **negative balance protection** to the user's account class. Nobody has checked. In Dubai via an offshore entity this is not automatic.
- **Fix:** (a) get NBP status in writing; (b) simulate historical worst weekend/overnight gaps against the actual concurrent-position timeline from the ledger — distribution of exposure at gap moments, not just the single 82.5× peak; (c) decide on a catastrophe-only notional cap. NOTE: exposure caps were REJECTED as *alpha filters* (they lose to uniform downsizing on expectancy) — this is a **different question**: insurance against ruin, priced explicitly. Quantify what a hard 30–40× cap costs in return vs what it buys in gap-ruin protection, then make an eyes-open call. 1–2 days.

### CRITICAL-4 — No process supervision; the engine dies silently with positions open. **CONFIRMED (observed twice)**
- **Evidence:** today the engine was down ~07:33→11:00 (killed with the prior session) with **6 open positions unmanaged** — no timeout management, no close detection, no alerts, and nobody knew. The "engine online" ping exists; there is **no "engine OFFLINE" signal** (a dead process can't send one).
- **$ meaning:** an unmanaged fat-tail book through a news event; also missed entries (permanent — the engine never backfills).
- **Fix:** external watchdog (Windows Scheduled Task, every 5 min): check engine PID + a heartbeat file the engine touches each poll; on failure → Telegram alert + auto-restart. Also: auto-start on boot. Hours of work; removes the single biggest operational risk. (The engine writing a heartbeat file is a 3-line change.)

### HIGH-1 — The live engine can NEVER take BTC weekend entries; backtest takes 19% of them there. **CONFIRMED**
- **Where:** `portfolio_engine.py::run()` — new-bar detection is `latest_closed_h1("EURUSD.a")`; `evaluate_and_act()` and `sleeves.run()` execute only on a new EURUSD H1 close. FX is closed Sat/Sun → **no evaluation happens at all on weekends**.
- **Evidence:** ledger: **36 of 190 BTC trades (19%) enter on Sat/Sun**, worth +20R of BTC's +80R. BTC_H4PDH2_Short is the book's **largest single allocation (2.0%)** and cannot fire on weekends live.
- **Also:** single-symbol gate = single point of failure — if the EURUSD feed stalls, the entire engine stops evaluating every symbol, silently (heartbeat still logs).
- **Fix:** gate per symbol-group (add BTCUSD.a closes as a second trigger), or evaluate on any new bar across a small gate set. Add a test. ~half day.

### HIGH-2 — Swap is not modeled; at today's rates it eats ~28–34% of gold-long P&L. **CONFIRMED (forward-looking)**
- **Where:** `apply_costs()` = spread/commission only; no swap anywhere in pbf (grep-verified). Live BlackBull: XAUUSD `swap_long = −74.95`/lot/night (read from the terminal today) ≈ 1.85bp of notional/night, ×1.4 for triple-Wednesday.
- **Evidence (scale-free re-computation):** 53% of gold longs hold overnight; winners average **12 days** held. At today's rate the drag is **0.17R per gold-long trade ≈ 34% of gold-long P&L all-history, 28% on the 2018+ era** (~0.5R per 9R winner). Caveat: in ZIRP years the true historical drag was smaller — but *forward* expectancy at current rates is what the next dollar of capital buys. The book's #1 earner pays unmodeled carry; the carry sleeve harvests ~0.06%-sized swap while the gold sleeve pays multiples of it.
- **Fix:** add per-symbol per-night swap to `apply_costs()` (from broker specs, held-nights from entry/exit), re-baseline, re-check gold's RR-target optimality under carry (long holds may no longer be free). ~1 day. Also check WTI/index short swap signs (unverified — `swap_mode` interpretation needs one careful test against a real overnight statement).

### HIGH-3 — Magic numbers are derived from dict insertion order; nothing pins them. **CONFIRMED**
- **Where:** `module_meta.py`: `MODULES = list(MODULE_META)`; `MODULE_MAGIC = {m: 990000+i+1}`. Insert/reorder one entry mid-dict → every later module's magic shifts → on the next engine start, **live open positions are attributed to the wrong modules** (wrong timeouts, wrong sleeve handling, wrong alerts). No test asserts a single concrete magic value (grep-verified).
- **Fix:** freeze an explicit `{module: magic}` map + a regression test asserting every current value. 1 hour. Do this before the next module is ever added.

### HIGH-4 — Zombie EA traded while the engine was down; reconcile ignores foreign magics. **CONFIRMED (observed)**
- **Evidence:** BTCUSD SELL 0.28, magic 26062033 (deprecated `BTC_H1_D1_Stacked_Portfolio_EA`), opened 02:00 today — outside the Python risk framework, no alert, discovered only by manual audit. `reconcile()` filters to `OUR_MAGICS` and is blind to everything else.
- **Fix:** (a) remove ALL strategy EAs from the terminal (user action); (b) reconcile alarm: Telegram on any open position whose magic ∉ OUR_MAGICS (designed this session, not yet implemented). <1 hour.

### MEDIUM-1 — Carry's regime gate depends on an unscheduled script; failure mode is a silent sleeve death. **CONFIRMED (no task found)**
- `crude_stress.flag` is written by `research/diversifier/crude_stress_flag.py` — intended as a scheduled task; **no matching Task Scheduler entry exists** (flag was fresh today, writer unknown — possibly manual). If it stops: after 7 days carry flattens (correct fail-safe) and stays off, **log-only, no Telegram**. Also: the calm branch only OPENS listed pairs — the de-listed NZDJPY/CADJPY positions from before today's fix remain open until a stress event (confirmed live).
- **Fix:** register the scheduled task; add a one-time Telegram warning on stale/missing flag; close the two stale positions. ~1 hour.

### MEDIUM-2 — The Stage-1 plan measures execution quality with demo fills. **CONFIRMED (by design)**
- "Bank ≥30 live RV trades on demo" validates signals and plumbing, **not fills**: demo executes at touch with no rejects, no partial fills, no real slippage, no rollover-hour spread blowouts. The 99.5% RV cost-retention figure uses *quoted* spreads. The first real capital will discover real fill quality — currently planned as a surprise.
- **Fix:** insert a micro-capital live pilot (broker minimum deposit, min lots, 2–4 weeks) between demo and the $22K deposit; compare realized slippage/spread/swap vs model per symbol. This also executes the desk's own funding rule (small deposit → test withdrawal → scale) with a measurement purpose attached.

### MEDIUM-3 — Test suite protects the wrong layer for going live. **CONFIRMED (coverage read)**
- What's covered (well): golden-master reproducibility, EA/template parity, sleeve decision-logic parity, risk-map consistency, SL/TP alert logic. What has ZERO tests: the engine loop (bar gating, weekend behavior, restart semantics), feed staleness handling, magic stability, `lot_by_risk` edge cases (vol_max clamp; nearest-rounding over-risk of up to +33% just above min lot — accepted behavior but untested), watchdog/heartbeat (doesn't exist), rogue-magic detection (doesn't exist). And the hash tests **certify the optimistic sim** — they guarantee the same wrong numbers reproduce.
- **Fix:** add an engine-loop test harness with a fake clock/feed (weekend scenario, stalled-feed scenario, restart-with-open-positions scenario). ~1–2 days, highest-value testing money on the board.

### LOW — assorted, confirmed
- `_check_drawdown` peak resets on every restart → DD-band alerts under-report after restarts.
- Missed entries during downtime are never backfilled (acceptable, but be aware every restart costs entries).
- `VPS_Migration_Package/_deployed_backup_20260629/` is untracked with unknown contents — verify no `.env`/tokens inside before it ever gets committed.
- Nearest-step rounding over-risks up to +33% on trades just above min lot (bounded, re-baselined in backtest — accepted; documenting so it stays a decision, not an accident).

---

## 4. THE BLIND-SPOT LIST (questions the desk has never asked itself)

1. What happens to the account if gold gaps 2% against a 15-deep stacked position over a weekend — and does BlackBull chase you for the negative balance?
2. What were the REAL fills at 22:00–01:00 rollover (spread ×5–10) — how many of your stops live in that window?
3. Who restarts the engine at 3am when you're asleep — and how would you even know it died?
4. If `MODULE_META` gains one entry in the wrong position, which live positions get silently re-labeled?
5. How much of your broker's demo behavior is marketing? (Demo servers are not the live LP bridge.)
6. What is your maximum tolerable *broker* loss — how much equity ever sits at BlackBull vs swept out? (Counterparty risk is a position too.)
7. Are the drought numbers (−56%) still survivable after a −15–30% P&L haircut and correspondingly deeper DD — is the real drought −70%+ and does the "accept it for max growth" decision survive that number?
8. At today's interest rates, is gold's 12-day-hold RR-9 target still optimal net of 0.5R swap — or does the optimal target/hold change?
9. What's the regulatory/tax exposure of trading CFDs through this broker from Dubai — has anyone qualified actually been asked?
10. If Telegram/your phone is the only monitoring channel, what happens during the 8 hours it's on do-not-disturb?

---

## 5. TOP 10 ACTIONS (by risk reduced ÷ effort)

1. **Watchdog + dead-man heartbeat** (external task checks engine heartbeat file, Telegram + restart on failure) — *hours*.
2. **Rogue-magic reconcile alarm** (alert on any non-OUR_MAGICS open position) — *<1h*.
3. **Pin magic numbers explicitly + regression test** — *1h*.
4. **Fix `sim()`: entry-bar exit check + gap-aware SL fills; regenerate golden master; republish honest headline numbers** — *1–2 days*. Every decision downstream of this gets cleaner.
5. **Add swap to `apply_costs()`; re-check gold target/hold optimality** — *1 day*.
6. **Gap-tail study: exposure distribution at historical gap moments; price a catastrophe-only notional cap; verify NBP in writing** — *1–2 days*.
7. **Per-symbol bar gating (BTC weekends) + engine-loop tests (weekend/stall/restart)** — *1–2 days*.
8. **Schedule the stress-flag writer + stale-flag alert; close stale carry positions; remove all EAs from the terminal** — *1h + user terminal action*.
9. **Micro-capital live pilot before the $22K deposit; measure realized vs modeled costs per symbol** — *2–4 weeks elapsed, little work*.
10. **Broker-equity sweep policy (cap cash at broker; scheduled withdrawals)** — *decision + 30 min*.

---

## 6. WHAT THE DESK DOES WELL (verified)

- **The memory/falsification system is real and rare.** 36 settled conclusions with evidence, a do-not-retest pile that actually prevents re-litigation, and a culture of killing its own ideas (pullback entry, reverse-signal, 6-regime hunt — all correctly nulled). Most retail desks never build this; most funds fake it.
- **Architecture discipline held under pressure.** One source of truth, live signals generated by the *same* code as the backtest, broker portability through one map — and it survived a real broker migration.
- **Per-trade risk is verified to the dollar live** (EURUSD 0.98×, WTI 1.01× of intended — checked against the terminal this session). The desk has caught two real sizing bugs by reconciliation; that habit is the reason this audit found process gaps rather than sizing disasters.
- **The deep-history instinct was right.** Buying 26 years of second-source data and discovering the 2013-17 drought before real money did is exactly the falsify-first mandate working.
- **The funding rule (small → withdrawal test → scale) is correct** — this audit only adds a measurement purpose to it.

*The gap between this desk and "fund-ready" is not intelligence or discipline — it is that the falsification machine was pointed at signals. Point the same machine at fills, weekends, and uptime, and the grades above move fast.*

---
*Repro: scratch analyses in the session scratchpad (`audit_quant.py` — entry-bar/gap/weekend/swap quantifications on `research/dukascopy/output/portfolio_trades.csv` + H1 data). No repo files modified except this report. Live account read-only; engine untouched (PID 18460 still running).*
