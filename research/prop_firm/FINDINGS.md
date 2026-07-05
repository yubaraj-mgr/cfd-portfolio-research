# Prop-firm feasibility — VERDICT: viable as a capped-loss regime bet; FTMO Swing, gold-core, scale 0.20 (2026-07-05)

User commission: "find the best way to pass prop firms." Full falsify-first arc:
rules hunt (workflow wf_6460d086, 5 agents, official sources) -> local challenge
Monte Carlo on the frozen book (challenge_sim.py) -> regime falsification
(deep_drought_stress.py) -> FTMO-literal recheck + margin (ftmo_exact_recheck.py)
-> independent adversarial audit of the simulator (1 bug found + corrected numbers).

## The answer in one paragraph

The FULL book cannot live inside a 10%-drawdown cage at any scale worth the fee
(too much concurrent floating risk). The **GOLD-CORE subset** (XAUUSD_InsideBreakout
0.26% + XAUUSD_EMA20_Reclaim 0.10%, i.e. the live weights, times a challenge scale
knob) CAN: at **scale 0.20 on an FTMO $100K Swing** it funded from **~98%** of
2018-2025 start dates (audit-corrected), median **~550 trading days signal-to-funded**,
zero historical busts (worst point -8.55% vs the -10% floor), **E[paid] ~$27-28K per
EUR540 fee**. BUT the same machine started in 2011-2016 (gold drought/crash) never
passes at 0.20 — the fee just dies slowly ("stall", not bust). **This is not free
money; it is a EUR540 call option on the gold-trend regime persisting.** Downside
capped at the fee; upside ~50x the fee in the regime we are currently in.

## Grids (audit-corrected where noted)

ROOT era 2018-2026, FTMO-exact rules, $100K, EUR540 (ftmo_exact_recheck.py; raw
prints ~100%/29.5K — audit F1 correction applied in brackets):

| scale | P(funded) | med days | P(bust 1yr) | E[paid]/attempt | EV |
|---|---|---|---|---|---|
| 0.10 | 93% | 1055 | 0% | ~$9K | +$8.7K |
| 0.15 | 99% | 840 | 0% | ~$17-18K [F1] | +$17K |
| **0.20** | **~98% [F1]** | **~550 [F1]** | **0% (see F2)** | **~$27-28K [F1]** | **~+$27K** |
| 0.25 | 99% | 427 | 0.8% | ~$36K | ON THE CLIFF (see F2) |
| 0.40 | 82% | 217 | 27.5% | $36K | reckless |

DEEP drought starts 2011-2016 (corrected weights — first run was 4-10x too hot,
audit F4): scale 0.10 = 86% funded but median **11.7 YEARS** (stall until the 2019
bull); scale 0.15 = 5%; **scale 0.20+ = 0% funded, fee dead**. No fast busts —
drought means STALL, not blow-up.

Margin (FTMO Swing 1:30): gold-core peak concurrent margin at scale 0.20 = **7.5%**
of the account. Non-issue.

## The audit (independent agent, FLAWED_BUT_DIRECTIONALLY_OK)

- **F1 (real bug, inflates):** phases inherited positions entered before the
  challenge start (~+2.3% of balance of free target). Corrected: ~98% funded
  (late starts 93%), +34 days, E[paid] -$1-2K. Direction unchanged. Sim fix owed
  before any second-wave decision.
- **F2 (fragility):** "never busts" rides a **1.45% headroom** at the worst point
  (Dec-2025), and for a same-symbol book the trough model is EXACT, not
  conservative. Historical bust cliff sits at scale **~0.234** — 0.25 is on it.
  0.20 is ~17% below it; 0.15 is comfortable.
- **F3:** $100K min-lot rounding = +/-12%/trade sizing noise the sim doesn't carry
  (expectation-neutral, variance-positive). A $200K account halves it.
- **F4:** drought-stress weights bug — fixed, rerun above.
- Reconciliation exact; no dropped trades; check ordering sound; conservatisms
  (a)(c)(d) verified real.

## Recommendation (needs USER go — it's real money, ~EUR540)

1. **Firm: FTMO 2-Step SWING** (Swing type is MANDATORY — Standard bans funded
   weekend holds and breaches on SL/TP firing near news). Best payout record in
   the industry; unlimited time; no consistency rule; EA fine.
   Backup: FundedNext Stellar 2-Step (easier 8/5 targets, weekend OK, but funded
   3% aggregate-open-risk + news-exit haircut + clawback reputation cluster).
   Dark horse to VERIFY before ever using: City Traders Imperium 1-Step (no daily
   loss + trailing on CLOSED balance only = structurally ideal; thinner rep).
2. **Vehicle: gold-core only** (2 gold modules at live weights), the SAME live
   engine pointed at the FTMO MT5 terminal, **RISK_SCALE_CHALLENGE = 0.20** on
   $100K (0.15 for the conservative version; $200K at 0.20 if granularity noise
   bothers us and the fee budget allows).
3. **Pre-registered exit rule (the drought detector):** if the challenge has not
   passed phase 1 within **18 months**, the regime has likely turned — stop, do
   not rebuy, park the play. Re-enter only when the live demo book shows gold
   momentum paying again.
4. **Budget rule:** this is option-buying — never more than 2 concurrent
   attempts, never rebuy after 2 consecutive stalls/fails. Total exposure cap
   ~EUR1-2K/year.
5. **Expectation setting:** median path = 1.5-2 YEARS of grinding before funded,
   THEN ~$2-3K/month equivalent at 80% split while the regime holds. Slow is the
   price of surviving the cage.

## Open items before fee spend

- [ ] Fix challenge_sim F1 (fresh-account phases) + rerun the headline row.
- [ ] User decision: go/no-go + account size (100K vs 200K) + scale (0.15/0.20).
- [ ] FTMO account: Nepal payment/KYC logistics = user side.
- [ ] Live wiring: engine profile for the challenge account (gold-only module
      gate + scale knob + FTMO server symbol map) — build AFTER the go decision.
- [ ] The Jan-2026 FTMO complaint pattern (discretionary post-payout risk caps)
      — reread before the first payout request.

Artifacts: challenge_sim.py, challenge_grid.csv, deep_drought_stress.py,
ftmo_exact_recheck.py, root_trades_full.csv, the rules-matrix workflow output
(wf_6460d086, in the session task file), audit verdict (agent ad866c78).
