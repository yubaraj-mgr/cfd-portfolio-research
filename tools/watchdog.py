#!/usr/bin/env python3
"""
Dead-man watchdog for the live engine (audit CRITICAL-4: the engine has died
silently with positions open — no alert exists for "the engine is dead" because
a dead process can't send one; this external check can).

Register (run once, from an elevated or normal prompt):
  schtasks /Create /F /TN "TradingEngineWatchdog" /SC MINUTE /MO 5 ^
    /TR "\"<python.exe>\" \"<repo>\tools\watchdog.py\""

Logic per run:
  heartbeat fresh (<300s)            -> healthy, exit silently
  heartbeat stale + engine RUNNING   -> Telegram "engine HUNG" (no auto-kill)
  heartbeat stale + engine DOWN      -> Telegram + relaunch detached + confirm

The heartbeat file is written by LivePortfolioEngine._beat() every poll (~30s).
ASCII-only output (cp1252 console).
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

HB = ROOT / "logs" / "engine_heartbeat.txt"
STATE = ROOT / "logs" / "watchdog_state.txt"
STALE_S = 300                      # 10 polls at 30s -> definitely wrong
ALERT_DEDUPE_S = 1800              # same-condition Telegram at most every 30 min
ENGINE_MARKER = "run_portfolio_live"
ENGINE_ARGS = ["run_portfolio_live.py", "--mode", "demo", "--poll", "30",
               "--shadow-ledger-dir", "logs/shadow_ledger_v2",
               "--shadow-ledger-rotate-monthly"]  # keep recording + rotation on watchdog relaunch


def send(msg, dedupe_key=None):
    """Telegram, best-effort. With dedupe_key, suppress repeats of the same
    condition within ALERT_DEDUPE_S (review finding: a hung engine used to mean
    a Telegram every 5 minutes forever)."""
    if dedupe_key:
        try:
            last = dict(ln.split("=", 1) for ln in STATE.read_text().splitlines() if "=" in ln)
        except OSError:
            last = {}
        if time.time() - float(last.get(dedupe_key, 0)) < ALERT_DEDUPE_S:
            return
        last[dedupe_key] = str(time.time())
        try:
            STATE.write_text("\n".join(f"{k}={v}" for k, v in last.items()))
        except OSError:
            pass
    try:
        import notify
        notify.send(msg, channel="ops")
    except Exception:
        pass                        # alerting must never crash the watchdog


def engine_running():
    try:
        # F8: require BOTH the script marker AND '--mode demo', so a concurrent dry-run
        # (run_portfolio_live.py --mode dry-run) is NOT mistaken for the live demo engine
        # (which would make the watchdog report HUNG instead of relaunching the dead demo).
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
             f"Where-Object {{ $_.CommandLine -like '*{ENGINE_MARKER}*' -and "
             "$_.CommandLine -like '*--mode*demo*' }} | "
             "Select-Object -ExpandProperty ProcessId"],
            capture_output=True, text=True, timeout=90).stdout.strip()
        return bool(out)
    except Exception:
        return False                # can't tell -> treat as down and let relaunch dedupe


def main():
    age = None
    if HB.exists():
        try:
            age = time.time() - float(HB.read_text().strip())
        except (ValueError, OSError):
            age = None

    if age is not None and age < STALE_S:
        return                                            # healthy

    age_txt = "missing" if age is None else f"{age:.0f}s old"
    if engine_running():
        send(f"WATCHDOG: engine process is RUNNING but its heartbeat is {age_txt} "
             f"— it may be HUNG. Check the machine.", dedupe_key="hung")
        return

    send(f"WATCHDOG: live engine is DOWN (heartbeat {age_txt}, no process). "
         f"Relaunching now...", dedupe_key="down")
    log = open(ROOT / "logs" / "watchdog_restart.log", "ab")
    DETACHED = 0x00000008 | 0x00000200      # DETACHED_PROCESS | NEW_PROCESS_GROUP
    subprocess.Popen([sys.executable, str(ROOT / ENGINE_ARGS[0])] + ENGINE_ARGS[1:],
                     cwd=str(ROOT), stdout=log, stderr=log, creationflags=DETACHED)
    time.sleep(45)
    if engine_running():
        send("WATCHDOG: relaunch SUCCEEDED — engine is back up (check the "
             "'engine online' ping for reconcile details).")   # success: always send
    else:
        send("WATCHDOG: relaunch FAILED — engine still down. "
             "Manual intervention needed NOW (open positions may be unmanaged).",
             dedupe_key="relaunch_failed")


if __name__ == "__main__":
    main()
