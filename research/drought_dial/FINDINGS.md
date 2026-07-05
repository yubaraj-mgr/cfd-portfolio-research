# Reactive drought risk-dial — FALSIFICATION (2026-07-05)

**Question:** does a SLOW, reactive GLOBAL risk dial (shrink the whole book when its own equity is
below its L-day MA = drought detected; restore on recovery) beat STATIC sizing and cut the 2012-19
drought bleed? User's thesis: the drought is multi-year, so a ~1yr detection lag is fine. Scripts:
`drought_dial.py` (first cut) + `drought_dial_gauntlet.py` (kill). Deep book 2000/2011-2026, no-lookahead.

## VERDICT: REJECT — the first-cut win was a one-pass artifact; the honest test kills it
First cut (signal from the UNSCALED full-risk equity) looked amazing: MAR 20-25 vs the 16.71 wall that
any constant sizing is stuck at, DD -53% -> -32%, robust across 9 configs. **The gauntlet destroyed it:**

- **[G1 path-dependent] FAILS.** When the dial reacts to its OWN (already-dialed) equity instead of the
  full-risk proxy, every config LOSES to constant-same-avg: L=252/504 x dn=0.5/0.3 -> MAR 8.96-16.11,
  all <= constant 16.71; Sharpe <= 8.577 static. The one-pass used the "true" drought timing you would
  NOT have once you start dialing -> subtle optimism. Real feedback = whipsaw (dial up too early into
  more drought; dn=0.3 blew DD to -77%).
- **[G4 walk-forward] FAILS 2nd half** (dial MAR 16.11 vs constant 16.96; DD -37% vs -34%).
- **[G2 per-module attribution] AGGREGATE LIED (user's call):** the global dial HURTS **10 of 11
  modules** (helped 0), e.g. US500_ORB 135->113, AUDJPY_Long 70->40, gold IB 201->198. The "win" only
  ever existed in the blended one-pass aggregate; decomposed, it damages the whole book.
- **[G3 per-module self-dial]** noisy 3-of-9 beat constant (AUDJPY_Long, gold IB 4.99 vs 3.80, gold
  EMA20 5.19 vs 3.77) -- multiple-testing smell + per-module dialing is the overfit-null family.

## Lesson
You CANNOT time the drought to cut drawdown: the dial fires late, whipsaws, and you're small into
recoveries. The ONLY thing that cuts drawdown is running smaller CONSTANTLY -- the STATIC global dial
(0.5x ~ halves the drought DD, same MAR). Dynamic drought-timing is a mirage; static sizing is the
truth. Confirms [[risk-sizing-drought-stress]], [[loss-clustering-pattern]] (streak/dynamic risk =
fail; only uniform sizing works) -- extended here to the MULTI-YEAR timescale (the one angle not
previously tested; also NULL). Do NOT deploy a reactive/equity-curve risk dial, global or per-module.

**Open whisp (NOT validated):** gold-only drought-dial flickered per-module (gold's drought is deep +
clean, unlike the muddy blended book) -- but it's per-module (overfit null) + 3/9 multiple-testing +
no real gauntlet. If ever chased, it needs its own full path-dependent + walk-forward gauntlet; poor
base rate.

## Per-sleeve gauntlet (GOLD + SPX), 2026-07-05 — `sleeve_dial_gauntlet.py`
Ran the FULL path-dependent gauntlet on GOLD and SPX sleeves separately (beat constant + beat random
timing + walk-forward BOTH halves + param robustness).
- **SPX: clean REJECT.** No config beats constant AND holds walk-forward (every config WF=none).
  SPX grinds up; no deep drought to time.
- **GOLD: PASSES the mechanical gauntlet but UNPROVEN — do NOT deploy.** L=252/504 dn=0.5 beat
  constant on BOTH return AND DD (391% / -69% vs constant 360% / -94%), beat 100% of random
  same-exposure timing (real skill, not de-risking), held BOTH walk-forward halves, path-dependent.
  The ONLY thing all night to clear those gates. **But rejected for deploy on 3 grounds:** (1) n~=1
  drought — gold has had ONE major drought (2012-19) in the data; a drought-timer validated on one
  drought is genuine-mechanism-or-curve-fit and no test on this data can separate them; (2) per-asset
  dynamic sizing = the overfit-null family; (3) low practical value — gold's -110% standalone DD is
  ALREADY tamed to the book's -52% by diversification (we never run gold standalone), and applied to
  the whole book the dial HURT 10/11 modules. Status: INTERESTING / DO-NOT-DEPLOY; revisit only after
  another full gold drought exists to test on.
