"""
Shared pytest fixtures.

TELEGRAM MUTE (autouse): no test may EVER send a real Telegram alert. Live-engine code
paths (the builder-failure warning in portfolio_live._report_builder_failure, plus
fill/close/drawdown pings) route every message through src.execution.alerts, which sends
via the repo-root `notify` module bound as `alerts._notify`. Some tests exercise those
paths with partial data on purpose -- e.g. test_wti_emitted_by_evaluate runs the full
evaluate() on a WTI-only tmp dir, so every OTHER builder raises FileNotFoundError and
_report_builder_failure() would ping the real bot. That actually happened during a
`git push` pre-push run (2026-07-02) and spooked the user with a bogus "AUDJPY.a H1 not
found ... pytest-of-yubar" warning. Nulling `alerts._notify` makes every alert a no-op
(they all short-circuit when `_notify is None`), so the suite is silent by construction.
"""
import pytest


@pytest.fixture(autouse=True)
def _mute_telegram_alerts(monkeypatch):
    try:
        import src.execution.alerts as alerts
        monkeypatch.setattr(alerts, "_notify", None, raising=False)
    except Exception:
        pass
    # Belt-and-suspenders: if any code imports the notify module directly, stub its sender.
    try:
        import notify
        for attr in ("send", "drawdown_alert"):
            if hasattr(notify, attr):
                monkeypatch.setattr(notify, attr, lambda *a, **k: True)
    except Exception:
        pass
