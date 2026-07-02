# KILL AUDIT — were the last 30 days' kills evidence-based or default-based?

Auditor key: `kill-audit`. Date: 2026-07-03. Neutral brief: serve neither the owner
("gates too tight") nor the lead ("gates fine"); reproduce every kill where data allows and
classify it EVIDENCE-BASED (reproduced flaw / verified numbers) vs DEFAULT-BASED
("could not verify -> refuted" with no positive evidence of a flaw).

All re-runs below executed 2026-07-03 by this auditor from the on-disk scripts/data
(read-only; nothing under src/, tests/, or the golden master touched).

---

## 1. HEADLINE

**Zero default-based kills found. 0 of the ~44 kills/rejections of the last 30 days rests
solely on "could not verify -> refuted."** Every adversarial-verify kill and every hard
rejection I audited names a positive, quantified flaw, and every one I re-derived reproduced
exactly — in two cases my re-derivation made the kill STRONGER than the desk's own write-up.
The "default to refuted when uncertain" clause has so far functioned as a tie-breaker on
un-verifiable side-legs only, never as the sole basis of a kill. Meanwhile the adversarial
verify gate is the gate that caught the desk's only false PASSES (the RV pair, 22% of
post-gauntlet acceptances). On this evidence the refuted-default is catching real kills,
not producing false ones.

---

## 2. THE ADVERSARIAL-VERIFY KILLS — each reproduced

### 2.1 RV USTEC-US500 (deployed @1.5%) + XAU-WTI (validated) — drifting-beta artifact
- Claim on record: booked +67.0R / 82% win -> real fixed-lot -1.3R / 50%; XAU-WTI +35.5R -> +2.4R.
- My re-run of `research/drought_hunt2/check_deployed_rv_fixed_beta.py`:
  `drifting-beta n=68 win=82.4% full=+67.0R drought=+29.3R` vs
  `FIXED-beta n=68 win=50.0% full=-1.3R drought=+1.3R`. **Reproduced to the decimal.**
- The mechanism is arithmetic, not statistics: booked P&L = sp_i - sp_e with time-varying
  beta = (a_i-a_e) - beta_e(b_i-b_e) - (beta_i-beta_e)*b_i; a real 2-leg position with lots
  frozen at entry earns only the first two terms. The third term is untradeable by
  construction. The live EAs freeze lots at entry, so live money earns the fixed-beta line.
- **Verdict: EVIDENCE-BASED, reproduced twice on record (intl-RV hunt diagnostic + this
  audit = third reproduction).** Not a judgment call; an accounting identity.

### 2.2 BRENT-WTI RV MR — hunt2's only 7-gate hunter survivor, killed in verify
- My re-run of `refute_checks/refute_brent_wti.py`: hunter numbers reproduce exactly
  (n=216, +68.1R full / +19.6R drought / +38.1R modern; trades CSV bit-matches the rerun);
  fixed-leg re-booking: **-24.5R full / -9.2R drought / -13.1R modern**. Also at next-day-close
  execution: fixed-leg -16.4R (so it is not a same-bar timing quibble — the varying-beta
  series even IMPROVES to +114.7R at next-day close, proving the profit lives in the
  accounting term, not the fill convention).
- Critical calibration detail: the other two refuter lenses PASSED this candidate. My re-run
  of `regime_luck_check.py`: 11/15 positive years, best year only 20% of total, corr to book
  +0.017, corr to WTI return -0.037, worst 24m -7.8R — a genuinely robust-looking candidate
  (only Bonferroni x30 p=0.56 was soft). The kill came from ONE lens finding ONE real flaw.
- **Verdict: EVIDENCE-BASED.** The refuters did not shotgun "refuted" — two lenses cleared
  it and the third demonstrated the flaw.

### 2.3 Breakout Runner v1.0 + Version B (user's 30-section spec)
- My recomputation from the per-trade CSVs (`research/breakout_runner/out/`):
  r_gross +356R / CM1 +159R / CM2 -101R / CM3 -489R on the per-symbol union (n=3,870);
  the documented portfolio numbers (+97R CM1 / -131R CM2, $12,000 -> $8,460) come from the
  compounded portfolio run — final equity **8,460 reproduces exactly** from
  `trades_PORTFOLIO_A_CM2_0.25pct.csv`.
- Robustness grid re-check: **USOIL negative 15/15 cells (range -216.5..-83.0R), US500 14/15**
  — exactly as documented. XAUUSD/BTCUSD cells are mostly positive; the kill is the cost gate
  plus the opposite per-symbol gradients, and that is what the record says.
- The engine itself passed its adversarial review (`review_checks/`: independent re-implementation,
  truncation-lookahead test) — i.e. verify CONFIRMED the sim then the cost gate killed the edge.
- **Verdict: EVIDENCE-BASED.** One judgment call inside it — "CM1 +97R PF 1.06 is inside
  estimation error" — is defensible (PF 1.06 over 8.5yr with per-symbol signs flipping between
  CM1 and CM2), and the kill does not depend on it: the spec's own conservative model (CM2)
  is net-negative.

---

## 3. THE THREE KILLS THE TASK FLAGGED AS POSSIBLE DEFAULT-KILLS — re-derived

### 3.1 Vol spike-fade "untradeable day-1 print" (VOL_STRUCTURE_FINDINGS.md)
This kill had one leg that *smelled* default-based ("cannot be re-checked on tradeable data
-> fatal"). Re-derivation:
- My re-run of `vol_structure_stress.py` reproduces every number: face value +28.6R;
  **delayed entry t+2 open: +8.5R (-70%), block1 -5.4R**; 2x cost block 2003-14 -0.8R
  (pre-registered G4 fail); +23.4R of +28.6R lives post-2015; top-5 trades = 40% of net.
- I then tested the previously *inference-only* leg (CFD cannot capture the day-1 spot
  reversion) directly against the BB/spot overlap on disk (`data/mt5_broker_blackbull/VIX_Daily.csv`
  vs `vix_spot_daily.csv`, n=73 days): BB's CFD trades **+1.33 pts ABOVE spot in calm
  (spot<20) but -1.19 BELOW spot at spot>25**, corr(premium, spot level) = **-0.656**; on the
  only 2 actual F4 signal days in the overlap the CFD was **-1.8 and -2.6 pts below the spot
  print** — i.e. the reversion the spot backtest books as profit is already priced in the
  tradeable instrument. Average face-value trade is +0.21R with a ~2xATR stop: a 1.8-2.6 pt
  entry haircut is fatal, not marginal.
- **Verdict: EVIDENCE-BASED — and my audit UPGRADED the weakest leg from inference to data.**
  The one genuinely default-based sub-claim ("no tradeable series covers the drought,
  therefore un-promotable") is a data-availability fact, and the kill stands on the three
  empirical legs without it.

### 3.2 UK100-GER40 "currency-convention" kill (INTL_INDEX_RV_FINDINGS.md)
- My re-run of `intl_index_rv_killtests.py` reproduces all published numbers: local convention
  fails block1 (-11.1R, pre-registered G4); USD convention +86.1R collapses to **+4.6R under
  fixed-lot accounting** (n=219 = noise).
- The desk's write-up leaned on the GBP/EUR-factor narrative; the hunter never ran the LOCAL
  convention through fixed-beta. **I ran it: local fixed-beta = -7.1R, ALL THREE blocks
  negative** (n=234, win 43.2%). The kill is over-determined: BOTH conventions die under real
  fixed-lot accounting; the currency story is decoration on top of a hard quantitative kill.
- **Verdict: EVIDENCE-BASED; my re-derivation closed the only hole and made it stronger.**

### 3.3 JPN225-US500 "stale-close" kill (INTL_INDEX_RV_FINDINGS.md)
- Reproduced: same-window comparison web async -7.6R vs BB synchronous +3.9R (n~66 both) —
  nothing tradeable either way in the confirmable window; deep-web fixed-beta **-4.3R**
  (from booked +68.8R), BB-sync fixed-beta -0.8R.
- The stale-close leg contains the one true "cannot verify" element on my whole audit: the
  2004-2019 deep profit has no synchronous data to confirm it, and the desk refused to deploy
  on unconfirmable data. But the kill does NOT rest on it: fixed-lot accounting independently
  takes the deep booked profit to -4.3R. Even a judge who rejected the stale-close argument
  entirely would still kill this candidate.
- **Verdict: EVIDENCE-BASED (fixed-beta leg); the default-based leg is redundant.**

---

## 4. THE REMAINING HARD REJECTIONS OF THE WINDOW — classification sweep

Sweep of every kill document for default language ("could not verify", "assumed", "benefit
of the doubt", etc.): all hits are pessimism-by-convention in COST models (overcharge when
uncertain — a pre-registered, symmetric rule applied to every candidate), not verdicts.

| Kill (date) | Basis on record | Class |
|---|---|---|
| Exit rules / loss-streak pause / VIX filter / exposure cap (06-26) | full-replay numbers on the 14,416-trade master; placebo control (-2.7 sigma) | EVIDENCE, scripts on disk |
| Per-module reweighting (06-29) | +40% train / -28% OOS | EVIDENCE, script on disk |
| Shorts-as-insurance (06-29) | drought shorts -375R vs longs -52R on deep ledger | EVIDENCE, scripts on disk |
| Squeeze / London / crude / MR fades / sweep / USDCHF (06-25..28) | per-config grids on disk (216 / 8,577 / 16 configs...) | EVIDENCE, grids on disk |
| Gold short (06-28) | passed 5 stat gates, killed by real-spread tester PF 0.96 / -$3,749 | EVIDENCE (empirical tester) |
| Hunt2 families: macro, metals RV, intl momentum, seasonality, calendar, copper, vol grind (07-02) | every family: quantified per-config post-mortems (e.g. USDX drought = 2015 alone +16.3R vs other 4 yrs -7.0R; copper swap 55.6R paid per config; corn "drought edge" = 2 trades; JPN225 min-lot = 1.83%/trade at $12K) | EVIDENCE, results CSVs + findings on disk |
| NR7 high-vol filter / wide-ATR / take-floored / reverse / pullback / overlap / gold win-loss / regime F6 (07-01/02) | all quantified (e.g. pullback -1,623R all-blocks-fail; take-floored 100% of gain = 2025 gold, DD 22->56%) | EVIDENCE, but scripts SCRATCHPAD-ONLY (see 5.2) |
| TradingView auto-reject pile (06-27) | class screening: repaint / martingale / lookahead | DEFAULT-BY-CLASS (justified screening; no individual backtests, none warranted) |

The only rejection class with any default character is the TradingView screening pile —
killing repainting/martingale scripts without individual backtests is standard hygiene, and
none of those 20 scripts has produced contrary evidence since.

---

## 5. ANSWERS TO THE QUESTION + TWO PROCESS FINDINGS

### 5.1 "How many kills would survive a neutral judge?"
**All of them, on this audit.** 6 kills fully re-derived (RV pair, BRENT-WTI, UK100-GER40,
JPN225-US500, vol spike-fade, breakout runner) — 6/6 reproduce, 2/6 got stronger under
re-derivation. ~38 more verified against on-disk grids/findings — all quantified, none
default-only. 0 possible false kills identified. This is consistent with the forward record:
0 of ~40 rejections later contradicted, 1 explicitly vindicated (skip-October), and the one
historical false REJECT on record (USDCHF stretch-fade, 06-26) was a wrong cost INPUT
(4.5bps vs real 0.8-2), not gate design — and the desk itself caught and reversed it.

### 5.2 Finding 1 — provenance gap, not a tightness problem
Eight 07-01/02 rejections (gold win/loss, NR7 validate, wide-ATR, take-floored, reverse,
pullback, overlap, regime-F6 labeler) live only as memory-file numbers; their scripts died
with the session scratchpad. They are evidence-based (the numbers were produced and are
internally consistent), but they are the least auditable kills on the books — if the owner
ever contests one, re-derivation costs a full rebuild. Hunt2's convention (kill scripts
committed under `research/`, trades CSVs for survivors) is the right standard.
**Recommendation: make "kill script on disk" a requirement of the verify gate.**

### 5.3 Finding 2 — the asymmetry runs the other way
The owner's suspicion is that refuters defaulting to "refuted" produce false kills. The data
shows the opposite asymmetry: the verify gate (added 07-02) is the ONLY gate that caught the
2 false PASSES (22% of post-gauntlet acceptances), and both had already cleared the full
7-gate hunter stack. Two of the three BRENT-WTI refuter lenses PASSED the candidate — the
refuters are not rubber-stamping "refuted"; they kill only where they can demonstrate the
flaw. The calibration risk in this shop is false ACCEPTS, not false kills.
**Recommendation: run the adversarial verify (money-accounting lens included) on every
remaining pre-verify acceptance — the Friday-swap question is exactly this shape — rather
than loosening any kill criterion.**

---

## 6. FILES

- This audit: `research/gate_audit/kill-audit_FINDINGS.md`
- Re-runs executed (all read-only, all reproduced):
  `research/drought_hunt2/check_deployed_rv_fixed_beta.py`,
  `research/drought_hunt2/refute_checks/refute_brent_wti.py`,
  `research/drought_hunt2/refute_checks/regime_luck_check.py`,
  `research/drought_hunt2/intl_index_rv_killtests.py`,
  `research/drought_hunt2/vol_structure_stress.py`,
  + auditor one-offs: UK100-GER40 LOCAL fixed-beta (-7.1R, all blocks negative),
  BB-VIX-vs-spot spike premium (spike days CFD 1.8-2.6 pts below spot),
  breakout-runner CSV recomputation (CM2 portfolio $8,460 exact; USOIL 15/15 negative cells).
