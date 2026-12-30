import asyncio
import gc
import socket
import weakref
from pathlib import Path
from types import SimpleNamespace

import pytest
from android import R
from org.beeware.android import MainActivity

from toga import Group
from toga_android.app import App

from .dialogs import DialogsMixin
from .probe import BaseProbe
from .window import WindowProbe


class AppProbe(BaseProbe, DialogsMixin):
    supports_key = False
    supports_dark_mode = True
    edit_menu_noop_enabled = False
    supports_psutil = False
    beep_delay = 0.1

    # Android doesn't have user-space folders.
    desktop_path = None
    documents_path = None
    downloads_path = None
    pictures_path = None

    def __init__(self, app):
        super().__init__(app)
        self.native = self.app._impl.native
        self.main_window_probe = WindowProbe(self.app, app.main_window)
        assert isinstance(self.native, MainActivity)

    def get_app_context(self):
        return self.native.getApplicationContext()

    @property
    def config_path(self):
        return Path(self.get_app_context().getFilesDir().getPath()) / "config"

    @property
    def data_path(self):
        return Path(self.get_app_context().getFilesDir().getPath()) / "data"

    @property
    def cache_path(self):
        return Path(self.get_app_context().getCacheDir().getPath())

    @property
    def logs_path(self):
        return Path(self.get_app_context().getFilesDir().getPath()) / "log"

    def assert_app_icon(self, icon):
        pytest.xfail("Android apps don't have app icons at runtime")

    def assert_dialog_in_focus(self, dialog):
        assert dialog._impl.native.isShowing() is True, "The dialog is not in focus"

    def _menu_item(self, path):
        menu = self.main_window_probe._native_menu()
        for i_path, label in enumerate(path):
            if i_path == 0 and label == Group.COMMANDS.text:
                continue

            for i_item in range(menu.size()):
                item = menu.getItem(i_item)
                assert not item.requestsActionButton()
                if item.getTitle() == label and not item.requiresActionButton():
                    break
            else:
                raise AssertionError(f"no item named {path[: i_path + 1]}")

            if i_path < len(path) - 1:
                # Simulate opening the submenu.
                assert self.native.onOptionsItemSelected(item) is False
                menu = item.getSubMenu()
                assert menu is not None

        return item

    def _activate_menu_item(self, path):
        assert self.native.onOptionsItemSelected(self._menu_item(path))

    def activate_menu_exit(self):
        pytest.xfail("This backend doesn't have an exit command")

    def activate_menu_about(self):
        self._activate_menu_item(["About Toga Testbed"])

    async def close_about_dialog(self):
        about_dialog = self.get_dialog_view()
        assert about_dialog is not None, "No about dialog displayed"
        await self.press_dialog_button(about_dialog, "OK")

    def activate_menu_visit_homepage(self):
        pytest.xfail("This backend doesn't have a visit homepage command")

    def assert_menu_item(self, path, *, enabled=True):
        assert self._menu_item(path).isEnabled() == enabled

    def assert_menu_order(self, path, expected):
        item = self._menu_item(path)
        menu = item.getSubMenu()

        # Android doesn't include separators, so we need to exclude separators from the
        # length check, and add an offset when a separator is expected.
        separator_offset = 0
        assert menu.size() == len([item for item in expected if item != "---"])
        for i, title in enumerate(expected):
            if title == "---":
                separator_offset += 1
            else:
                assert menu.getItem(i - separator_offset).getTitle() == title

    def assert_system_menus(self):
        self.assert_menu_item(["About Toga Testbed"])

    def activate_menu_close_window(self):
        pytest.xfail("This backend doesn't have a window management menu")

    def activate_menu_close_all_windows(self):
        pytest.xfail("This backend doesn't have a window management menu")

    def activate_menu_minimize(self):
        pytest.xfail("This backend doesn't have a window management menu")

    def enter_background(self):
        pytest.xfail(
            "This is possible (https://stackoverflow.com/a/7071289), but there's no "
            "easy way to bring it to the foreground again"
        )

    def enter_foreground(self):
        pytest.xfail("See enter_background")

    def terminate(self):
        pytest.xfail("Can't simulate this action without killing the app")

    def rotate(self):
        self.native.findViewById(
            R.id.content
        ).getViewTreeObserver().dispatchOnGlobalLayout()

    def has_status_icon(self, status_icon):
        pytest.xfail("Status icons not implemented on Android")

    def status_menu_items(self, status_icon):
        pytest.xfail("Status icons not implemented on Android")

    def activate_status_icon_button(self, item_id):
        pytest.xfail("Status icons not implemented on Android")

    def activate_status_menu_item(self, item_id, title):
        pytest.xfail("Status icons not implemented on Android")

    async def assert_event_loop(self):
        async def wait_for_children():
            try:
                await asyncio.gather(asyncio.sleep(60), asyncio.sleep(60))
            finally:
                await asyncio.create_task(asyncio.sleep(60))

        async def wait_during_cleanup():
            try:
                await asyncio.sleep(60)
            finally:
                # A task started during cleanup can have its own cleanup.
                await asyncio.create_task(wait_for_children())

        cleanup_turns = []

        async def stop_during_cleanup():
            try:
                await asyncio.sleep(60)
            finally:
                asyncio.get_running_loop().stop()
                # Keep the ready queue busy without waiting for a timer.
                for turn in range(10):
                    cleanup_turns.append(turn)
                    await asyncio.sleep(0)

        # Python 3.14+ won't run a task on a second loop from inside the test
        # task. Run these checks as a callback between tasks instead.
        loop = asyncio.get_running_loop()
        checked = loop.create_future()

        def check_shutdown():
            try:
                # A sleeping task needs only the first cancellation pass.
                self.assert_loop_shutdown(lambda: asyncio.sleep(60))
                self.assert_loop_shutdown(stop_during_cleanup)
                assert 0 < len(cleanup_turns) < 10
                self.assert_loop_shutdown(wait_for_children, stop_first=True)
                self.assert_loop_shutdown(wait_for_children)
                self.assert_loop_shutdown(wait_during_cleanup)
            except Exception as exc:
                checked.set_exception(exc)
            else:
                checked.set_result(None)

        loop.call_soon(check_shutdown)
        await checked

    def assert_loop_shutdown(self, coroutine, *, stop_first=False):
        # Simulate destroying a second activity without tearing down the testbed.
        app = App(SimpleNamespace())
        loop = app.loop
        previous_loop = asyncio.get_running_loop()
        loop.run_forever_cooperatively()
        try:
            task = loop.create_task(coroutine())
            # Let the task and any children go to sleep.
            loop.run_delayed_tasks()
            loop.run_delayed_tasks()
            assert not task.done()

            if stop_first:
                # A stop request must let the current batch finish. Android
                # can then destroy the activity with work still pending.
                running = []
                loop.call_soon(loop.stop)
                loop.call_soon(task.cancel)
                loop.call_soon(
                    lambda current: running.append(current.is_running()), loop
                )
                loop.run_delayed_tasks()
                assert running == [True]
                assert not loop.is_running()

            with socket.socket() as reader:
                loop.add_reader(reader, reader.recv, 1)
                app.android_onDestroy()
            assert task.cancelled()
            assert not asyncio.all_tasks(loop)
            assert loop.is_closed()
        finally:
            asyncio.events._set_running_loop(previous_loop)

        loop_ref = weakref.ref(loop)
        del task, loop, app
        gc.collect()
        assert loop_ref() is None
