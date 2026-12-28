import shutil
from datetime import timedelta
from importlib import import_module

import pytest

import toga
from toga.constants import AlarmDelivery, NotificationLevel

if toga.platform.current_platform not in {"iOS", "android"}:
    pytest.skip(
        "Alarms are only implemented on mobile platforms", allow_module_level=True
    )

# Calls made to handler(), as (alarm ID, delivery).
calls = []


def handler(service, alarm, *, delivery, **kwargs):
    calls.append((alarm.id, delivery))


def reset_alarms(app):
    """Discard the alarms service and its saved alarms."""
    try:
        alarms = app._alarms
    except AttributeError:
        pass
    else:
        # Stop the in-app timer.
        alarms._entered_background()
        del app._alarms
    shutil.rmtree(app.paths.data / "toga", ignore_errors=True)


@pytest.fixture
async def alarms_probe(monkeypatch, app, app_probe):
    calls.clear()
    reset_alarms(app)
    module = import_module("tests_backend.services.alarms")
    probe = module.AlarmsProbe(monkeypatch, app_probe)
    yield probe
    reset_alarms(app)


async def test_schedule(app, alarms_probe):
    """Alarms are registered with the platform, at the highest notification level
    available, and can be cancelled."""
    alarms_probe.grant_permission()
    alarms_probe.grant_alarm_permission()

    alarm = app.alarms.schedule(
        timedelta(hours=1),
        notification=toga.Notification(
            "Tea", "Your tea is ready.", level=NotificationLevel.ALARM
        ),
    )
    passive = app.alarms.schedule(
        timedelta(hours=2),
        notification=toga.Notification("Quiet", level=NotificationLevel.PASSIVE),
    )
    plain = app.alarms.schedule(timedelta(hours=3))

    # Where the platform can't show alarms, Toga asks for that permission before
    # registering the alarms.
    await alarms_probe.redraw(
        "Alarms have been registered",
        wait_for=lambda: alarm.id in alarms_probe.registered(),
    )
    registered = alarms_probe.registered()
    assert registered[alarm.id] == {
        "time": pytest.approx(alarm.time.timestamp(), abs=1),
        "title": "Tea",
        "body": "Your tea is ready.",
        "level": "ALARM" if alarms_probe.supports_alarm_level else "TIME_SENSITIVE",
    }
    assert registered[passive.id] == {
        "time": pytest.approx(passive.time.timestamp(), abs=1),
        "title": "Quiet",
        "body": None,
        "level": "PASSIVE",
    }
    assert (plain.id in registered) == alarms_probe.registers_plain_alarms

    app.alarms.cancel(alarm)
    assert alarm.id not in alarms_probe.registered()


@pytest.mark.parametrize("allow", [True, False])
async def test_request_permission(app, alarms_probe, allow):
    """The user can grant or refuse permission to show notifications."""
    if allow:
        alarms_probe.allow_permission()

    assert await app.alarms.request_permission() == allow
    assert app.alarms.has_permission == allow


@pytest.mark.parametrize("allow", [True, False])
async def test_request_alarm_permission(app, alarms_probe, allow):
    """The user can grant or refuse permission to show alarms, where the platform
    can show them."""
    alarms_probe.allow_permission()
    if allow:
        alarms_probe.allow_alarm_permission()
    granted = allow and alarms_probe.supports_alarm_level

    assert await app.alarms.request_alarm_permission() == granted
    assert app.alarms.has_permission
    assert app.alarms.has_alarm_permission == granted


@pytest.mark.parametrize("level", [NotificationLevel.NORMAL, NotificationLevel.ALARM])
async def test_tap(app, alarms_probe, monkeypatch, level):
    """A tap on the notification of an alarm that came due while the app couldn't
    run code delivers the alarm as activated."""
    alarms_probe.grant_permission()
    alarms_probe.grant_alarm_permission()
    alarm = app.alarms.schedule(
        timedelta(seconds=1),
        on_alarm=handler,
        notification=toga.Notification("Tea", level=level),
    )

    # The app goes to the background, and the alarm comes due. Move the clock,
    # rather than waiting, so a real resume of the app can't deliver the alarm
    # before the tap arrives.
    app.alarms._entered_background()
    monkeypatch.setattr("toga.services.alarms._now", lambda: alarm.time)

    alarms_probe.tap(alarm.id)
    app.alarms._became_active()
    await alarms_probe.redraw("Alarm has been delivered", wait_for=lambda: calls)

    assert calls == [(alarm.id, AlarmDelivery.ACTIVATED)]


async def test_stop_ringing(app, alarms_probe):
    """The app can stop alarms that are ringing."""
    app.alarms.stop_ringing()
    alarms_probe.assert_ringing_stopped()


async def test_reuse_id(app, alarms_probe):
    """A new alarm can use the ID of an alarm that has already been delivered."""
    alarms_probe.grant_permission()
    tea = toga.Notification("Tea")
    app.alarms.schedule(
        timedelta(seconds=1), id="tea", on_alarm=handler, notification=tea
    )
    await alarms_probe.redraw(
        "Alarm has been delivered", delay=3, wait_for=lambda: calls
    )

    alarm = app.alarms.schedule(timedelta(hours=1), id="tea", notification=tea)

    assert alarms_probe.registered()["tea"]["time"] == pytest.approx(
        alarm.time.timestamp(), abs=1
    )


@pytest.mark.parametrize("reason", ["unsupported", "denied", "refused"])
async def test_cannot_ring(app, alarms_probe, reason):
    """If iOS can't ring an alarm, the alarm is shown as a notification instead."""
    if toga.platform.current_platform != "iOS":
        pytest.skip("Ringing alarms with AlarmKit is specific to iOS")
    alarms_probe.grant_permission()
    if reason == "unsupported":
        alarms_probe.remove_alarm_level()
    elif reason == "refused":
        alarms_probe.grant_alarm_permission()
        alarms_probe.refuse_alarms()
    # Otherwise, the user denies permission when they're asked.

    alarm = app.alarms.schedule(
        timedelta(hours=1),
        notification=toga.Notification(
            "Tea", "Your tea is ready.", level=NotificationLevel.ALARM
        ),
    )
    await alarms_probe.redraw(
        "Alarm has been registered as a notification",
        wait_for=lambda: (
            alarms_probe.registered().get(alarm.id, {}).get("level") == "TIME_SENSITIVE"
        ),
    )
    # There's nothing to stop, but the app can still ask.
    app.alarms.stop_ringing()

    app.alarms.cancel(alarm)
    assert alarm.id not in alarms_probe.registered()


async def test_fired(app, alarms_probe):
    """The platform can report that an alarm has come due while the app is
    running."""
    alarm = app.alarms.schedule(timedelta(hours=1), on_alarm=handler)

    alarms_probe.fire(alarm.id)
    await alarms_probe.redraw("Alarm has been delivered", wait_for=lambda: calls)

    assert calls == [(alarm.id, AlarmDelivery.ON_TIME)]


async def test_activity_stopped(app, alarms_probe):
    """When Android stops the app's activity, the in-app timer stops, so an alarm that
    comes due in the background waits for the user to tap its notification, or return
    to the app."""
    if toga.platform.current_platform != "android":
        pytest.skip("Activities are specific to Android")

    app.alarms.schedule(timedelta(hours=1))
    assert app.alarms._timer is not None

    app._impl._listener.onStop()
    assert app.alarms._timer is None


async def test_foreground_notification(app, alarms_probe):
    """A notification is shown even when the app is in the foreground."""
    assert alarms_probe.foreground_presentation() == {"banner", "list", "sound"}


async def test_pending_limit(app, alarms_probe):
    """A platform that limits pending notifications registers the soonest alarms,
    and tops up when an alarm is cancelled."""
    if alarms_probe.max_pending is None:
        pytest.skip("This platform doesn't limit pending notifications")
    alarms_probe.grant_permission()

    later = [
        app.alarms.schedule(
            timedelta(hours=hours), notification=toga.Notification("Tea")
        )
        for hours in range(2, alarms_probe.max_pending + 2)
    ]
    assert set(alarms_probe.registered()) == {alarm.id for alarm in later}

    # A sooner alarm pushes out the latest one.
    sooner = app.alarms.schedule(
        timedelta(hours=1), notification=toga.Notification("Tea")
    )
    assert set(alarms_probe.registered()) == {
        alarm.id for alarm in [sooner, *later[:-1]]
    }

    # Cancelling it brings the latest one back.
    app.alarms.cancel(sooner)
    assert set(alarms_probe.registered()) == {alarm.id for alarm in later}


async def test_unreadable_saved_alarms(app, alarms_probe):
    """If the saved alarms can't be read, the platform's registrations are removed."""
    if not alarms_probe.removes_orphans:
        pytest.skip("This platform can't list registered alarms")
    alarms_probe.grant_permission()
    path = app.paths.data / "toga/alarms.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not JSON", encoding="utf-8")

    assert len(app.alarms) == 0
    alarms_probe.assert_orphans_removed()
