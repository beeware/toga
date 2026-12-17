import asyncio
from threading import Event
from unittest.mock import Mock

import pytest

import toga
from toga.colors import REBECCAPURPLE
from toga.constants import WindowState
from toga.style import Pack

####################################################################################
# Mobile platform tests
####################################################################################
if toga.platform.current_platform not in {"iOS", "android"}:
    pytest.skip("Test is specific to mobile platforms", allow_module_level=True)


async def test_content_size(app, main_window, main_window_probe):
    """The content size doesn't spill outsize the viewable area."""

    box = toga.Box(style=Pack(background_color=REBECCAPURPLE))
    main_window.content = box

    await main_window_probe.redraw("Content is a box")

    # The overall layout has both the box, plus the top bar.
    assert main_window.screen.size.height >= (
        box.layout.content_height + main_window_probe.top_bar_height
    )
    # The box is the same width as the screen.
    assert main_window.screen.size.width == box.layout.content_width


async def test_show_hide_cursor(app):
    """The app cursor methods can be invoked"""
    # Invoke the methods to verify the endpoints exist. However, they're no-ops,
    # so there's nothing to test.
    app.show_cursor()
    app.hide_cursor()


async def test_presentation_mode(app, main_window, main_window_probe):
    """The app can enter into presentation mode"""
    if not main_window_probe.supports_presentation:
        pytest.xfail("This backend doesn't support presentation window state.")

    assert not app.in_presentation_mode
    assert main_window.state != WindowState.PRESENTATION

    # Enter presentation mode with main window via the app
    app.enter_presentation_mode({app.screens[0]: main_window})
    # Wait for window animation before assertion.
    await main_window_probe.wait_for_window(
        "Main window is in presentation mode", state=WindowState.PRESENTATION
    )

    assert app.in_presentation_mode
    assert main_window.state == WindowState.PRESENTATION

    # Exit presentation mode
    app.exit_presentation_mode()
    # Wait for window animation before assertion.
    await main_window_probe.wait_for_window(
        "Main window is no longer in presentation mode",
        state=WindowState.NORMAL,
    )

    assert not app.in_presentation_mode
    assert main_window.state == WindowState.NORMAL


async def test_current_window(app, app_probe, main_window, main_window_probe):
    """The current window can be retrieved"""
    assert app.current_window == main_window

    # Explicitly set the current window
    app.current_window = main_window
    await main_window_probe.wait_for_window("Main window is still current")
    assert app.current_window == main_window

    # When a dialog is in focus, app.current_window should return the
    # previously active window(main_window on mobile platforms).
    def test_current_window_in_presence_of_dialog(dialog):
        # But, the backend should be reporting that the dialog is in focus
        app_probe.assert_dialog_in_focus(dialog)

        # Accessing current_window in presence of dialog shouldn't raise any exceptions.
        _ = app.current_window

    # Test in presence of window modal dialog
    window_modal_info_dialog = toga.InfoDialog("Window Modal Dialog Info", "Some info")
    main_window_probe.setup_info_dialog_result(
        window_modal_info_dialog,
        pre_close_test_method=test_current_window_in_presence_of_dialog,
    )
    await main_window_probe.wait_for_window("Display window1 modal info dialog")
    await main_window.dialog(window_modal_info_dialog)

    # Test in presence of app modal dialog
    app_modal_info_dialog = toga.InfoDialog("App Modal Dialog Info", "Some info")
    app_probe.setup_info_dialog_result(
        app_modal_info_dialog,
        pre_close_test_method=test_current_window_in_presence_of_dialog,
    )
    await main_window_probe.wait_for_window("Display app modal info dialog")
    await app.dialog(app_modal_info_dialog)


async def test_app_lifecycle(app, app_probe):
    """Application lifecycle can be exercised"""
    app_probe.enter_background()
    await app_probe.redraw("App pre-background logic has been invoked")

    app_probe.enter_foreground()
    await app_probe.redraw("App restoration logic has been invoked")

    app_probe.terminate()
    await app_probe.redraw("App pre-termination logic has been invoked")


async def test_back_callback(app, monkeypatch):
    """On Android, Back can be routed to an overridable hook"""
    if toga.platform.current_platform != "android":
        pytest.skip("Back callback is specific to Android")

    hook = Mock()
    monkeypatch.setattr(app._impl, "android_handleOnBackPressed", hook)

    # The callback is disabled by default, so Back keeps its default behavior.
    assert not app._impl.back_callback.isEnabled()

    app._impl.back_callback.setEnabled(True)
    try:
        app._impl.native.getOnBackPressedDispatcher().onBackPressed()
    finally:
        app._impl.back_callback.setEnabled(False)

    hook.assert_called_once_with()


async def test_call_later_from_native_callback(app):
    """On Android, a native callback can schedule a timer on an idle event loop"""
    if toga.platform.current_platform != "android":
        pytest.skip("Waking the event loop from a native callback is Android-specific")

    called = Event()

    # Delay the native callback so that the event loop is idle when it runs.
    app.loop.android_interop.call_later(
        lambda: app.loop.call_later(0.1, called.set), 100
    )

    # Wait on another thread, because waiting on the event loop would wake it up,
    # causing the timer to run.
    assert await asyncio.to_thread(called.wait, 5)


async def test_device_rotation(app, app_probe):
    """App responds to device rotation"""
    app_probe.rotate()
    await app_probe.redraw("Device has been rotated")


async def test_resize_event_on_device_rotation(
    app, app_probe, main_window, main_window_probe
):
    """The on_resize() event is triggered when the device is rotated"""
    initial_size = main_window.size

    def check_new_size_on_resize(window):
        # On mobile platforms the emulator/simulator doesn't actually
        # rotate the device, so the size will remain unchanged.
        assert window.size == initial_size

    main_window_on_resize_handler = Mock()
    main_window_on_resize_handler.side_effect = check_new_size_on_resize
    main_window.on_resize = main_window_on_resize_handler

    app_probe.rotate()
    await app_probe.redraw("Device has been rotated")
    main_window_on_resize_handler.assert_called_with(main_window)


async def test_session_based_app(app):
    """A mobile app can't be turned into a session-based app"""
    with pytest.raises(
        ValueError,
        match=r"Apps without main windows are not supported on .*",
    ):
        app.main_window = None


async def test_background_app(app):
    """A mobile app can't be turned into a background app"""
    with pytest.raises(
        ValueError,
        match=r"Apps without main windows are not supported on .*",
    ):
        app.main_window = toga.App.BACKGROUND
