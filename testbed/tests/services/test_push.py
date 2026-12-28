from importlib import import_module
from unittest.mock import Mock

import pytest

import toga
from toga.constants import PushDelivery

if toga.platform.current_platform not in {"iOS", "android"}:
    pytest.skip(
        "Push messages are only implemented on mobile platforms",
        allow_module_level=True,
    )


@pytest.fixture
async def push_probe(monkeypatch, app, app_probe):
    # Registering asks for notification permission if the app doesn't have it.
    monkeypatch.setattr(app.alarms._impl, "has_permission", Mock(return_value=True))
    vars(app).pop("_push", None)
    module = import_module("tests_backend.services.push")
    yield module.PushProbe(monkeypatch, app_probe)
    vars(app).pop("_push", None)


async def test_register(app, push_probe):
    """Registering returns the token from the platform, or raises an error if the
    platform couldn't register the app."""
    failed = app.push.register()
    await push_probe.redraw(
        "App has asked to register", wait_for=lambda: push_probe.registrations == 1
    )
    push_probe.fail_registration("No network")
    with pytest.raises(RuntimeError, match=r"No network"):
        await failed

    registered = app.push.register()
    await push_probe.redraw(
        "App has asked to register again",
        wait_for=lambda: push_probe.registrations == 2,
    )
    token = push_probe.complete_registration()
    assert await registered == token
    assert app.push.token == token


@pytest.mark.parametrize("delivery", [PushDelivery.RECEIVED, PushDelivery.ACTIVATED])
async def test_message(monkeypatch, app, push_probe, delivery):
    """A push message reaches App.on_push, with its notification and data."""
    on_push = Mock()
    monkeypatch.setattr(app, "on_push", on_push)
    notification = toga.Notification("New message", "Hi from the server")

    push_probe.deliver(notification, {"chat_id": "42"}, delivery)

    if delivery == PushDelivery.ACTIVATED and not push_probe.taps_include_notification:
        notification = None
    on_push.assert_called_once_with(
        app.push,
        message=toga.PushMessage(notification, {"chat_id": "42"}),
        delivery=delivery,
    )
