"""Regression receipts for BlackBull's MT5 order-comment boundary."""

from types import SimpleNamespace

from src.execution.mt5_client import (
    MT5Client,
    MT5_COMMENT_MAX_CHARS,
    safe_order_comment,
)


_BLACKBULL_BINDING_MAX_CHARS = 29


class _Binding:
    TRADE_ACTION_DEAL = "DEAL"
    ORDER_TYPE_BUY = "BUY"
    ORDER_TYPE_SELL = "SELL"
    POSITION_TYPE_BUY = "BUY"
    ORDER_TIME_GTC = "GTC"

    def __init__(self):
        self.sent = []
        self._last_error = (1, "Success")

    def order_send(self, request):
        self.sent.append(request)
        if len(request.get("comment", "")) > _BLACKBULL_BINDING_MAX_CHARS:
            self._last_error = (-2, 'Invalid "comment" argument')
            return None
        self._last_error = (1, "Success")
        return "DONE"

    def last_error(self):
        return self._last_error


def _client():
    client = MT5Client.__new__(MT5Client)
    client.mt5 = _Binding()
    client.assert_send_safe = lambda: None
    return client


def test_final_send_boundary_caps_comment_without_mutating_frozen_request():
    raw_binding = _Binding()
    assert raw_binding.order_send({"comment": "x" * 29}) == "DONE"
    assert raw_binding.order_send({"comment": "x" * 30}) is None
    assert raw_binding.last_error() == (-2, 'Invalid "comment" argument')

    client = _client()
    original = {"action": "DEAL", "comment": "x" * 30}

    assert client.send(original) == "DONE"
    assert original["comment"] == "x" * 30
    assert client.mt5.sent[0]["comment"] == "x" * MT5_COMMENT_MAX_CHARS
    assert client.mt5.last_error() == (1, "Success")

    already_safe = {"action": "DEAL", "magic": 990007, "comment": "legacy-safe"}
    assert client.send(already_safe) == "DONE"
    assert client.mt5.sent[1] == already_safe

    commentless = {"action": "SLTP", "position": 7}
    assert client.send(commentless) == "DONE"
    assert client.mt5.sent[2] == commentless
    assert "comment" not in client.mt5.sent[2]


def test_safe_order_comment_preserves_29_and_truncates_30():
    assert safe_order_comment("a" * 29) == "a" * 29
    assert safe_order_comment("b" * 30) == "b" * 29
    assert safe_order_comment(None) == ""


def test_legacy_eurusd_timeout_close_is_broker_safe_before_send():
    client = _client()
    client.tick = lambda _symbol: SimpleNamespace(bid=1.1546, ask=1.1548)
    client.filling_mode_for = lambda _symbol: "IOC"
    position = SimpleNamespace(
        type=client.mt5.ORDER_TYPE_BUY,
        symbol="EURUSD",
        volume=0.66,
        ticket=123,
        magic=990007,
    )

    assert client.close_position(
        position, comment="timeout_EURUSD_MR_DipFade_Long",
    ) == "DONE"
    assert client.mt5.sent[0]["comment"] == "timeout_EURUSD_MR_DipFade_Lon"
    assert len(client.mt5.sent[0]["comment"]) == MT5_COMMENT_MAX_CHARS
