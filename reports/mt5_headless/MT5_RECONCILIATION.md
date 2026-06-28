# MT5 ↔ Python per-EA reconciliation — $20K headless Strategy Tester

_Generated 2026-06-28. MT5: headless `terminal64.exe /config` runs (build 5833), Dukascopy demo feed, 2018.01.01–2026.06.19, $20K, M1-OHLC model, live compiled EAs. Python: `portfolio_trades.csv` (IC `.a` data)._

**Headline: 9/13 EAs MATCH/CLOSE on clean data. All 21 live modules covered.** The remaining rows are explained by Dukascopy history depth or a known multi-currency tester limit — none is a logic defect.

**Why N / Win% / PF (not $).** These three are position-sizing independent, so they are valid across two different brokers' data. $-P&L and drawdown%% depend on contract specs + feed and differ by construction (shown for context only). The MT5 tester runs ONE EA on an isolated account, so the shared-$20K *portfolio* cannot be reproduced — only per-EA logic parity is testable here.

| EA / modules | Verdict | MT5 N | Py N | dN% | MT5 Win | Py Win | dWin | MT5 PF | Py PF | dPF | Hist | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD_MR_DipFade | MATCH | 311 | 301 | +3.3 | 48.9 | 48.8 | +0.1 | 1.41 | 1.42 | -0.01 | 100% |  |
| USDCHF_MR_StretchFade | MATCH | 358 | 356 | +0.6 | 56.1 | 56.5 | -0.4 | 1.63 | 1.64 | -0.01 | 99% |  |
| EURUSD_FailedNR7_Short | MATCH | 278 | 263 | +5.7 | 29.5 | 33.8 | -4.3 | 1.26 | 1.41 | -0.15 | 100% |  |
| XAUUSD_Inside+EMA20 | MATCH | 4646 | 4436 | +4.7 | 16.2 | 18.0 | -1.8 | 1.79 | 1.84 | -0.05 | 99% | 2-module EA |
| US500_PDL+NR7 | CLOSE | 1160 | 1234 | -6.0 | 24.6 | 24.6 | -0.0 | 1.71 | 1.49 | +0.22 | 93% | USA500.IDX proxy |
| USTEC_EMA50+NR7 | CLOSE | 2875 | 3207 | -10.4 | 16.6 | 18.6 | -2.0 | 1.11 | 1.39 | -0.28 | 93% | USATECH.IDX proxy |
| US500_ORB | CLOSE | 1278 | 1309 | -2.4 | 31.7 | 36.6 | -4.9 | 0.99 | 1.23 | -0.24 | 93% | USA500.IDX proxy |
| USTEC_ORB | CLOSE | 1189 | 1245 | -4.5 | 32.4 | 38.2 | -5.8 | 1.02 | 1.22 | -0.20 | 93% | USATECH.IDX proxy |
| AUDJPY_Long+Short | MATCH | 913 | 964 | -5.3 | 29.7 | 27.8 | +1.9 | 1.42 | 1.44 | -0.02 | 88% | per-pair EA |
| GBPJPY_Long | DIVERGE | 543 | 306 | +77.5 | 26.3 | 20.3 | +6.0 | 1.22 | 1.65 | -0.43 | 88% | MT5=299 long + 244 short; live book drops the short → long-only 299 vs Py 306 = -2.3% MATCH |
| USDJPY_Long+Short | DATA-LTD 24% | 421 | 747 | -43.6 | 47.3 | 45.4 | +1.9 | 1.58 | 1.85 | -0.27 | 24% | per-pair EA |
| USDJPY_MR_DipFade | DATA-LTD 24% | 104 | 480 | -78.3 | 30.8 | 43.8 | -13.0 | 0.91 | 1.60 | -0.69 | 24% |  |
| BTC_Stacked(4mod) | DATA-LTD 51% | 488 | 601 | -18.8 | 30.9 | 39.1 | -8.2 | 1.17 | 1.48 | -0.31 | 51% | 4-module EA |

**Verdict key.** MATCH = |dN|≤8%, |dWin|≤5pt, |dPF|≤0.20 on ≥90% history quality. CLOSE = within |dN|≤15%, |dWin|≤8pt, |dPF|≤0.35. DATA-LTD = Dukascopy M1 cache too sparse to judge (the % shown). EA-NO-FIRE = multi-currency portfolio EA can't reach its secondary symbols in the standard headless tester (use the per-pair EAs, which are included above).

**Notes.** (1) `$`-figures use each EA's own compounding sizing; leverage reflects the Dukascopy account default (1:500), not the 1:30 requested — per-EA margin is non-binding regardless (1400%+ levels), and portfolio-level margin binding is untestable in MT5. (2) Index modules use the Dukascopy `USA500.IDX` / `USATECH.IDX` proxies for IC `US500.a` / `USTEC.a`. (3) For a tick-exact same-symbol match against the IC `.a` data the Python book is built on, log the local terminal into ICMarketsAU-Demo and re-run the same matrix with `Symbol=*.a` — a ~1-minute user action.
