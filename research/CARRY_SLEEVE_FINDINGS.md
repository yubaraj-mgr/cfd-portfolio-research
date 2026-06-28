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
