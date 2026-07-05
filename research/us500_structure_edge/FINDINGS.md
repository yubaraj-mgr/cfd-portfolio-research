# US500 market-structure edge hunt — REAL CANDIDATE, strongest find of the campaign (2026-07-03)

> **DATA-QUALITY CORRECTION 2026-07-05** (`research/data_quality/DIRTY_WINDOW_REVALIDATION.md`):
> the deep window below includes synthetic 2011-2012 US500.a H1 bars (manifest clean_from=2013).
> Clean re-run: bos k3 rr5 +77.8R -> +59.6R (PF 1.26), choch k3 rr5 +91.3R -> +79.5R (PF 1.44);
> drought claim survives (+25.2R / +24.4R). Verdict HOLDS. Separate watch flag: BOS fails the
> canonical forward block 2025-26 on both ledgers (deep -10.0R / root -12.4R) — not data-related.

Same protocol as `research/gold_structure_edge/`: 6 families x k=3/8 x RR 3/5/7 through
`pbf.sim` + `apply_costs`, structural stops, screen = both root halves positive, then deep gate.

## Dead
- **All shorts** (bos_short, choch_short, premium_short): PF 0.64-0.88 everywhere. Index
  shorts bleed — consistent with NR7-vol-filter memory ("high-vol index shorts are a
  drought bleeder").
- **discount_long** (buy-the-dip into the swing range): root PASS at 3 variants but deep
  PF 1.00-1.04 with the drought at -53..-83R — pure 2018+ regime luck. This is the FOURTH
  independent buy-the-pullback null on this desk.

## Survivors: the two structure LONGS, at (almost) every scale and RR
**bos_long** (HH+HL structure + first close above the swing high — continuation) and
**choch_long** (LH+LL structure + first close above the swing high — reversal).

| variant | root PF | deep 2011-26 | drought 2013-17 | 2x cost | corr vs live US500 |
|---|---|---|---|---|---|
| bos_long k3 rr5 | 1.19 | PF 1.33, +77.8R (N=287) | **+29.1R** | PASS | -0.09..+0.26 |
| bos_long k8 rr3 | 1.42 | PF 1.44, +50.0R (N=163) | **+24.5R** | PASS | -0.17..+0.07 |
| choch_long k3 rr5 | 1.29 | PF 1.50, +91.3R (N=232) | **+30.5R** | PASS | -0.11..+0.18 |
| (family) | 12/12 long variants positive deep | | all positive | all pass | ~zero |

Why this is NOT the gold park repeated:
1. **It paid the 2013-17 drought window** (+20..+34R per variant) — the exact window where
   the book bleeds -1,106R. First candidate from any hunt (drought_hunt2 found zero).
2. **Uncorrelated with the live US500 modules** (monthly corr -0.17..+0.26; the live index
   modules are session-timed ORB/sweep/NR7 — these are 24h swing-structure triggers).
3. **Plateau, not spike**: every long variant at both scales and all RRs is deep-positive.
4. Costs are a non-issue: structural stops are wide; med cost_r ~0.02 (vs gold 0.12-0.20).

## Honest caveats (pre-registered)
- Deep index history starts **2011-09** (no GFC test; 15yr not 26yr).
- The "drought payer" claim is really "equity-bull payer" — 2013-17 happened to be an
  equity bull. If the next FX-momentum drought coincides with an equity BEAR, this pays
  nothing (it's long-only). It complements, it does not insure.
- Modest size: ~5-6R/yr per variant at 1R risk unit; N=163-287 deep.
- Dukascopy tz caveat: mild here (signals not session-timed), but broker-data root
  results are the binding ones.
- v1 of the checks script accidentally ran on deep data via an import side-effect
  (the hunt module re-points pbf paths at import). Fixed self-contained; both versions'
  conclusions agree.

## Disposition
Candidate for the FULL formal gauntlet (DSR screen, pre-registered why, golden-master
integration plan) -> paper track -> user decision. NOT deployed. Economic why (registered
now): 24h swing-structure momentum on US500 harvests bull-regime trend persistence with a
trigger family (structure breaks) the session-timed live modules do not own.

## Lower-timeframe sweep (user 2026-07-03): the edge is a HIGHER-TF phenomenon
Same two long families on M15 / M5 / M1 (`structure_lower_tf.py`):
- **M1** (BlackBull, 1.9yr — all history that exists): **0/8 pass**, PF 0.94-1.05, most
  negative outright. cost_r 0.05-0.09 (2-4x the H1 tax) but the real cause is noise —
  1-minute swing structure carries no forward information.
- **M5** (BlackBull, 1.9yr): mixed noise, 4/8 scattered passes with no RR plateau,
  halves flip sign. Not a tradeable claim.
- **M15 root** (broker, 2018-26): 8/12 pass; rr5 row passes at every scale;
  standout choch k8 rr5: N=294, PF 1.44, +101.8R, DD -21R.
- **M15 deep** (Dukascopy 2015-26, incl. 3 drought years): **9/12 pass**; the whole rr5
  column passes at k3/k8/k32; k32 (~H1-equivalent) passes 4/4 (PF 1.23-1.65). Thinner
  than H1 per trade (PF 1.1-1.3 vs 1.3-1.5) but ~3x the frequency (choch k8 rr5 ~33/yr).
- **H4** (root file + deep resampled from Dukascopy H1 2011-26): root 6/8, deep **8/8 PASS**,
  PF 1.29-3.06 — best per-trade quality of any TF, but only ~5-7 trades/yr at k3
  (N deep 25-108; small-N PFs like the 3.06 are not to be trusted literally).
Ladder: **M1 dead -> M5 noise -> M15 real-but-diluted -> H1 strongest balance -> H4
best-per-trade/fewest-trades.** Perfectly monotone in TF. Same higher-TF-native lesson
as gold. NOTE: the TFs are the same edge at different zoom (H4 break = H1 break at
larger k) — deploy ONE core resolution, not the ladder (else it's stacking). If ever deployed, H1 is the core; M15 choch k8 rr5 is
an optional frequency variant PENDING an H1-vs-M15 signal-overlap/correlation check
(same structure events likely fire both). Deep M15 file format caveat: Dukascopy
DATE,TIME header (third format) — loader handles all three.

Scripts: `structure_edge_hunt_us500.py`, `us500_structure_checks.py`, `structure_lower_tf.py`
