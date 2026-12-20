import asyncio
import platform
import sys
from ctypes import c_void_p
from pathlib import Path

from packaging.version import Version
from rubicon.objc import (
    SEL,
    NSMutableDictionary,
    NSObject,
    objc_method,
    objc_property,
)
from rubicon.objc.eventloop import CocoaLifecycle, RubiconEventLoop

import toga
from toga.command import Command, Group, Separator
from toga.constants import WindowState
from toga.handlers import NativeHandler

from .command import Command as CommandImpl, submenu_for_group
from .libs import (
    NSAboutPanelOptionApplicationIcon,
    NSAboutPanelOptionApplicationName,
    NSAboutPanelOptionApplicationVersion,
    NSAboutPanelOptionVersion,
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSApplicationActivationPolicyRegular,
    NSBeep,
    NSBundle,
    NSCursor,
    NSMenu,
    NSMenuItem,
    NSPanel,
    NSScreen,
    NSTerminateNow,
    NSWorkspace,
    NSWorkspaceAccessibilityDisplayOptionsDidChangeNotification,
)
from .screens import Screen as ScreenImpl


class AppDelegate(NSObject):
    interface = objc_property(object, weak=True)
    impl = objc_property(object, weak=True)

    ######################################################################
    # App lifecycle
    ######################################################################
    @objc_method
    def applicationWillFinishLaunching_(self, notification):
        self.impl.cocoa_applicationWillFinishLaunching(notification)

    @objc_method
    def applicationDidFinishLaunching_(self, notification):
        self.impl.cocoa_applicationDidFinishLaunching(notification)

    @objc_method
    def applicationWillBecomeActive_(self, notification):
        self.impl.cocoa_applicationWillBecomeActive(notification)

    @objc_method
    def applicationDidBecomeActive_(self, notification):
        self.impl.cocoa_applicationDidBecomeActive(notification)

    @objc_method
    def applicationWillResignActive_(self, notification):
        self.impl.cocoa_applicationWillResignActive(notification)

    @objc_method
    def applicationDidResignActive_(self, notification):
        self.impl.cocoa_applicationDidResignActive(notification)

    @objc_method
    def applicationWillHide_(self, notification):
        self.impl.cocoa_applicationWillHide(notification)

    @objc_method
    def applicationDidHide_(self, notification):
        self.impl.cocoa_applicationDidHide(notification)

    @objc_method
    def applicationWillUnhide_(self, notification):
        self.impl.cocoa_applicationWillUnhide(notification)

    @objc_method
    def applicationDidUnhide_(self, notification):
        self.impl.cocoa_applicationDidUnhide(notification)

    @objc_method
    def applicationDidChangeScreenParameters_(self, notification):
        self.impl.cocoa_applicationDidChangeScreenParameters(notification)

    @objc_method
    def applicationShouldTerminate_(self, sender) -> int:
        # Marked as no-cover because we can't exercise this in the testbed
        return self.impl.cocoa_applicationShouldTerminate(sender)  # pragma: no cover

    @objc_method
    def applicationWillTerminate_(self, notification):
        # Marked as no-cover because we can't exercise this in the testbed
        self.impl.cocoa_applicationWillTerminate(notification)  # pragma: no cover

    @objc_method
    def applicationSupportsSecureRestorableState_(self, app) -> bool:
        return True

    @objc_method
    def applicationOpenUntitledFile_(self, sender) -> bool:
        asyncio.create_task(self.interface.documents.request_open())
        return True

    @objc_method
    def applicationShouldOpenUntitledFile_(self, sender) -> bool:
        if self.interface._main_window == toga.App._UNDEFINED:
            return False
        else:
            return bool(self.interface.documents.types)

    @objc_method
    def application_openFiles_(self, app, filenames) -> None:
        for filename in filenames:
            self.interface._open_initial_document(str(filename))

    @objc_method
    def selectMenuItem_(self, sender) -> None:
        cmd = CommandImpl.for_menu_item(sender)
        cmd.action()

    @objc_method
    def validateMenuItem_(self, sender) -> bool:
        cmd = CommandImpl.for_menu_item(sender)
        return cmd.enabled

    ######################################################################
    # Appearance changes
    ######################################################################
    @objc_method
    def observeValueForKeyPath_ofObject_change_context_(
        self, keyPath, obj, change, context: c_void_p
    ) -> None:
        # The only key path observed is the app's effectiveAppearance, which changes
        # when the user turns dark mode on or off.
        self.interface._appearance_changed()

    @objc_method
    def accessibilityDisplayOptionsDidChange_(self, notification) -> None:
        # Sent when the user turns Increase Contrast on or off.
        self.interface._appearance_changed()


class App:
    # macOS apps persist when there are no windows open
    CLOSE_ON_LAST_WINDOW = False
    # macOS has handling for command line arguments tied to document handling;
    # this also allows documents to be opened by dragging an icon onto the app.
    HANDLES_COMMAND_LINE = True

    def __init__(self, interface):
        self.interface = interface
        self.interface._impl = self

        self._cursor_visible = True
        self._exiting_presentation = False

        self.loop = RubiconEventLoop()

        self.native = NSApplication.sharedApplication

        # The app icon been set *before* the app instance is created. However, we only
        # need to set the icon on the app if it has been explicitly defined; the default
        # icon is... the default. We can't test this branch in the testbed.
        if self.interface.icon._impl.path:
            self.set_icon(self.interface.icon)  # pragma: no cover

        self.resource_path = Path(NSBundle.mainBundle.bundlePath).parent.parent

        self.appDelegate = AppDelegate.alloc().init()
        self.appDelegate.impl = self
        self.appDelegate.interface = self.interface
        self.appDelegate.native = self.native
        self.native.setDelegate(self.appDelegate)

        # Follow changes to dark mode and Increase Contrast, so that color sets can be
        # re-applied.
        self.native.addObserver(
            self.appDelegate,
            forKeyPath="effectiveAppearance",
            options=0,
            context=None,
        )
        NSWorkspace.sharedWorkspace.notificationCenter.addObserver(
            self.appDelegate,
            selector=SEL("accessibilityDisplayOptionsDidChange:"),
            name=NSWorkspaceAccessibilityDisplayOptionsDidChangeNotification,
            object=None,
        )

        # Create the lookup table for commands and menu items
        self._menu_items = {}

        # Populate the main window as soon as the event loop is running.
        self.loop.call_soon_threadsafe(self.interface._startup)

    ######################################################################
    # Commands and menus
    ######################################################################

    def _menu_close_all_windows(self, command, **kwargs):
        # Convert to a list to so that we're not altering a set while iterating
        for window in list(self.interface.windows):
            window._impl.native.performClose(None)

    def create_standard_commands(self):
        # macOS defines some default management commands that aren't
        # exposed as standard commands.
        self.interface.commands.add(
            # ---- App menu -----------------------------------
            # App-level window management commands should be in the second last section.
            Command(
                NativeHandler(SEL("hide:")),
                f"Hide {self.interface.formal_name}",
                shortcut=toga.Key.MOD_1 + "h",
                group=Group.APP,
                order=0,
                section=sys.maxsize - 1,
            ),
            Command(
                NativeHandler(SEL("hideOtherApplications:")),
                "Hide Others",
                shortcut=toga.Key.MOD_1 + toga.Key.MOD_2 + "h",
                group=Group.APP,
                order=1,
                section=sys.maxsize - 1,
            ),
            Command(
                NativeHandler(SEL("unhideAllApplications:")),
                "Show All",
                group=Group.APP,
                order=2,
                section=sys.maxsize - 1,
            ),
            # ---- File menu ----------------------------------
            # This is a bit of an oddity. Apple HIG apps that don't have tabs as
            # part of their interface (so, Preview and Numbers, but not Safari)
            # have a "Close" item that becomes "Close All" when you press Option
            # (MOD_2). That behavior isn't something we're currently set up to
            # implement, so we live with a separate menu item for now.
            Command(
                NativeHandler(SEL("performClose:")),
                "Close",
                shortcut=toga.Key.MOD_1 + "w",
                group=Group.FILE,
                order=1,
                section=50,
            ),
            Command(
                self._menu_close_all_windows,
                "Close All",
                shortcut=toga.Key.MOD_2 + toga.Key.MOD_1 + "w",
                group=Group.FILE,
                order=2,
                section=50,
            ),
            # ---- Edit menu ----------------------------------
            Command(
                NativeHandler(SEL("undo:")),
                "Undo",
                shortcut=toga.Key.MOD_1 + "z",
                group=Group.EDIT,
                order=10,
            ),
            Command(
                NativeHandler(SEL("redo:")),
                "Redo",
                shortcut=toga.Key.SHIFT + toga.Key.MOD_1 + "z",
                group=Group.EDIT,
                order=20,
            ),
            Command(
                NativeHandler(SEL("cut:")),
                "Cut",
                shortcut=toga.Key.MOD_1 + "x",
                group=Group.EDIT,
                section=10,
                order=10,
            ),
            Command(
                NativeHandler(SEL("copy:")),
                "Copy",
                shortcut=toga.Key.MOD_1 + "c",
                group=Group.EDIT,
                section=10,
                order=20,
            ),
            Command(
                NativeHandler(SEL("paste:")),
                "Paste",
                shortcut=toga.Key.MOD_1 + "v",
                group=Group.EDIT,
                section=10,
                order=30,
            ),
            Command(
                NativeHandler(SEL("pasteAsPlainText:")),
                "Paste and Match Style",
                shortcut=toga.Key.MOD_2 + toga.Key.SHIFT + toga.Key.MOD_1 + "v",
                group=Group.EDIT,
                section=10,
                order=40,
            ),
            Command(
                NativeHandler(SEL("delete:")),
                "Delete",
                group=Group.EDIT,
                section=10,
                order=50,
            ),
            Command(
                NativeHandler(SEL("selectAll:")),
                "Select All",
                shortcut=toga.Key.MOD_1 + "a",
                group=Group.EDIT,
                section=10,
                order=60,
            ),
            # ---- Window menu ----------------------------------
            Command(
                NativeHandler(SEL("performMiniaturize:")),
                "Minimize",
                shortcut=toga.Key.MOD_1 + "m",
                group=Group.WINDOW,
            ),
        )

    def create_menus(self):
        # Recreate the menu.
        # Remove any native references to the existing menu
        for menu_item, cmd in self._menu_items.items():
            cmd._impl.remove_menu_item(menu_item)

        # Create a clean menubar instance.
        menubar = NSMenu.alloc().initWithTitle("MainMenu")
        submenu = None

        # Warm the menu group cache with the root menubar
        group_cache = {None: menubar}
        self._menu_items = {}

        for cmd in self.interface.commands:
            submenu = submenu_for_group(cmd.group, group_cache)

            if isinstance(cmd, Separator):
                menu_item = NSMenuItem.separatorItem()
            else:
                menu_item = cmd._impl.create_menu_item()
                self._menu_items[menu_item] = cmd

            submenu.addItem(menu_item)

        # Set the menu for the app.
        self.native.mainMenu = menubar

    ######################################################################
    # App lifecycle
    ######################################################################

    # We can't call this under test conditions, because it would kill the test harness
    def exit(self):  # pragma: no cover
        self.loop.stop()

    def main_loop(self):
        self.loop.run_forever(lifecycle=CocoaLifecycle(self.native))

    def set_icon(self, icon):
        # If the icon is a path, it's an explicit icon; otherwise its the default icon
        if icon._impl.path:
            self.native.setApplicationIconImage(icon._impl.native)
        else:
            self.native.setApplicationIconImage(None)

    def set_main_window(self, window):
        if window == toga.App.BACKGROUND:
            self.native.setActivationPolicy(NSApplicationActivationPolicyAccessory)
        else:
            self.native.setActivationPolicy(NSApplicationActivationPolicyRegular)

        # macOS 14 introduced a new API for giving focus to the app
        # We can't run CI on earlier versions, so this is no-branch.
        if Version(platform.mac_ver()[0]) >= Version("14.0"):  # pragma: no branch
            self.native.activate()

    ######################################################################
    # Platform-specific app lifecycle hooks
    ######################################################################

    def cocoa_applicationWillFinishLaunching(self, notification):
        """Invoked when `applicationWillFinishLaunching:` is called on the app
        delegate, before the app has finished launching.

        This is a no-op by default.

        :param notification: The `NSNotification` provided by macOS.
        """

    def cocoa_applicationDidFinishLaunching(self, notification):
        """Invoked when `applicationDidFinishLaunching:` is called on the app
        delegate, once the app has finished launching.

        By default, this brings the app to the foreground.

        :param notification: The `NSNotification` provided by macOS.
        """
        self.native.activateIgnoringOtherApps(True)

    def cocoa_applicationWillBecomeActive(self, notification):
        """Invoked when `applicationWillBecomeActive:` is called on the app
        delegate, before the app becomes the active app.

        This is a no-op by default.

        :param notification: The `NSNotification` provided by macOS.
        """

    def cocoa_applicationDidBecomeActive(self, notification):
        """Invoked when `applicationDidBecomeActive:` is called on the app
        delegate, once the app has become the active app.

        This is a no-op by default.

        :param notification: The `NSNotification` provided by macOS.
        """

    def cocoa_applicationWillResignActive(self, notification):
        """Invoked when `applicationWillResignActive:` is called on the app
        delegate, before the app stops being the active app.

        This is a no-op by default.

        :param notification: The `NSNotification` provided by macOS.
        """

    def cocoa_applicationDidResignActive(self, notification):
        """Invoked when `applicationDidResignActive:` is called on the app
        delegate, once the app has stopped being the active app.

        This is a no-op by default.

        :param notification: The `NSNotification` provided by macOS.
        """

    def cocoa_applicationWillHide(self, notification):
        """Invoked when `applicationWillHide:` is called on the app delegate,
        before the app is hidden.

        By default, this triggers `on_hide` on every window that is
        currently visible to the user.

        :param notification: The `NSNotification` provided by macOS.
        """
        for window in self.interface.windows:
            # on_hide() is triggered only on windows which are in
            # visible-to-user (i.e., not in minimized or hidden).
            if window.visible and window.state != WindowState.MINIMIZED:
                window.on_hide()

    def cocoa_applicationDidHide(self, notification):
        """Invoked when `applicationDidHide:` is called on the app delegate,
        once the app has been hidden.

        This is a no-op by default.

        :param notification: The `NSNotification` provided by macOS.
        """

    def cocoa_applicationWillUnhide(self, notification):
        """Invoked when `applicationWillUnhide:` is called on the app delegate,
        before the app is unhidden.

        This is a no-op by default.

        :param notification: The `NSNotification` provided by macOS.
        """

    def cocoa_applicationDidUnhide(self, notification):
        """Invoked when `applicationDidUnhide:` is called on the app delegate,
        once the app has been unhidden.

        By default, this triggers `on_show` on every window that is
        currently visible to the user.

        :param notification: The `NSNotification` provided by macOS.
        """
        for window in self.interface.windows:
            # on_show() is triggered only on windows which are in
            # visible-to-user (i.e., not in minimized or hidden).
            if window.visible and window.state != WindowState.MINIMIZED:
                window.on_show()

    def cocoa_applicationDidChangeScreenParameters(self, notification):
        """Invoked when `applicationDidChangeScreenParameters:` is called on
        the app delegate, when the screen configuration (e.g. resolution, or
        the set of connected screens) changes.

        This is a no-op by default.

        :param notification: The `NSNotification` provided by macOS.
        """

    def cocoa_applicationShouldTerminate(self, sender) -> int:
        """Invoked when `applicationShouldTerminate:` is called on the app
        delegate, to determine whether the app is allowed to terminate.

        By default, this allows termination to proceed immediately.

        :param sender: The `NSApplication` instance that sent the message.
        :returns: An `NSApplicationTerminateReply` value (e.g.
            `toga_cocoa.libs.NSTerminateNow`,
            `toga_cocoa.libs.NSTerminateCancel`, or
            `toga_cocoa.libs.NSTerminateLater`).
        """
        return NSTerminateNow  # pragma: no cover

    def cocoa_applicationWillTerminate(self, notification):
        """Invoked when `applicationWillTerminate:` is called on the app
        delegate, immediately before the app terminates.

        This is a no-op by default.

        :param notification: The `NSNotification` provided by macOS.
        """

    ######################################################################
    # App resources
    ######################################################################

    def get_screens(self):
        return [ScreenImpl(native=screen) for screen in NSScreen.screens]

    ######################################################################
    # App state
    ######################################################################

    def get_dark_mode_state(self):
        appearance = self.native.effectiveAppearance
        # Standard theme names in MacOS
        # https://developer.apple.com/documentation/appkit/nsappearance/name-swift.struct?language=objc
        in_dark_mode = "Dark" in str(appearance.name)
        return in_dark_mode

    def get_high_contrast_state(self):
        # The "Increase contrast" setting in Accessibility > Display.
        return bool(
            NSWorkspace.sharedWorkspace.accessibilityDisplayShouldIncreaseContrast
        )

    ######################################################################
    # App capabilities
    ######################################################################

    def beep(self):
        NSBeep()

    def open_document(self, fileURL):
        """No-op."""

    def select_file(self, **kwargs):
        """No-op."""

    def show_about_dialog(self):
        options = NSMutableDictionary.alloc().init()

        options[NSAboutPanelOptionApplicationIcon] = self.interface.icon._impl.native
        options[NSAboutPanelOptionApplicationName] = self.interface.formal_name

        if self.interface.version is None:
            options[NSAboutPanelOptionApplicationVersion] = "0.0"
        else:
            options[NSAboutPanelOptionApplicationVersion] = self.interface.version

        # The build number
        options[NSAboutPanelOptionVersion] = "1"

        if self.interface.author is None:
            options["Copyright"] = ""
        else:
            options["Copyright"] = f"Copyright © {self.interface.author}"

        self.native.orderFrontStandardAboutPanelWithOptions(options)

    ######################################################################
    # Cursor control
    ######################################################################

    def hide_cursor(self):
        if self._cursor_visible:
            NSCursor.hide()

        self._cursor_visible = False

    def show_cursor(self):
        if not self._cursor_visible:
            NSCursor.unhide()

        self._cursor_visible = True

    ######################################################################
    # Window control
    ######################################################################

    def get_current_window(self):
        key_window = self.native.keyWindow
        if isinstance(key_window, NSPanel):
            return key_window.sheetParent
        else:
            return key_window

    def set_current_window(self, window):
        window._impl.native.makeKeyAndOrderFront(window._impl.native)
