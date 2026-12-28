import asyncio

import pytest

import toga
from toga.constants import PushDelivery
from toga_dummy.utils import (
    EventLog,
    assert_action_not_performed,
    assert_action_performed,
)


async def test_register(app):
    """Registering asks for notification permission the first time, and returns the
    token. A failed registration can be tried again, without asking again."""
    push = app.push
    first = push.register()
    await asyncio.sleep(0)
    assert_action_performed(app.alarms, "request permission")
    assert_action_performed(push, "register")

    push._impl.simulate_registration_failed("No network")
    with pytest.raises(RuntimeError, match=r"No network"):
        await first
    assert push.token is None

    EventLog.reset()
    second = push.register()
    await asyncio.sleep(0)
    assert_action_not_performed(app.alarms, "request permission")
    assert_action_performed(push, "register")

    push._impl.simulate_registered("device-token")
    assert await second == "device-token"
    assert push.token == "device-token"


async def test_received(app, capsys):
    """A push message is delivered to App.on_push, which logs it by default."""
    app.push._impl.simulate_received(
        toga.PushMessage(data={"chat": "42"}), PushDelivery.RECEIVED
    )

    assert "Push message received (RECEIVED)" in capsys.readouterr().out


async def test_constructor_handler(monkeypatch, tmp_path):
    """App.on_push can be set in the App constructor."""
    monkeypatch.setenv("TOGA_DUMMY_HOME", str(tmp_path))
    received = []
    app = toga.App(
        "Test App",
        "org.beeware.toga.test-app",
        startup=lambda app: toga.Box(),
        on_push=lambda service, **kwargs: received.append((service, kwargs)),
    )
    message = toga.PushMessage(toga.Notification("Hello"), {"chat": "42"})

    app.push._impl.simulate_received(message, PushDelivery.ACTIVATED)

    assert received == [
        (app.push, {"message": message, "delivery": PushDelivery.ACTIVATED})
    ]
