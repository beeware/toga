import asyncio
import warnings
from typing import ClassVar

from android.content import Context
from android.graphics.drawable import BitmapDrawable
from android.media import RingtoneManager
from android.os import Build
from android.util import TypedValue
from android.view import Menu, MenuItem
from androidx.activity import OnBackPressedDispatcherKt
from androidx.core.content import ContextCompat
from androidx.core.util import Consumer
from java import dynamic_proxy
from kotlin import Unit
from kotlin.jvm.functions import Function1
from org.beeware.android import IPythonApp, MainActivity

try:
    from com.google.android.material import R as MaterialR
except ImportError:  # pragma: no cover
    # If you've got an older project that doesn't include the Material library,
    # this import will fail. We can't validate that in CI, so it's marked no cover
    MaterialR = None

import toga
from toga.command import Group, Separator
from toga.constants import PushDelivery
from toga.dialogs import InfoDialog
from toga_android.libs.webbrowser import register_webbrowser

from .libs import events
from .screens import Screen as ScreenImpl
from .services.alarms import ALARM_ID_EXTRA, ANSWERED_EXTRA
from .services.push import MESSAGE_ID_EXTRA, received_message, tapped_message


class TogaApp(dynamic_proxy(IPythonApp)):
    last_requestcode = -1  # A unique ID for native background requests
    running_intents: ClassVar[dict] = {}  # currently running Intents
    permission_requests: ClassVar[dict] = {}  # outstanding permission requests
    menuitem_mapping: ClassVar[dict] = {}  # maps menuitems to commands

    def __init__(self, app):
        super().__init__()
        self._impl = app
        MainActivity.setPythonApp(self)
        self.native = MainActivity.singletonThis
        print("Python app launched & stored in Android Activity class")

    def onCreate(self):
        self._impl.android_onCreate()

    def onStart(self):
        self._impl.android_onStart()

    def onResume(self):  # pragma: no cover
        self._impl.interface.alarms._became_active()
        self._impl.android_onResume()

    def onPause(self):  # pragma: no cover
        self._impl.android_onPause()

    def onStop(self):
        # An alarm that comes due from now on waits for the user to tap its
        # notification, or return to the app. This also stops the alarm timer before
        # Android recreates the activity (for example, when dark mode is turned on).
        # That creates a new app in the same process, and the old app mustn't deliver
        # alarms the new app has since changed.
        self._impl.interface.alarms._entered_background()
        self._impl.android_onStop()

    def onDestroy(self):  # pragma: no cover
        self._impl.android_onDestroy()

    def onRestart(self):  # pragma: no cover
        self._impl.android_onRestart()

    def onTopResumedActivityChanged(self, isTopResumedActivity):  # pragma: no cover
        self._impl.android_onTopResumedActivityChanged(isTopResumedActivity)

    def onActivityResult(self, requestCode, resultCode, resultData):
        print(f"Toga app: onActivityResult {requestCode=} {resultCode=} {resultData=}")
        try:
            # Retrieve the completion callback; if non-none, invoke it.
            callback = self.running_intents.pop(requestCode)
            # In theory, the callback can be empty; however, we don't
            # have any practical use for this at present, so the branch
            # is marked no-cover
            if callback:  # pragma: no branch
                callback(resultCode, resultData)
        except KeyError:  # pragma: no cover
            # This shouldn't happen; we shouldn't get notified of an
            # intent that we didn't start
            print(f"No intent matching request code {requestCode}")

    def onRequestPermissionsResult(self, requestCode, permissions, grantResults):
        print(
            f"Toga app: onRequestPermissionsResult "
            f"{requestCode=} {permissions=} {grantResults=}"
        )
        try:
            # Retrieve the completion callback and invoke it.
            callback = self.permission_requests.pop(requestCode)
            callback(permissions, grantResults)
        except KeyError:  # pragma: no cover
            # This shouldn't happen; we shouldn't get notified of an
            # permission that we didn't request.
            print(f"No permission request matching request code {requestCode}")

    def onConfigurationChanged(self, new_config):  # pragma: no cover
        self._impl.android_onConfigurationChanged(new_config)

    def onPushRegistered(self, id):
        # PushService calls this with the app's Firebase installation ID.
        self._impl.interface.push._registered(id)

    def onPushRegistrationFailed(self, message):
        self._impl.interface.push._registration_failed(
            RuntimeError(f"Unable to register for push messages ({message})")
        )

    def onPush(self, title, body, data):
        # PushService calls this when a push message arrives while the app is in the
        # foreground.
        self._impl.interface.push._received(
            received_message(title, body, data), PushDelivery.RECEIVED
        )

    def onOptionsItemSelected(self, menuitem):
        itemid = menuitem.getItemId()
        if itemid == Menu.NONE:
            # This method also fires when opening submenus
            return False
        else:
            self.menuitem_mapping[itemid].action()
            return True

    def onPrepareOptionsMenu(self, menu):
        # If the main window doesn't have a toolbar, there's no preparation required;
        # this is a simple main window, which can't have commands. This can't be
        # validated in the testbed, so it's marked no-cover.
        if not hasattr(self._impl.interface.main_window, "toolbar"):
            return False  # pragma: no cover

        menu.clear()
        itemid = 1  # 0 is the same as Menu.NONE.
        groupid = 1
        menulist = {}  # dictionary with all menus
        self.menuitem_mapping.clear()

        # create option menu
        for cmd in self._impl.interface.commands:
            if isinstance(cmd, Separator):
                groupid += 1
                continue

            # Toolbar commands are added below.
            if cmd in self._impl.interface.main_window.toolbar:
                continue

            try:
                # Find the menu representing the group for this command
                menugroup = menulist[cmd.group.key]
            except KeyError:
                # Menu doesn't exist yet; create it.
                parentmenu = menu
                groupkey = ()
                # Iterate over the full key, creating submenus as needed
                for section, order, text in cmd.group.key:
                    groupkey += ((section, order, text),)
                    try:
                        menugroup = menulist[groupkey]
                    except KeyError:
                        if len(groupkey) == 1 and text == Group.COMMANDS.text:
                            # Add this group directly to the top-level menu
                            menulist[groupkey] = menu
                            menugroup = menu
                        else:
                            # Add all other groups as submenus
                            menugroup = parentmenu.addSubMenu(
                                groupid, Menu.NONE, Menu.NONE, text
                            )
                            menulist[groupkey] = menugroup
                    parentmenu = menugroup

            # Create menu item
            menuitem = menugroup.add(groupid, itemid, Menu.NONE, cmd.text)
            menuitem.setShowAsActionFlags(MenuItem.SHOW_AS_ACTION_NEVER)
            menuitem.setEnabled(cmd.enabled)
            self.menuitem_mapping[itemid] = cmd
            itemid += 1

        # Create toolbar actions
        if self._impl.interface.main_window:  # pragma: no branch
            prev_group = None
            for cmd in self._impl.interface.main_window.toolbar:
                if isinstance(cmd, Separator):
                    groupid += 1
                    prev_group = None
                    continue

                # A change in group requires adding a toolbar separator
                if prev_group is not None and cmd.group != prev_group:
                    groupid += 1
                    prev_group = None
                else:
                    prev_group = cmd.group

                # Add a menu item for the toolbar command
                menuitem = menu.add(groupid, itemid, Menu.NONE, cmd.text)
                # SHOW_AS_ACTION_IF_ROOM is too conservative, showing only 2 items on
                # a medium-size screen in portrait.
                menuitem.setShowAsActionFlags(MenuItem.SHOW_AS_ACTION_ALWAYS)
                menuitem.setEnabled(cmd.enabled)
                if cmd.icon:
                    menuitem.setIcon(
                        BitmapDrawable(
                            self.native.getResources(), cmd.icon._impl.native
                        )
                    )
                self.menuitem_mapping[itemid] = cmd
                itemid += 1

        # Display the menu.
        return True


class BackPressedHandler(dynamic_proxy(Function1)):
    # OnBackPressedCallback is an abstract class, which can't be subclassed with
    # dynamic_proxy; AndroidX's Kotlin addCallback() helper wraps a Function1
    # (an interface) in a concrete OnBackPressedCallback instead.
    def __init__(self, impl):
        super().__init__()
        self.impl = impl

    def invoke(self, callback):
        self.impl.android_handleOnBackPressed()
        return Unit.INSTANCE


class NewIntentListener(dynamic_proxy(Consumer)):
    def __init__(self, impl):
        super().__init__()
        self.impl = impl

    def accept(self, intent):
        self.impl._handle_intent(intent)


class App:
    # Android apps exit when the last window is closed
    CLOSE_ON_LAST_WINDOW = True
    # Android doesn't have command line handling;
    # but saying it does shortcuts the default handling
    HANDLES_COMMAND_LINE = True

    def __init__(self, interface):
        self.interface = interface
        self.interface._impl = self
        self._listener = None
        self._exiting_presentation = False

        self.loop = events.AndroidEventLoop()

        register_webbrowser()

    @property
    def native(self):
        return self._listener.native if self._listener else None

    def create(self):
        # The `_listener` listens for activity event callbacks. For simplicity,
        # the app's `.native` is the listener's native Java class.
        self._listener = TogaApp(self)

        # Keep the system font scale, so that a change to it can be detected.
        self._font_scale = self.native.getResources().getConfiguration().fontScale

        # Register a back callback, disabled by default, so the system's default
        # Back behavior is unchanged until the app enables it.
        self.back_callback = OnBackPressedDispatcherKt.addCallback(
            self.native.getOnBackPressedDispatcher(),
            self.native,
            False,
            BackPressedHandler(self),
        )

        # The testbed uses a single theme, so only one side of this check can be
        # covered in CI.
        if self._uses_material2_theme():  # pragma: no cover
            # Toga's Android widgets are designed for Material 3 themes, and Material 2
            # themes aren't supported. It's been done for compatibility (2026-11-29).
            warnings.warn(
                "Material 2 themes aren't supported. Set `base_theme` in your app's "
                "Android configuration to a Material 3 theme, such as "
                '"Theme.Material3.DayNight".',
                FutureWarning,
                stacklevel=2,
            )

        # Call user code to populate the main window
        self.interface._startup()

        # A tap on an alarm's or push message's notification opens MainActivity with
        # the alarm's or message's ID. If the app is running, the intent arrives
        # through this listener; otherwise, it's the intent that launched the app.
        self.native.addOnNewIntentListener(NewIntentListener(self))
        self._handle_intent(self.native.getIntent())

    def _handle_intent(self, intent):
        # Don't deliver the same tap again if the activity is recreated.
        if (id := intent.getStringExtra(ALARM_ID_EXTRA)) is not None:
            intent.removeExtra(ALARM_ID_EXTRA)
            if intent.getBooleanExtra(ANSWERED_EXTRA, False):
                self.interface.alarms._impl.answer(id)
            self.interface.alarms._activated(id)
        elif intent.hasExtra(MESSAGE_ID_EXTRA):
            message = tapped_message(intent)
            intent.removeExtra(MESSAGE_ID_EXTRA)
            self.interface.push._received(message, PushDelivery.ACTIVATED)

    def _uses_material2_theme(self):
        # Material 2 themes set `isMaterialTheme`; Material 3 themes inherit it, and
        # also set `isMaterial3Theme`.
        def theme_flag(attr):
            value = TypedValue()
            theme = self.native.getTheme()
            return theme.resolveAttribute(attr, value, True) and value.data != 0

        return (
            MaterialR is not None
            and theme_flag(MaterialR.attr.isMaterialTheme)
            and not theme_flag(MaterialR.attr.isMaterial3Theme)
        )

    ######################################################################
    # Platform-specific app lifecycle hooks
    ######################################################################

    def android_onCreate(self):
        """Invoked by `onCreate()`. No-op by default."""

    def android_onStart(self):
        """Invoked by `onStart()`. By default, this triggers `on_show` on the
        current window."""
        self.interface.current_window.on_show()

    def android_onRestart(self):
        """Invoked by `onRestart()`. No-op by default."""

    def android_onResume(self):  # pragma: no cover
        """Invoked by `onResume()`. On Android versions before 10 (API level 29),
        this triggers `on_gain_focus` on the current window by default."""
        # onTopResumedActivityChanged is not available on android versions less than Q
        # (API level 29). onResume is the best indicator for the gain input focus event.
        # https://developer.android.com/reference/android/app/Activity#onWindowFocusChanged(boolean):~:text=If%20the%20intent,the%20best%20indicator.
        if Build.VERSION.SDK_INT < 29:
            self.interface.current_window.on_gain_focus()

    def android_onPause(self):  # pragma: no cover
        """Invoked by `onPause()`. On Android versions before 10 (API level 29),
        this triggers `on_lose_focus` on the current window by default."""
        # onTopResumedActivityChanged is not available on android versions less than Q
        # (API level 29). onPause is the best indicator for the lost input focus event.
        if Build.VERSION.SDK_INT < 29:
            self.interface.current_window.on_lose_focus()

    def android_onStop(self):  # pragma: no cover
        """Invoked by `onStop()`. By default, this triggers `on_hide` on the
        current window."""
        self.interface.current_window.on_hide()

    def android_onDestroy(self):
        """Invoked by `onDestroy()`. No-op by default."""

    def android_onTopResumedActivityChanged(
        self, isTopResumedActivity
    ):  # pragma: no cover
        """Invoked by `onTopResumedActivityChanged()`. By default, this triggers
        `on_gain_focus` or `on_lose_focus` on the current window."""
        if isTopResumedActivity:
            self.interface.current_window.on_gain_focus()
        else:
            self.interface.current_window.on_lose_focus()

    def android_onConfigurationChanged(self, new_config):
        """Invoked by `onConfigurationChanged()`. By default, if the system font scale
        has changed, this reapplies every widget's font at the new scale."""
        # The testbed can only simulate font scale changes, not other configuration
        # changes such as rotation, so it can't cover the case where this is false.
        if new_config.fontScale != self._font_scale:  # pragma: no branch
            self._font_scale = new_config.fontScale
            # Font sizes are converted to pixels when they're applied, so reapply every
            # widget's font; this also refreshes the layout.
            for widget in self.interface.widgets:
                widget.style.apply("font_size")

    def android_handleOnBackPressed(self):
        """Invoked by `handleOnBackPressed()` on `back_callback`, when the user
        presses Back while that callback is enabled. No-op by default."""

    ######################################################################
    # Commands and menus
    ######################################################################

    def create_standard_commands(self):
        pass

    def create_menus(self):
        # Menu items are configured as part of onPrepareOptionsMenu; trigger that
        # handler.
        self.native.invalidateOptionsMenu()

    ######################################################################
    # App lifecycle
    ######################################################################

    def exit(self):
        pass  # pragma: no cover

    def main_loop(self):
        # In order to support user asyncio code, start the Python/Android cooperative
        # event loop.
        self.loop.run_forever_cooperatively()

        # On Android, Toga UI integrates automatically into the main Android event loop
        # by virtue of the Android Activity system.
        self.create()

    def set_icon(self, icon):
        # Android apps don't have runtime icons, so this can't be invoked
        pass  # pragma: no cover

    def set_main_window(self, window):
        if window is None or window == toga.App.BACKGROUND:
            raise ValueError("Apps without main windows are not supported on Android")
        else:
            # The default layout of an Android app includes a titlebar; a simple App
            # then hides that titlebar. We know what type of app we have when the main
            # window is set.
            self.interface.main_window._impl.configure_titlebar()

    ######################################################################
    # App resources
    ######################################################################

    def get_screens(self):
        context = self.native.getApplicationContext()
        display_manager = context.getSystemService(Context.DISPLAY_SERVICE)
        screen_list = display_manager.getDisplays()
        return [ScreenImpl(self, screen) for screen in screen_list]

    ######################################################################
    # App state
    ######################################################################

    def get_dark_mode_state(self):
        # https://developer.android.com/reference/android/content/res/Configuration#UI_MODE_NIGHT_MASK
        config = self.native.getResources().getConfiguration()
        in_dark_mode = (
            config.uiMode & config.UI_MODE_NIGHT_MASK == config.UI_MODE_NIGHT_YES
        )
        return in_dark_mode

    def get_high_contrast_state(self):
        # UiModeManager.getContrast() was added in API level 34. It returns a value
        # from -1 to 1, where 0 is the default; any increase (the Medium or High
        # contrast setting) counts as high contrast.
        # https://developer.android.com/reference/android/app/UiModeManager#getContrast()
        if Build.VERSION.SDK_INT >= 34:  # pragma: no cover
            ui_mode_manager = self.native.getSystemService(Context.UI_MODE_SERVICE)
            return ui_mode_manager.getContrast() > 0
        return None

    ######################################################################
    # App capabilities
    ######################################################################

    def beep(self):
        uri = RingtoneManager.getActualDefaultRingtoneUri(
            self.native.getApplicationContext(), RingtoneManager.TYPE_NOTIFICATION
        )
        ringtone = RingtoneManager.getRingtone(self.native.getApplicationContext(), uri)
        ringtone.play()

    def show_about_dialog(self):
        message_parts = []
        if self.interface.version is not None:
            message_parts.append(
                f"{self.interface.formal_name} v{self.interface.version}"
            )
        else:
            message_parts.append(self.interface.formal_name)

        if self.interface.author is not None:
            message_parts.append(f"Author: {self.interface.author}")
        if self.interface.description is not None:
            message_parts.append(f"\n{self.interface.description}")

        # Create and show an info dialog as the about dialog.
        # We don't care about the response.
        asyncio.create_task(
            self.interface.dialog(
                InfoDialog(
                    f"About {self.interface.formal_name}",
                    "\n".join(message_parts),
                )
            )
        )

    ######################################################################
    # Cursor control
    ######################################################################

    def hide_cursor(self):
        pass

    def show_cursor(self):
        pass

    ######################################################################
    # Window control
    ######################################################################

    def get_current_window(self):
        return self.interface.main_window._impl

    def set_current_window(self, window):
        pass

    ######################################################################
    # Platform-specific APIs
    ######################################################################

    def _native_startActivityForResult(
        self, activity, code, *options
    ):  # pragma: no cover
        # A wrapper around the native method so that it can be mocked during testing.
        self.native.startActivityForResult(activity, code, *options)

    def start_activity(self, activity, *options, on_complete=None):
        """Start a native Android activity.

        :param activity: The Intent/Activity to start
        :param options: Any additional arguments to pass to the native
            ``startActivityForResult`` call.
        :param on_complete: The callback to invoke when the activity
            completes. The callback will be invoked with 2 arguments:
            the result code, and the result data.
        """
        self._listener.last_requestcode += 1
        code = self._listener.last_requestcode

        self._listener.running_intents[code] = on_complete

        self._native_startActivityForResult(activity, code, *options)

    def _native_checkSelfPermission(self, permission):  # pragma: no cover
        # A wrapper around the native method so that it can be mocked during testing.
        return ContextCompat.checkSelfPermission(
            self.native.getApplicationContext(), permission
        )

    def _native_requestPermissions(self, permissions, code):  # pragma: no cover
        # A wrapper around the native method so that it can be mocked during testing.
        self.native.requestPermissions(permissions, code)

    def request_permissions(self, permissions, on_complete):
        """Request a set of permissions from the user.

        :param permissions: The list of permissions to request.
        :param on_complete: The callback to invoke when the permission request
            completes. The callback will be invoked with 2 arguments: the list of
            permissions that were processed, and a second list of the same size,
            containing the grant status of each of those permissions.
        """
        self._listener.last_requestcode += 1
        code = self._listener.last_requestcode

        self._listener.permission_requests[code] = on_complete
        self._native_requestPermissions(permissions, code)
