import _overlapped
import asyncio
import ctypes
import os
from pathlib import Path
from time import sleep
from unittest.mock import Mock

import PIL.Image
import pytest
from System import EventArgs
from System.Drawing import Bitmap, Point
from System.Windows.Forms import Application, Cursor, ToolStripSeparator

import toga
from toga_winforms import _use_dotnet_core
from toga_winforms.keys import toga_to_winforms_key, winforms_to_toga_key
from toga_winforms.statusicons import CONTEXT_MENU_ATTR, MENU_ATTR

from .dialogs import DialogsMixin
from .probe import BaseProbe


class AppProbe(BaseProbe, DialogsMixin):
    supports_key = True
    supports_key_mod3 = False
    supports_current_window_assignment = True
    supports_dark_mode = True
    edit_menu_noop_enabled = False
    supports_psutil = True
    beep_delay = 0.1
    control_key = toga.Key.MOD_1

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.main_window = app.main_window
        # The Winforms Application class is a singleton instance
        assert self.app._impl.native == Application

    def change_appearance(self):
        # SystemEvents.UserPreferenceChanged is a static event that can't be raised
        # from outside, so call its handler directly.
        self.app._impl.winforms_UserPreferenceChanged(None, None)

    async def assert_event_loop_unregistering(self, loop):
        """Test that events can be unregistered."""
        event = _overlapped.CreateEvent(None, True, False, None)
        fut = loop._proactor.wait_for_handle(event, 10)
        fut.cancel()

        # Wait for the future to be removed from the unregistered list.
        await asyncio.sleep(0.2)
        assert len(loop._proactor._unregistered) == 0

    async def assert_event_loop_scheduling(self, loop):
        """Test that the event loop doesn't rescheduled wake-ups for the same event."""

        # Define a version of run_once_recurring that records the number of calls.
        mock = Mock()
        run_once_recurring = loop.run_once_recurring

        def run_once_recurring_mock(wake_time=None, mock=mock):
            mock()
            run_once_recurring()

        # Create a task so that len(loop._scheduled) == 1.
        async def wait_function():
            await asyncio.sleep(0.5)

        asyncio.create_task(wait_function())

        # A small sleep to ensure that the above task is scheduled.
        await asyncio.sleep(0.01)

        # Artificially run the event loop when len(loop._scheduled) == 1. These calls
        # shouldn't rescheduled wake-ups for the above task.
        for _ in range(100):
            loop.run_once_recurring()

        # Monkeypatch run_once_recurring to count the number of calls.
        loop.run_once_recurring = run_once_recurring_mock

        # Wait until *after* the above task is finished.
        await asyncio.sleep(0.6)

        # It's hard to estimate the call count, so use a generous buffer value.
        assert mock.call_count < 20

        # Restore the original run_once_recurring.
        loop.run_once_recurring = run_once_recurring

    async def assert_event_loop(self):
        loop = self.app.loop

        await self.assert_event_loop_unregistering(loop)

        await self.assert_event_loop_scheduling(loop)

    @property
    def _app_dir(self):
        base_dir = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        return base_dir / "Tiberius Yak/Toga Testbed"

    @property
    def config_path(self):
        return self._app_dir / "Config"

    @property
    def data_path(self):
        return self._app_dir / "Data"

    @property
    def cache_path(self):
        return self._app_dir / "Cache"

    @property
    def logs_path(self):
        return self._app_dir / "Logs"

    # The CI environment resolves user-space folders to the default names.
    @property
    def desktop_path(self):
        return Path.home() / "Desktop"

    @property
    def documents_path(self):
        return Path.home() / "Documents"

    @property
    def downloads_path(self):
        return Path.home() / "Downloads"

    @property
    def pictures_path(self):
        return Path.home() / "Pictures"

    @property
    def is_cursor_visible(self):
        # Despite what the documentation says, Cursor.Current never returns null in
        # Windows 10, whether the cursor is over the window or not.
        #
        # The following code is based on https://stackoverflow.com/a/12467292, but it
        # only works when the cursor is over the window.
        form = self.main_window._impl.native
        Cursor.Position = Point(
            form.Location.X + (form.Size.Width // 2),
            form.Location.Y + (form.Size.Height // 2),
        )

        # A small delay is apparently required for the new position to take effect.
        sleep(0.1)

        class POINT(ctypes.Structure):
            _fields_ = [
                ("x", ctypes.c_long),
                ("y", ctypes.c_long),
            ]

        class CURSORINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", ctypes.c_uint32),
                ("flags", ctypes.c_uint32),
                ("hCursor", ctypes.c_void_p),
                ("ptScreenPos", POINT),
            ]

        GetCursorInfo = ctypes.windll.user32.GetCursorInfo
        GetCursorInfo.argtypes = [ctypes.POINTER(CURSORINFO)]

        info = CURSORINFO()
        info.cbSize = ctypes.sizeof(info)
        if not GetCursorInfo(ctypes.byref(info)):
            raise RuntimeError("GetCursorInfo failed")

        # Visibility *should* be exposed by CursorInfo.flags; but in CI,
        # CursorInfo.flags returns 2 ("the system is not drawing the cursor
        # because the user is providing input through touch or pen instead of
        # the mouse"). In that case, we have to fall back to the backend's
        # boolean representation, because there doesn't appear to be any
        # more reliable mechanism for determining cursor state.
        if info.flags == 2:
            return self.app._impl._cursor_visible
        else:
            return info.flags == 1

    def unhide(self):
        pytest.xfail("This platform doesn't have an app level unhide.")

    def assert_app_icon(self, icon):
        for window in self.app.windows:
            # We have no real way to check we've got the right icon; use pixel peeping
            # as a guess. Construct a PIL image from the current icon.
            img = toga.Image(
                Bitmap.FromHicon(window._impl.native.Icon.Handle)
            ).as_format(PIL.Image.Image)

            if icon:
                # The explicit alt icon has blue background, with green at a point 1/3
                # into the image
                assert img.getpixel((5, 5)) == (211, 230, 245, 255)
                mid_color = img.getpixel((img.size[0] // 3, img.size[1] // 3))
                assert mid_color == (0, 204, 9, 255)
            else:
                # The default icon is transparent background, and brown in the center.
                assert img.getpixel((5, 5))[3] == 0
                mid_color = img.getpixel((img.size[0] // 2, img.size[1] // 2))
                assert mid_color == (130, 100, 57, 255)

    def _menu_item(self, path):
        item = self.main_window._impl.native.MainMenuStrip
        for i, label in enumerate(path):
            children = getattr(item, "Items" if i == 0 else "DropDownItems")
            child_labels = [child.Text for child in children]
            try:
                child_index = child_labels.index(label)
            except ValueError:
                raise AssertionError(
                    f"no item named {path[: i + 1]}; options are {child_labels}"
                ) from None
            item = children[child_index]

        return item

    def _activate_menu_item(self, path):
        self._menu_item(path).OnClick(EventArgs.Empty)

    def activate_menu_hide(self):
        pytest.xfail("This platform doesn't present a app level hide option in menu.")

    def activate_menu_exit(self):
        self._activate_menu_item(["File", "Exit"])

    def activate_menu_about(self):
        self._activate_menu_item(["Help", "About Toga Testbed"])

    async def close_about_dialog(self):
        await self.type_character("\n")

    def activate_menu_visit_homepage(self):
        self._activate_menu_item(["Help", "Visit homepage"])

    def assert_dialog_in_focus(self, dialog):
        active_window_handle = ctypes.windll.user32.GetForegroundWindow()
        # The window class name for dialog boxes is "#32770":
        # https://learn.microsoft.com/en-us/windows/win32/winauto/dialog-box
        expected_dialog_handle = ctypes.windll.user32.FindWindowW(
            "#32770", dialog._impl.title
        )
        assert expected_dialog_handle == active_window_handle, (
            "The dialog is not in focus"
        )

    def assert_menu_item(self, path, *, enabled=True):
        item = self._menu_item(path)
        assert item.Enabled == enabled

        # Check some special cases of menu shortcuts
        try:
            shortcut = {
                ("Other", "Full command"): "Ctrl+1",
                ("Other", "Submenu1", "Disabled"): None,
                ("Commands", "No Tooltip"): "Ctrl+Down",
                ("Commands", "Sectioned"): "Ctrl+Space",
            }[tuple(path)]
        except KeyError:
            pass
        else:
            assert item.ShortcutKeyDisplayString == shortcut

    def assert_menu_order(self, path, expected):
        menu = self._menu_item(path)

        assert len(menu.DropDownItems) == len(expected)
        for item, title in zip(menu.DropDownItems, expected, strict=False):
            if title == "---":
                assert isinstance(item, ToolStripSeparator)
            else:
                assert item.Text == title

    def assert_system_menus(self):
        self.assert_menu_item(["File", "New Example Document"], enabled=True)
        self.assert_menu_item(["File", "New Read-only Document"], enabled=True)
        self.assert_menu_item(["File", "Open..."], enabled=True)
        self.assert_menu_item(["File", "Save"], enabled=True)
        self.assert_menu_item(["File", "Save As..."], enabled=True)
        self.assert_menu_item(["File", "Save All"], enabled=True)
        self.assert_menu_item(["File", "Preferences"], enabled=False)
        self.assert_menu_item(["File", "Exit"])

        self.assert_menu_item(["Help", "Visit homepage"])
        self.assert_menu_item(["Help", "About Toga Testbed"])

    def activate_menu_close_window(self):
        pytest.xfail("This platform doesn't have a window management menu")

    def activate_menu_close_all_windows(self):
        pytest.xfail("This platform doesn't have a window management menu")

    def activate_menu_minimize(self):
        pytest.xfail("This platform doesn't have a window management menu")

    def keystroke(self, combination):
        return winforms_to_toga_key(toga_to_winforms_key(combination))

    async def restore_standard_app(self):
        # No special handling needed to restore standard app.
        await self.redraw("Restore to standard app")

    async def open_initial_document(self, monkeypatch, document_path):
        pytest.xfail("Winforms doesn't require initial document support")

    def open_document_by_drag(self, document_path):
        pytest.xfail("Winforms doesn't support opening documents by drag")

    def has_status_icon(self, status_icon):
        return status_icon._impl.native is not None

    def status_menu_items(self, status_icon):
        context_menu_strip = getattr(status_icon._impl.native, CONTEXT_MENU_ATTR)
        if context_menu_strip:
            return [
                {
                    # .NET Core returns "" for separator text
                    "" if _use_dotnet_core else "-": "---",
                    "About Toga Testbed": "**ABOUT**",
                    "Exit": "**EXIT**",
                }.get(str(item.Text), str(item.Text))
                for item in getattr(context_menu_strip, MENU_ATTR)
            ]
        else:
            # It's a button status item
            return None

    def activate_status_icon_button(self, item_id):
        # Winforms doesn't provide an OnClick to trigger clicks, so we have to fake it
        # at the level of the impl.
        self.app.status_icons[item_id]._impl.winforms_click(
            self.app.status_icons[item_id]._impl.native,
            EventArgs.Empty,
        )

    def activate_status_menu_item(self, item_id, title):
        menu = getattr(self.app.status_icons[item_id]._impl.native, CONTEXT_MENU_ATTR)
        item = {item.Text: item for item in getattr(menu, MENU_ATTR)}[title]
        item.OnClick(EventArgs.Empty)
