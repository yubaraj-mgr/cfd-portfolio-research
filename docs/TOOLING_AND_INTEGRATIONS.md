# Tooling & Integrations — what we added (2026-06-27)

A full record of the connectors, plugins, and helper tools wired into this project,
**what each is, how it helps the trading research, and exactly how to use it.** Saved so
it can be picked up fast in any future session.

---

## At a glance

| # | Added | Category | Helps with | Status |
|---|---|---|---|---|
| 1 | **GitHub** (private repo) | Version control | Code safety, history, rollback, offsite backup | ✅ Live |
| 2 | **Test hooks** (pre-commit/pre-push) | CI / safety | Parity can never silently break | ✅ Live |
| 3 | **DuckDB** (`dq.py`) | Data / analytics | Instant SQL over all result files | ✅ Live |
| 4 | **Google Drive** backup | Backup | Offsite readable copies + 2018 dropzone | ✅ Live |
| 5 | **Calendar** guardrails | Ops discipline | VPS/parity reminders + macro gap-risk days | ✅ Live |
| 6 | **Telegram** (`notify.py`) | Live alerts | Trade/drawdown pings to phone | ✅ Live |
| 7 | **FRED** (`fred.py`) | Macro data | Live regime data (VIX/USD/yields/CPI) | ⏳ Needs free key |

---

## 1. GitHub — version control + offsite backup
- **Repo:** https://github.com/yubaraj-mgr/cfd-portfolio-research (PRIVATE).
- `gh` CLI installed (`C:\Program Files\GitHub CLI`), authed as **yubaraj-mgr**.
- `master` tagged **`book-c-2026-06-27`** = the exact live portfolio state.
- `.gitignore` keeps the `.env` secret, ~738 MB of CSV/parquet data, `.ex5` binaries,
  caches and logs OUT — only ~5 MB of code/docs is tracked.
- **4 open Issues** track loose ends: (#1) deploy Book C to VPS, (#2) rotate DATABENTO key,
  (#3) source pre-2018 gold data, (#4) scrub 20k-tester rows from cost log.
- **Why it helps:** your strategy code/research can never be lost; every change is reversible
  (the `book-c` tag pins what's live); open work lives in Issues, not memory.
- **Use:** `git add -A && git commit -m "what changed" && git push`

## 2. Test hooks — parity safety net
- `core.hooksPath=hooks`; two gates:
  - **`hooks/pre-commit`** (~1 s): engine unit tests (indicators/sim/merge/equity) on every commit.
  - **`hooks/pre-push`** (~5 min): FULL suite — MQL5↔Python parity tests + the golden-master
    regression (re-runs the whole backtest and SHA-256s the output vs the frozen Book C baseline).
- The golden-master in `tests/test_regression.py` was **re-baselined to Book C** (PF 1.61, 12,895 trades).
- **Why it helps:** the Python↔MQL5 parity (your #1 correctness concern) can't silently drift —
  git literally blocks a parity-breaking or output-changing push.
- **Use:** automatic. If you intentionally change the backtest output, re-baseline the hashes
  in `tests/test_regression.py`. Emergency bypass: `git commit/push --no-verify` (rare).

## 3. DuckDB — instant SQL over your data (`dq.py`)
- `duckdb` installed; `dq.py` runs SQL directly against any CSV/parquet (globs work).
- **Why it helps:** ~236 CSVs + 34 parquet (688 MB) of scan results / trade ledgers /
  leaderboards become queryable in one line — no more throwaway analysis scripts.
- **Use:**
  - `python dq.py` → per-module portfolio scorecard (demo)
  - `python dq.py "SELECT module, AVG(r_net) FROM 'portfolio_trades.csv' GROUP BY 1 ORDER BY 2 DESC"`
  - `python dq.py "SELECT * FROM 'work/*.csv' LIMIT 5"`

## 4. Google Drive — offsite document backup
- Folder **"Trading Portfolio Backup"** (id `1wD0H0UC6Sz-htezXT4icfBkH1pCV_F0y`):
  PROJECT_STATE + the XAUUSD/USTEC Edge Report as Google Docs, a BACKUP_README, and a
  **`pre-2018-gold-dropzone`** subfolder.
- **Why it helps:** readable copies survive off your machine; drop pre-2018 gold history in the
  dropzone to fix the backtest's 2018 warmup blind spot (Issue #3).

## 5. Calendar — ops discipline + macro gap-risk
- 14 events on your primary calendar (Australia/Sydney):
  Deploy Book C (Mon 2026-06-29), weekly VPS health check, monthly MQL5↔Python parity re-verify,
  NFP (first Friday), **4× FOMC + 6× CPI** gap-risk markers (verified vs federalreserve.gov / bls.gov).
- **Why it helps:** the stacked-gold-longs tail risk peaks on macro days — now they're flagged.
  Plus you won't forget the VPS deploy / monthly parity check.

## 6. Telegram alerts — live notifications (`notify.py`)
- Bot **"My Trading Alerts"**; bot username, token AND chat id all live in `.env` (gitignored — see TELEGRAM_* keys there; redacted from this doc per the 2026-07-02 secrets scan).
- **Why it helps:** the live engine can ping your phone on trades / drawdown — you stop having to
  watch MT5. Bridges toward the (deferred) Gmail live-fill reconciliation.
- **Use (from the live engine or CLI):**
  - `from notify import send, trade_alert, drawdown_alert`
  - `trade_alert("XAUUSD", "InsideBreakout", "long", entry=4150, sl=4120, tp=4400, rr=8.8)`
  - `python notify.py "any message"`  /  `python notify.py --test`

## 7. FRED — macro / regime data (`fred.py`)  ⏳
- Pulls free FRED series (VIX, broad USD index, 10Y/2Y yields, 10Y-2Y spread, Fed funds, CPI, oil).
- **Needs:** a free key from https://fredaccount.stlouisfed.org/apikeys → add `FRED_API_KEY=...` to `.env`.
- **Why it helps:** "what regime are we in, and how does gold's edge behave in it" becomes a live
  query (you already used VIX in a regime test). Pairs with the FOMC/CPI calendar markers.
- **Use:** `python fred.py` (regime dashboard) · `python fred.py VIXCLS` · `python fred.py DGS10 2024-01-01`

---

## Also done today
- **PR #5** — FRED + Telegram helper code (`fred.py`, `notify.py`, `.env.example`): open & gate-validated.
- **Research:** tested the gold edges on a lower timeframe (M15) → **rejected** (EMA20-reclaim decays;
  InsideBreakout is robust but 98% redundant with the live H1 module). Logged to memory.

## Still open (whenever you're ready)
- **Deploy Book C to the VPS** (re-run Setup script + Migrate all) — Monday's calendar reminder.
- Optional: merge **PR #5**; add a free **FRED key**; rotate the **DATABENTO key** (#2);
  `/revoke` + refresh the **Telegram token** (it rode through screenshots/email — low risk for a demo bot).

## Command cheat-sheet
```
git add -A && git commit -m "msg" && git push     # save work (hooks run automatically)
python dq.py "SELECT ..."                          # query any CSV/parquet
python fred.py                                     # macro/regime dashboard (needs FRED key)
python notify.py "text"                            # send yourself a Telegram message
python -m pytest tests/ -q                         # run the full test suite
```
