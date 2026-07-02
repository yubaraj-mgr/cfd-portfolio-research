# SECRETS SCAN — 2026-07-02

Repo: `yubaraj-mgr/cfd-portfolio-research` (private GitHub). Branch `master` is level with
`origin/master`, so **everything tracked is already pushed**. Scan was read-only.

## VERDICT

**NO CREDENTIAL IS TRACKED BY GIT.** The Telegram bot token, FRED API key, and Databento API
key live ONLY in `.env`, which is gitignored, was never tracked, and appears in **zero** of the
91 commits in history (exact-value search of every revision). No private keys, no passwords, no
real `.env` was ever committed.

Two non-credential identifiers ARE tracked and pushed:

| # | Severity | What | Where |
|---|----------|------|-------|
| 1 | **LOW** | Real Telegram **chat ID** (`59...<redacted>`, 10 digits) + bot username `@ub_trading_alerts_bot` | `docs/TOOLING_AND_INTEGRATIONS.md:70` — present in 87/91 commits |
| 2 | **INFO** | **Demo** MT5 login numbers + server names (no passwords) | `data/mt5_broker/_manifest.json` (IC 23009617), `PROJECT_STATE.md:118` (BlackBull 912225), `PROJECT_STATE.md:354`, `docs/DROUGHT_DEFENSE_PLAN.md:15,57`, `docs/VPS_PYTHON_DEPLOYMENT.md:42` (MEX 90478107), `liquidity_sweep_research/REPORT.md:60`, `research/RELATIVE_VALUE_FINDINGS.md:109` (Dukascopy) |

Why these are low/info, not critical:
- A chat ID alone cannot send or read messages — it only becomes abusable if the bot TOKEN also
  leaks (it has not). It is, however, your personal Telegram numeric ID (mild PII).
- MT5 **login numbers without passwords** are not credentials, and all are demo accounts. Standard
  practice is still to keep account numbers out of docs.

## What was verified clean (methods + depth)

- **Tracked files (499)**: regex sweep for Telegram token (`\d{8,10}:AA...`), `BEGIN ... PRIVATE`,
  `KEY/SECRET/TOKEN/PASSWORD =` assignments, Databento `db-...` and 32-hex FRED shapes, IPs,
  high-entropy strings. Only placeholders found (`.env.example`, docstrings in `notify.py`/`fred.py`).
- **Credential loading is done right**: `notify.py`, `fred.py`, `tools/watchdog.py` read from env
  vars / the gitignored `.env`. `src/execution/live_config.py`, `run_portfolio_live.py`,
  `START_ENGINE.bat`, the whole `VPS_Migration_Package/` (incl. README + templates) contain no
  login/password/token values.
- **History**: ALL 91 commits, all refs (`git rev-list --all`), per-revision `git grep` for every
  pattern above AND for the four **actual secret values** read from `.env` (exact-string match).
  Zero hits (the chat ID excepted, per finding #1). Every path ever tracked was also listed and
  name-filtered: only `.env.example` matches a sensitive name. Stash is empty. Coverage = 100% of
  history, not a sample.
- **Worktree sweep**: the real token/keys appear NOWHERE outside `.env` — not in `logs/`, not in
  `.claude/`, not in reports/HTML.

## Untracked-but-dangerous (what a careless `git add .` would capture)

Addable today (NOT ignored):
- `data/mt5_broker_blackbull/_manifest.json` — broker/server/login 912225 (demo, no password;
  same info already in PROJECT_STATE.md). CLAUDE.md says never commit this dir, but only the CSVs
  inside are protected (by the global `*.csv` rule) — the directory itself is NOT ignored.
- `VPS_Migration_Package/_deployed_backup_20260629/` — `.mq5.deployed` / `.ex5.deployed` files.
  No credentials inside (verified), but CLAUDE.md forbids committing the backup dir, and the
  `*.ex5` rule does NOT match `.ex5.deployed`.
- `CAPITAL_FLOORS_3D.html`, `research/breakout_runner/` — no secrets; harmless either way.

Properly protected (ignored, verified with `git check-ignore`):
- `.env` (the only file holding real secrets) — `*.env` rule, `!.env.example` carve-out.
- `setup_telegram.py` (writes personal creds), `logs/` + `*.log`, `.claude/*` except skills.

## .gitignore gaps (recommended additions)

```gitignore
# broker cache incl. its manifest (CLAUDE.md: never commit)
data/mt5_broker_blackbull/
# VPS deployed-backup snapshots (CLAUDE.md: never commit)
VPS_Migration_Package/_deployed_backup_*/
*.deployed
```

## Remediation steps (ranked)

1. **Redact the chat ID** in `docs/TOOLING_AND_INTEGRATIONS.md:70` -> "chat id: in `.env`".
   Optional: history rewrite with `git filter-repo --replace-text` (it sits in 87 commits) — for a
   private repo and a non-credential value this is OPTIONAL; do it only if the repo may ever go
   public or gain collaborators. Rewriting requires a force-push; only when the user asks.
2. **Add the .gitignore lines above** so a `git add .` can never capture the broker cache or VPS
   backups (this closes the only real "pushable" gap).
3. Optional hygiene: strip demo login numbers from the tracked docs/manifest, or accept them
   (demo, no passwords, private repo).
4. Keep the current pattern: all secrets in `.env` only; `.env.example` documents keys with
   placeholders. No env var / code changes needed — the loading pattern is already correct.
5. If the repo ever goes public: rotate the Telegram bot token first (cheap via @BotFather),
   regardless of the clean history — belt and braces.
