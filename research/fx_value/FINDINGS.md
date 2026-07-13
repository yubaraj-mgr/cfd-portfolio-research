# FX value (currency PPP value) — thread CLOSED (2026-07-12)

Deep-research candidate #1 (the only structurally-motivated drought complement the
verified literature offered). Killed by the pre-registered cheap gate in `aqr_gate.py`
BEFORE any engine work — total cost: one 254KB spreadsheet.

## Chain of evidence
1. Deep-research run 1 (frontier): FX value = only family with published negative corr
   to momentum (-0.49 avg / -0.42 FX; AMP JF 2013). Flagged: that corr is vs
   CROSS-SECTIONAL momentum, must be re-measured vs OUR time-series book.
2. Deep-research run 2 (build sheet, all claims 3-vote verified): recipe pinned;
   modern record already bad (Fan 2025: -0.50%/yr NET, Sharpe -0.109, thru 2024, with
   costs LENIENT vs retail CFD); corr-vs-TSMOM measured nowhere -> our decisive gate.
3. THIS GATE (AQR's own updated data, VALLS_VME_FX 1979-2025/01, gross; book = frozen
   mini-v5 deep reference, 300 common months 2000-2025):

## Result (gate_output.txt)
- GATE A drought 2013-17: +3.60% cumulative -> technically PASS but economically noise
  (~0.7%/yr gross, with -8.8% in 2014 inside the window).
- **GATE B corr(VAL, our book): +0.009 -> FAIL.** The anti-correlation DOES NOT EXIST
  against our time-series trend book.
- Worse: drought-window corr +0.173 (positive), and in our book's WORST-decile months
  VAL averages **-0.45%/mo** — it loses money exactly when we'd need the insurance.
- Pipeline sanity check: corr(VAL, AQR's own FX MOM) = -0.437, reproducing the published
  -0.42/-0.43 almost exactly — the pipeline is right; the published number just measures
  a different animal (cross-sectional relative momentum, not trend).
- Standalone (gross!): post-2011 Sharpe -0.01; 2018-2026 -0.28. Net of CFD spread+swap
  strictly worse. Consistent with Fan 2025.

## Verdict (per the registered kill line)
FX-value thread CLOSED for this book: no complement (corr ~0, negative payoff in our
tail months), no standalone (dead gross since 2011, net-negative in the only modern
study). No G10 sim will be built; no re-litigation without a genuinely new value signal
family. The famous value/momentum anti-correlation is a cross-sectional-portfolio fact,
not a property our time-series book can harvest.

Files: aqr_gate.py (kill lines pre-registered in docstring), gate_output.txt,
data/VME_Factors_Monthly.xlsx (gross hypothetical, AQR, downloaded 2026-07-12,
not committed).
