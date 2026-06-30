# VPS Deployment — Python engine (the live book)

Set-and-forget runbook for running the **Python brain + MT5 hands** on an always-on
Windows VPS. This is the live path (`run_portfolio_live.py`); the MQL5 EAs in
`VPS_Migration_Package/` are the **deprecated** path and are NOT used here.

> Why a VPS: a laptop sleeps/reboots; the sleeves (Carry/Friday/RV) have **no
> broker-side stop**, so they need the engine alive to manage them. One always-on
> box runs MT5 **and** Python together (they must be on the same machine — the
> bridge is local).

---

## 1. The box to buy

Pick for **uptime, not latency** — we trade H1/D1, so a few hundred ms of broker
latency is irrelevant. An **Australian region (Sydney/Melbourne)** is fine for the
strategy and gives you a snappy RDP session.

| Spec | Minimum | Comfortable |
|---|---|---|
| OS | Windows Server 2019/2022 | same |
| vCPU | 2 | 2–4 |
| RAM | 4 GB | 8 GB |
| Disk | 60 GB SSD/NVMe | 80 GB |
| Cost | ~$25–40/mo | |

**Providers:** managed forex VPS (easiest, MT5-tuned, Windows + support included) —
**Beeks** (premium/most reliable) or **ForexVPS.net** (value). Or mainstream cloud
with a Sydney region (cheaper, DIY Windows) — **Vultr Sydney** or **AWS Lightsail
(ap-southeast-2)**.

**Before paying:** ask MEX Atlantic *(1)* where the MT5 trade server is hosted and
*(2)* whether they offer a **free/discounted VPS** for a minimum balance or volume —
many brokers do, and you may not need to pay at all.

---

## 2. One-time setup (RDP into the VPS)

1. **Install MT5** (download from MEX Atlantic or MetaQuotes). Log into the demo:
   server `MEXAtlantic-Demo`, login `90478107`. Confirm it shows your ~$11.9K demo
   equity.
2. **MT5 → auto-start + stay logged in:**
   - Tools → Options → check **"Start MetaTrader 5 at Windows startup"** (or drop an
     MT5 shortcut in `shell:startup`). It reopens the last profile automatically.
   - Set the VPS to **auto-login to the Windows desktop** after a reboot — MT5's GUI
     needs an interactive session to run. (Forex-VPS providers usually preset this;
     on a raw cloud VM, configure Windows auto-logon.)
3. **Enable Algo Trading** — click the toolbar **Algo Trading** button so it's
   **green** (or Tools → Options → Expert Advisors → ✅ *Allow Algorithmic Trading*).
   This state **persists across restarts**. Without it the engine gets
   `retcode 10027 "AutoTrading disabled by client"` and nothing fills.
4. **Install Python** 3.12+ (64-bit). Tick "Add to PATH".
5. **Get the project on the VPS:**
   ```
   git clone https://github.com/yubaraj-mgr/cfd-portfolio-research.git
   cd cfd-portfolio-research
   ```
6. **Install dependencies:**
   ```
   pip install -r requirements.txt -r requirements-live.txt
   ```
7. **Fix the paths in the two .bat files** to the VPS locations:
   - `start_live.bat` → the `cd /d "..."` line (project folder on the VPS).
   - `research/diversifier/run_crude_stress_flag.bat` → `set PY=` (VPS python.exe)
     and `set PROJ=` (project folder).
8. **Credentials present?** Make sure `notify.py` (Telegram) and `fred.py` (FRED API
   key, used by the stress flag) have their keys/config on the VPS — copy whatever
   env/config they read on your laptop. (Telegram is optional but recommended for
   failure alerts; FRED is required for the Carry stress gate.)

---

## 3. Smoke test (before going live)

```
python run_portfolio_live.py --mode dry-run --once
```
Expect: `connected to MT5 ... MEXAtlantic-Demo`, `account ... demo=True`,
`evaluated all modules`, sleeve lines (Carry legs, RV z-scores) — and **nothing
sent**. If that's clean, the wiring is good.

Then one real cycle (Algo Trading must be green):
```
python run_portfolio_live.py --mode demo --once
```
Expect `ORDER_RESPONSE ... retcode=10009` (DONE) on any fills, then reconcile shows
the open positions under our magics. (Today that's the 4 carry legs.)

---

## 4. Make it auto-start (Task Scheduler)

Two scheduled tasks. The engine itself already auto-restarts on a crash (the loop in
`start_live.bat`) and is restart-safe (reads open positions back from MT5), and a
single-instance mutex prevents double-trading.

**Task A — the live engine (at logon):**
- Program/script: `C:\path\to\cfd-portfolio-research\start_live.bat`
- Trigger: **At log on** (of your user). Run only when logged on (MT5 GUI needs the
  desktop). Combined with Windows auto-logon, it comes back after every reboot.
- `start_live.bat` waits 60s for MT5 to be ready, then runs `--mode demo` in a
  restart loop.

**Task B — the daily Carry stress flag:**
- Program/script: `C:\path\to\...\research\diversifier\run_crude_stress_flag.bat`
- Trigger: **Daily**, ~07:00 (any time the market data is fresh). "Run whether logged
  on or not" is fine here (no GUI needed).
- If this stops running, Carry **fail-safes OFF** after 7 days (it won't open new
  carry — the conservative default), so this task keeps Carry alive.

---

## 5. Verify set-and-forget

1. **Reboot the VPS.** Confirm: Windows auto-logs-in → MT5 auto-opens + logs in +
   Algo Trading still green → `start_live.bat` fires (Task A) → engine connects and
   starts managing. Check `logs/live_portfolio_demo_*.log`.
2. **Check the heartbeat** in the log each new H1 bar (`new H1 bar closed ...`,
   `evaluated all modules ...`, sleeve lines).
3. **Confirm the flag updates** daily: `logs/crude_stress_flag.log` +
   `…\MetaQuotes\Terminal\Common\Files\crude_stress.flag`.
4. Leave it. The engine manages timeouts, sleeve entries/exits, and reconciles on
   restart automatically.

---

## Safety / facts to keep in mind
- **Demo-only gate:** `ALLOW_REAL_TRADING = False` and the engine **refuses any
  non-demo account**. Going to real money is a deliberate, separate change.
- **Single-symbol trades** carry broker-side SL/TP → protected even if the engine
  dies. **Sleeves** (Carry/Friday/RV) are engine-managed with no broker stop → engine
  uptime matters most for them (hence the alerts + auto-restart).
- **Risk note:** the book now sizes from the calibrated `MODULE_RISK_PCT` (live ==
  backtest) — meaningfully larger than the old map. Watch the first live days.
- **Capital floors:** Carry runs 4/5 pairs (GBPJPY < min lot) and XAU-WTI RV stays
  flat until ~$22K equity — both are safe, expected, and self-resolve as equity grows.
```
Python engine (brain) → MetaTrader5 pkg (bridge) → MT5 terminal (hands) → MEX broker
```
