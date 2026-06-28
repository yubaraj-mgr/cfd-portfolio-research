# Portfolio Fix Plan — Acting on the Dukascopy Deep-History Findings

**Date:** 2026-06-28
**Trigger:** the 26-year Dukascopy backtest (`research/dukascopy/DUKASCOPY_INSTITUTIONAL_REPORT.pdf`)
surfaced four issues in the live book. This plan validates each, then fixes only what survives validation.
**Owner:** research first (isolated). **No live change until a finding is confirmed real and a fix is gated.**

## The four findings
1. **GBPJPY_Long fails the 26-year test** — PF 0.98, −14R, win 13%, R² 0.06 over 2000–2026.
2. **Gold concentration** — XAUUSD ≈ **66%** of lifetime R; `XAUUSD_EMA20_Reclaim` alone 52%.
3. **Regime/drought tail** — 2013–2017 drought (PF 0.90, −427R) + a **~7.8-yr / −594R** underwater stretch.
4. **Session-module misalignment** — ORB (16–17h) and JPY (Asia/NY hours) modules may be tested at the
   WRONG hours on Dukascopy if its server clock ≠ IC Markets.

## ⚠️ The framing that drives everything: validate before you cut
Findings #1 and #4 are **entangled**. GBPJPY_Long is gated to **Asia hours (0–7)**. If Dukascopy's server
time is offset by N hours, GBPJPY_Long (and ORB, and the JPY NY-hour modules) were run at the *wrong* times
→ their "failures" may be **timing artifacts, not edge failures.** **We do not touch a live module on the
strength of a possibly-miscalibrated test.** Phase A rules out the artifact; only confirmed findings reach
Phase B. Backdrop reassurance: the *non-session* core reproduces cleanly (modern era PF 1.51 vs IC 1.55),
so this is **refinement + risk calibration, not a rebuild.**

---

## Phase A — VALIDATE (rule out artifacts; research only, no live change)

### A1. Pin down the Dukascopy↔IC server-time offset  ✅ DONE 2026-06-28 — OFFSET = 0h
- Cross-matched EURUSD H1 close on both feeds across candidate ±6h shifts, full-2021 + winter + summer.
- **Result: 0-hour offset, razor-sharp** (MAE 0.00005 at 0h vs 0.0006 at ±1h), **identical in winter AND
  summer** → same UTC+2/+3 server clock, same DST handling. The session-time caveat is **REFUTED.**
- **Consequences:** (a) the entire Dukascopy backtest — INCLUDING ORB/JPY/GBPJPY session modules — was
  correctly timed → the whole 26-yr validation stands clean (strengthens the institutional report; caveat
  §10.1 can be downgraded). (b) **Finding #1 (GBPJPY_Long fails) is CONFIRMED REAL, not a timing artifact.**

### A2. Re-test SESSION modules with corrected hours — ❌ NOT NEEDED (offset = 0)
- No correction required; the Dukascopy session-module results are already correctly timed.
- (Minor residual: the offset is confirmed for 2018→ where IC overlap exists; the deep years assume the same
  Dukascopy server convention — standard MT5 UTC+2/+3, reasonable.)

### A3. Independent IC-Markets cross-check on GBPJPY_Long  ✅ DONE — IT PASSES (KEEP)
- 3-block on IC Markets: **train +0.226 / test +0.667 / fwd +1.087, SURVIVOR=True, PF 1.65, PSR 1.0**,
  per-year almost all positive (2024 +44R, 2025 +71R). **GBPJPY_Long is a strong, genuine edge on the feed
  we actually trade.**
- It passes IC but fails the Dukascopy 26-yr deep history → the deep "failure" is **regime** (GBPJPY's
  2000–2017 down-cycles: 2008 GBP crash, 2016 Brexit) hitting a **long-only** continuation edge, NOT a
  broken module. **Verdict: KEEP** (note: fair-weather long, needs a GBPJPY uptrend). The "validate before
  amputate" rule just saved a PF-1.65 module.

### A4. NON-session findings  ✅ DONE
- **A4a — gold dependency:** gold = **48.7%** of the live IC book's SumR. WITHOUT gold the book is still
  profitable (**PF 1.42**) but drawdown gets **WORSE: −30.2% → −38.1%.** So gold is not a fragile liability —
  it is simultaneously the return engine AND a **drawdown reducer.** Removing it would hurt, not help.
- **A4b — gold in the 2013 crash:** `XAUUSD_EMA20_Reclaim` is a D1-trend-gated LONG → in the 2013 gold
  crash it **took ZERO trades** (trend filter off) and bled only modestly in the choppy 2012/2014–15
  aftermath (block −55R). It goes **dormant**, it does not blow up. The gold tail is "trendless years," not
  "catastrophic crash."
- **A4c — drought in account %:** the 2012–2016 drought equity drawdown is **−81% (compounding)** / the
  honest **−594R** R-space, vs the IC 2018→ window's −30.2%. **Current sizing is calibrated to a favorable
  window and under-estimates the realistic worst case by a wide margin.**

**Phase A conclusion (the picture flipped):** GBPJPY is fine (keep), gold is a high-quality DD-reducer (keep,
just be aware ~half the edge rides on gold momentum). **The one real, validated problem is #3 — risk is
sized to the good times.** Phase B narrows accordingly.

---

## Phase B — FIX (only confirmed findings; each via the proper live pipeline)

### B1. GBPJPY_Long — drop / shrink / keep (decision from A2+A3)
- **If confirmed no-edge:** remove `gbpjpy_long()` from `portfolio_backtest_full.main()`, drop from
  `module_meta`, disable GBPJPY-long in the `JPY_ThreePair` EA (mirror the already-done GBPJPY-short
  disable), **re-baseline the golden master**, re-verify parity, user re-migrates the VPS.
- **If it only fails the deep-past regime (works 2018→):** keep but **shrink its risk %** (it's a thin
  regime-dependent long) and document the regime dependency. **If artifact:** no action, log the lesson.

### B2. Gold concentration — manage, don't nerf (the edge is real)
- **Do NOT cut gold** — it's the highest-edge instrument; throwing it away is the wrong fix.
- Instead: verify the **DD-weighted risk allocator** (`src/risk/allocator.py`) sizes gold so a gold-specific
  drawdown (from the A4 stress) can't sink the account; cap gold's share of total open risk if needed.
- Outcome: an explicit, sized, monitored gold dependency — not a hidden one.

### B3. Drought / tail — RISK CALIBRATION  ✅ ANALYSED 2026-06-28 (`research/dukascopy/phaseB3_risk_calibration.py`)
Replayed the live `MODULE_RISK_PCT` map through BOTH feeds (DEEP Dukascopy 2000–26 = worst-case stress;
IC 2018–26 = the era we trade), scaling the whole map and testing a circuit-breaker. Two findings:

- **(1) The circuit-breaker is REJECTED — all designs.** A hard-DD pause on NEW entries (peak re-arm,
  trough-relative re-arm +10/20/30%, and 30/90/180-day cool-offs) ALL end the 26-yr run at **x0.6–0.8
  (below the starting balance)** while pausing **96–99%** of entries. Structural reason: this is a
  **fat-tailed momentum book — the recovery comes THROUGH new entries**; any DD-gated pause sits out the
  rebound and never re-arms. It only *looks* benign on the IC window because IC never had a deep enough
  drought to trip it (survivorship). This confirms `loss-clustering-pattern` + `exit-rules-rejected`:
  **managing/pausing drawdowns fails; only uniform sizing works.** → DO NOT build the breaker.
- **(2) Global risk SCALE is the only working lever.** Worst-case (DEEP) MaxDD vs scale:
  `1.00→ −81%`, `0.70→ −67%`, `0.60→ −61%`, `0.50→ −53%`, `0.40→ −45%`, `0.30→ −36%`
  (IC same scales: −30/−22/−19/−16/−13/−10%). **Current sizing risks an ~81% drawdown in a drought
  repeat = effective ruin.** Recommendation: scale live risk to **~0.45–0.50 of current** (worst case
  → ~−50%, IC era → ~−16%) — i.e. roughly **halve every module's risk %**. 0.40 if more conservative
  (−45%). The cost is lower good-era return; the benefit is surviving the regime the Dukascopy study
  proved can recur. **This is a uniform scale of `MODULE_RISK_PCT` only — no logic, no per-module nerfs,
  no exit-meddling.**
- **(Dropped) regime monitor / drought filter** — would be another "manage the bad regime" mechanism;
  the breaker result + prior memory say filtering/pausing fails. Not pursued. Size for the drought, full stop.

**B3 decision needed from user:** pick a scale (recommend 0.50). Applying it = edit `MODULE_RISK_PCT`
(halve each), re-baseline the golden master (Phase C), re-verify py↔MQL5 parity, user re-deploys VPS.
No live change until the user approves the scale.

---

## Phase C — RE-VALIDATE & DOCUMENT
- Any module/risk change → re-run the book, **re-baseline `tests/test_regression.py`** (deliberate), re-run
  `portfolio_report_auto.py` + the Dukascopy report to confirm the fix improved robustness (not just recent).
- Update `ROADMAP.md`, memory, and the institutional PDF with what changed and why.

---

## Sequencing & guardrails
```
A1 (server-time offset)  →  A2 (session re-test)  →  A3 (GBPJPY IC 3-block)  ─┐
A4 (gold dep + gold-crash + drought in account%)  ───────────────────────────┴→  B1/B2/B3  →  C
```
- **A1 is the gate.** Nothing about GBPJPY/ORB/JPY gets decided until the offset is known.
- **Validate before amputate** — never drop a live module on a possibly-miscalibrated test.
- **Don't touch strategy LOGIC** — fixes are: remove/resize a module, calibrate risk %, add a risk-layer
  guardrail. The edges themselves stay as-is (the core reproduces cross-broker).
- **Drawdown is solved by sizing + a circuit-breaker, never by exit-meddling** (`exit-rules-rejected`).
- Effort stop-loss: if A1 shows a clean offset of 0 and GBPJPY still fails on IC, B1 is a fast drop; if the
  offset explains it, close the item.

## Highest-ROI first step
**A1 — measure the Dukascopy server-time offset.** It's ~10 minutes, it un-blocks the GBPJPY/ORB/JPY
decisions, and it tells us whether finding #1 is even real. Everything else waits on it.
