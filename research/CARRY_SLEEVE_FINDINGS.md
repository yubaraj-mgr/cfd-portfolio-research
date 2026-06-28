# Carry Sleeve — FINDINGS (the theory-sound drought complement)

**Date:** 2026-06-28. **Thesis:** momentum starves in calm/low-vol range regimes (the 2013-17 drought);
CARRY *thrives* there (it gets paid to wait — 2013-17 was the famous golden era for carry). Tested with REAL
FRED interest-rate differentials (3-mo interbank, IR3TIB01..M156N) + deep Dukascopy FX spot. Script:
`research/carry_sleeve_hunt.py` → `carry_sleeve_results.csv`.

## Result: carry PAID the drought, uncorrelated
| Pair (positive-carry side) | Drought (2013-17) | Full 2013-26 | corr to book |
|---|---:|---:|---:|
| AUDJPY long | **+9.4%** | +109% | +0.05 |
| GBPJPY long | **+13.2%** (vol-gated +23.7%) | +74% | −0.06 |
| USDCHF long | **+12.4%** | +1% | −0.13 |
| EURUSD | −11.8% (unfavorable carry — drop) | — | −0.01 |
| **CARRY BASKET** | **+8.1%** | +43% | **−0.06** |

3 of 4 carry pairs paid in the exact window the book bled −427R, genuinely uncorrelated. **The structural
complement holds: crude short pays in CRASHES, carry pays in the CALM DROUGHT** — together they cover both ways
momentum dies. This is the most theory-sound, drought-DIRECT finding of the campaign.

## ⚠️ The carry "cost gate" — NOT yet passed (the key caveat)
These use the **full interbank rate differential.** Real CFD brokers pay much **less** swap than that (they skim
the rollover, ~0.5-1%+/yr, and charge extra on the pay side). So real after-broker-swap carry is **meaningfully
thinner** — maybe half. **The decisive next gate = the broker's ACTUAL swap rates on AUDJPY/GBPJPY/USDCHF**, not
the theoretical diff (the carry equivalent of the real-spread test that killed gold). Treat the above as the
optimistic ceiling until then.

## Other honest caveats
- **Modest Sharpe** (basket 0.34) — carry is a steady low-vol diversifier, not a home run.
- **Carry-unwind crash risk** (carry's main danger — blows up in risk-off): my COVID test had a data gap; 2022
  held up (+4-9%, rising rates boosted carry). The vol-gate (hold only when VIX<20) is the designed protection
  and improved GBPJPY (drought +13%→+24%); needs a clean 2008/2020 crash test.
- EURUSD carry was unfavorable (rate diff flipped) — exclude it.

## Status & next gate (NOT deployed)
**Carry is the genuine drought complement — pull the broker's REAL swap rates and re-run with those.** If it
survives the real-swap haircut, it's the most direct drought fix available (gets PAID for the calm that starves
momentum), and it pairs with the crude crash-short to cover both failure modes. Low turnover (hold weeks) = low
transaction cost; the swap haircut is the only real cost. Mechanism is genuinely non-momentum (corr ~0).

## ✅ SWAP GATE — PASSED (real broker swap, 2026-06-28)
Pulled the broker's ACTUAL swap via the MT5 Python API (`dump_broker_swap.py` → `broker_swap.csv`).
On **Dukascopy** the broker pays **89-99% of the theoretical interbank carry** — almost no skim:
| pair | broker annual | interbank | % paid |
|---|---:|---:|---:|
| AUDJPY long | +2.84% | 3.19% | 89% |
| GBPJPY long | +2.44% | 2.47% | 99% |
| USDCHF long | +3.33% | 3.76% | 89% |
| USDJPY long | +2.46% | 2.48% | 99% |
| EURUSD | −2.01% | unfavorable | drop |

**Carry CLEARS the cost gate** — the +8% drought basket is ~90% real (~+7%), uncorrelated. Swap Long positive on
every carry pair (broker pays to hold long); Swap Short steeply negative (we hold long, so fine). This is the
make-or-break test that killed gold; carry passed. **Carry is a genuinely deployable drought complement.**

**Caveat:** this is DUKASCOPY's swap; the live momentum book is on IC (IC may skim more — check IC's swap the same
way when logged in). But Dukascopy's 89-99% is clean enough to run carry there directly. Remaining: a clean
2008/2020 carry-unwind crash test (vol-gate VIX<20 is the designed protection), then build the sleeve.

## CRASH TEST + DEPLOYED 2026-06-28 (small, paired with the crash hedges)
Carry's one real danger is the risk-off unwind. Raw (unleveraged) max drawdowns: AUDJPY −27%, GBPJPY −42%,
USDCHF −48% — the classic "pennies in front of a steamroller." TWO mitigants: (1) those unwinds hit in risk-off
crashes where the crude short + momentum shorts PAY, so they partly OFFSET at portfolio level; (2) sized SMALL
(0.10%/pair with a 5×daily-ATR disaster stop) the contribution to total DD is bounded. The VIX vol-gate was a
mixed protector (helped GBPJPY/USDCHF DD, hurt AUDJPY, sat out 2022) — so deploy reads the credit flag instead.
**DEPLOYED:** `Carry_Long_EA` (magic 26270007, hold long while calm, flatten in stress via crude_stress.flag,
0.10% risk, 5×ATR disaster stop). Registered `Carry_Long` in module_meta (0.10%, magic 990025). Attach to
AUDJPY.a/GBPJPY.a/USDCHF.a; **confirm Swap Long is positive on the broker first.** ONE regime flag now drives
both: stress ON → crude short arms + carry flattens; calm → carry collects + crude stands down.

## EXPANDED 2026-06-28 — 3 pairs → 5 (added NZDJPY, CADJPY)
Fetched NZDJPY + CADJPY (Dukascopy, `research/diversifier/carry_extra/`) + FRED NZ/CA rates. New pairs:
NZDJPY Sharpe 0.36 / drought **+24.0%** (best carry-pair drought — NZ had top rates 2013-17) / corr −0.04;
CADJPY 0.25 / +8.4% / −0.03. **Basket-3→Basket-5: Sharpe 0.38→0.40, drought +12.1%→+13.7%, corr −0.06.**
More breadth, same uncorrelation. The live `Carry_Long_EA` is symbol-agnostic → just attach it to NZDJPY.a +
CADJPY.a too (confirm Swap Long positive). NZDUSD/AUDUSD fetch timed out — optional later adds.

## SIZING (final, 2026-06-28): 5 pairs @ 0.06% each = 0.30% total carry
Correlation check of the 5: the 4 JPY crosses are 0.65-0.86 correlated (AUDJPY≈NZDJPY 0.86 — near-twins);
USDCHF is ~0 to the cluster (the true diversifier). So ~2.5 effective bets, not 5 — and persistently so
(calm corr 0.43, stress 0.44; they do NOT only converge in crashes). Decision: keep all 5 at the SAME size
**0.06%/pair = 0.30% total**, i.e. the original 3-pair carry budget spread across 5 (more breadth, same total
tail). EA RiskPercent default updated 0.10→0.06; MODULE_RISK_PCT Carry_Long 0.06. VPS: attach the one
Carry_Long_EA to all 5 (AUDJPY.a/GBPJPY.a/NZDJPY.a/CADJPY.a/USDCHF.a), confirm Swap Long positive on each.

## KEY LESSON — carry leadership ROTATES; never overweight the last winner
NZDJPY's +24% drought was REGIME-SPECIFIC (NZ was the top-yielder vs a zero-rate Japan 2013-17). It will NOT
repeat — the leadership has already rotated. Drought carry ranks vs NOW:
| pair | DROUGHT carry | NOW carry | shift |
|---|---:|---:|---|
| NZDJPY | +2.57% (#1) | +1.39% (#4) | star FADED |
| USDCHF | +0.94% (#3) | **+3.76% (#1)** | the "weak" one is now the LEADER |
| AUDJPY | +2.14% (#2) | +3.19% (#2) | — |
| GBPJPY | +0.35% (#5) | +2.47% (#3) | up |
| CADJPY | +0.57% (#4) | +1.05% (#5) | down |
The durable edge is the carry FACTOR (paid to whoever yields most), NOT any pair. The basket harvests it
agnostically because the EA holds the positive-carry DIRECTION dynamically (side = sign of rate diff). **This is
exactly why FLAT 0.06%/pair is correct** — agnostic to which pair leads, so it auto-catches the next NZDJPY.
Overweighting NZDJPY (the drought star) would be chasing a faded winner — today it's one of the WEAKEST.
