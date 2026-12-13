import asyncio
import signal

from toga.app import App as toga_App
from toga.command import Separator

from .keys import gtk_accel
from .libs import (
    GLIB_VERSION,
    GTK_VERSION,
    IS_WAYLAND,
    TOGA_DEFAULT_STYLES,
    Adw,
    Gdk,
    Gio,
    GLib,
    GLibEventLoop,
    Gtk,
)
from .screens import Screen as ScreenImpl


class App:
    # GTK apps exit when the last window is closed
    CLOSE_ON_LAST_WINDOW = True
    # GTK apps use default command line handling
    HANDLES_COMMAND_LINE = False

    def __init__(self, interface):
        self.interface = interface
        self.interface._impl = self
        self._exiting_presentation = False

        self.loop = GLibEventLoop()
        asyncio.set_event_loop(self.loop)

        # Stimulate the build of the app
        if Adw is None:  # pragma: no-cover-unless-plain-gtk
            Application = Gtk.Application
        else:  # pragma: no-cover-unless-libadwaita
            Application = Adw.Application
        # *Note* -- the coverage may be inaccurate on older
        # glib versions; it is safe to ignore when running
        # locally.
        if GLIB_VERSION < (2, 74, 0):  # pragma: no cover
            self.native = Application(
                application_id=self.interface.app_id,
                flags=Gio.ApplicationFlags.FLAGS_NONE,
            )
        else:
            self.native = Application(
                application_id=self.interface.app_id,
                flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
            )
        self.native_about_dialog = None

        # Connect the GTK app lifecycle signals to their handlers. The startup
        # signal is what causes app startup to occur; activate is a no-op by
        # default, but GTK complains if you don't implement it.
        self.native.connect("startup", self.gtk_startup)
        self.native.connect("activate", self.gtk_activate)
        self.native.connect("shutdown", self.gtk_shutdown)
        self.native.connect("window-added", self.gtk_window_added)
        self.native.connect("window-removed", self.gtk_window_removed)

        self.actions = None

    ######################################################################
    # Platform-specific app lifecycle hooks
    ######################################################################

    def gtk_startup(self, data=None):
        """Invoked by the `startup` signal, when the application is first
        registered.

        By default, this starts the Toga app and installs Toga's default styles.
        If you override this method, call the base implementation, or the app
        won't start.

        :param data: The native `Gtk.Application` emitting the signal.
        """
        self.interface._startup()

        # Set any custom styles
        css_provider = Gtk.CssProvider()

        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            css_provider.load_from_data(TOGA_DEFAULT_STYLES)
            context = Gtk.StyleContext()
            context.add_provider_for_screen(
                Gdk.Screen.get_default(), css_provider, Gtk.STYLE_PROVIDER_PRIORITY_USER
            )
        elif GTK_VERSION >= (4, 12, 0):  # pragma: no-cover-if-gtk3
            css_provider.load_from_string(TOGA_DEFAULT_STYLES)
        elif GTK_VERSION >= (4, 8, 0):  # pragma: no-cover-if-gtk3
            css_provider.load_from_data(TOGA_DEFAULT_STYLES, len(TOGA_DEFAULT_STYLES))
        else:  # pragma: no-cover-if-gtk3
            # Earlier than GTK 4.8
            css_provider.load_from_data(TOGA_DEFAULT_STYLES.encode("utf-8"))

    def gtk_activate(self, data=None):
        """Invoked by the `activate` signal, when the application is activated
        (for example, when it is launched from the desktop).

        This is a no-op by default.

        :param data: The native `Gtk.Application` emitting the signal.
        """

    def gtk_shutdown(self, data=None):
        """Invoked by the `shutdown` signal, when the application's main loop
        has finished, immediately before the app exits.

        This is a no-op by default.

        :param data: The native `Gtk.Application` emitting the signal.
        """

    def gtk_window_added(self, data, window):
        """Invoked by the `window-added` signal, when a native window is
        associated with the application.

        This is a no-op by default.

        :param data: The native `Gtk.Application` emitting the signal.
        :param window: The native `Gtk.Window` that was added.
        """

    def gtk_window_removed(self, data, window):
        """Invoked by the `window-removed` signal, when a native window is no
        longer associated with the application (for example, because it was
        closed).

        This is a no-op by default.

        :param data: The native `Gtk.Application` emitting the signal.
        :param window: The native `Gtk.Window` that was removed.
        """

    ######################################################################
    # Commands and menus
    ######################################################################

    def create_standard_commands(self):
        pass

    def _submenu(self, group, menubar):
        try:
            submenu, section = self._menu_groups[group]
        except KeyError:
            # It's a new menu/group, so it must start a new section.
            section = Gio.Menu()
            if group is None:
                # Menu is a top-level menu; so it's a child of the menu bar
                submenu = menubar
            else:
                _, parent_section = self._submenu(group.parent, menubar)
                submenu = Gio.Menu()

                text = group.text
                if text == "*":
                    text = self.interface.formal_name
                parent_section.append_submenu(text, submenu)

            # Add the initial section to the submenu,
            # and install the menu item in the group cache.
            submenu.append_section(None, section)
            self._menu_groups[group] = submenu, section

        return submenu, section

    def create_menus(self):
        # Although GTK menus manifest on the Window, they're defined at the
        # application level, and are automatically added to any ApplicationWindow.
        # (or to the top of the screen if the GTK theme requires)

        # Only create the menu if the menu item index has been created.
        self._menu_items = {}
        self._menu_groups = {}

        # Create the menu for the top level menubar.
        menubar = Gio.Menu()
        for cmd in self.interface.commands:
            submenu, section = self._submenu(cmd.group, menubar)
            if isinstance(cmd, Separator):
                section = Gio.Menu()
                submenu.append_section(None, section)
                self._menu_groups[cmd.group] = (submenu, section)
            else:
                cmd_id = f"command-{id(cmd)}"
                action = Gio.SimpleAction.new(cmd_id, None)
                action.connect("activate", cmd._impl.gtk_activate)

                cmd._impl.native.append(action)
                cmd._impl.set_enabled(cmd.enabled)
                self._menu_items[action] = cmd
                self.native.add_action(action)

                item = Gio.MenuItem.new(cmd.text, "app." + cmd_id)
                if cmd.shortcut:
                    item.set_attribute_value(
                        "accel", GLib.Variant("s", gtk_accel(cmd.shortcut))
                    )

                section.append_item(item)

        # Set the menu for the app.
        self.native.set_menubar(menubar)

        # Now that we have menus, make the app take responsibility for
        # showing the menubar.
        # This is required because of inconsistencies in how the Gnome
        # shell operates on different windowing environments;
        # see #872 for details.
        settings = Gtk.Settings.get_default()
        settings.set_property("gtk-shell-shows-menubar", False)

    ######################################################################
    # App lifecycle
    ######################################################################

    # We can't call this under test conditions, because it would kill the test harness
    def exit(self):  # pragma: no cover
        self.native.quit()

    def main_loop(self):
        # Modify signal handlers to make sure Ctrl-C is caught and handled.
        signal.signal(signal.SIGINT, signal.SIG_DFL)

        # Retain a reference to the app so that no-window apps can exist
        self.native.hold()

        # Start the app event loop
        with self.loop:
            self.native.run()

        # Release the reference to the app. This can't be invoked by the testbed,
        # because it's after the `run_forever()` that runs the testbed.
        self.native.release()  # pragma: no cover

    def set_icon(self, icon):
        for window in self.interface.windows:
            window._impl.native.set_icon(icon._impl.native(72))

    def set_main_window(self, window):
        pass

    ######################################################################
    # App resources
    ######################################################################

    def get_screens(self):
        display = Gdk.Display.get_default()
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            if IS_WAYLAND:  # pragma: no-cover-if-linux-x
                # `get_primary_monitor()` doesn't work on wayland, so return as it is.
                return [
                    ScreenImpl(native=display.get_monitor(i))
                    for i in range(display.get_n_monitors())
                ]

            else:  # pragma: no-cover-if-linux-wayland
                primary_screen = ScreenImpl(display.get_primary_monitor())
                screen_list = [primary_screen] + [
                    ScreenImpl(native=display.get_monitor(i))
                    for i in range(display.get_n_monitors())
                    if display.get_monitor(i) != primary_screen.native
                ]
                return screen_list
        else:  # pragma: no-cover-if-gtk3
            return [ScreenImpl(native=monitor) for monitor in display.get_monitors()]

    ######################################################################
    # App state
    ######################################################################

    def get_dark_mode_state(self):
        return Gtk.Settings.get_default().get_property(
            "gtk-application-prefer-dark-theme"
        )

    def get_high_contrast_state(self):
        # Plain GTK has no reliable high contrast setting before GTK 4.20.
        if Adw is None:  # pragma: no-cover-unless-plain-gtk
            return None
        else:  # pragma: no-cover-unless-libadwaita
            return Adw.StyleManager.get_default().get_high_contrast()

    ######################################################################
    # App capabilities
    ######################################################################

    def beep(self):
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            Gdk.beep()
        else:  # pragma: no-cover-if-gtk3
            Gdk.Display.get_default().beep()

    def _close_about(self, dialog, *args, **kwargs):
        self.native_about_dialog.destroy()
        self.native_about_dialog = None

    def show_about_dialog(self):
        self.native_about_dialog = Gtk.AboutDialog()
        self.native_about_dialog.set_modal(True)

        icon_impl = toga_App.app.icon._impl
        self.native_about_dialog.set_logo(icon_impl.native(72))

        self.native_about_dialog.set_program_name(self.interface.formal_name)
        if self.interface.version is not None:
            self.native_about_dialog.set_version(self.interface.version)
        if self.interface.author is not None:
            self.native_about_dialog.set_authors([self.interface.author])
        if self.interface.description is not None:
            self.native_about_dialog.set_comments(self.interface.description)
        if self.interface.home_page is not None:
            self.native_about_dialog.set_website(self.interface.home_page)

        self.native_about_dialog.show()
        self.native_about_dialog.connect("close", self._close_about)
        self.native_about_dialog.connect("response", self._close_about)

    ######################################################################
    # Cursor control
    ######################################################################

    def hide_cursor(self):
        self.interface.factory.not_implemented("App.hide_cursor()")

    def show_cursor(self):
        self.interface.factory.not_implemented("App.show_cursor()")

    ######################################################################
    # Window control
    ######################################################################

    def get_current_window(self):  # pragma: no-cover-if-linux-wayland
        active_window = self.native.get_active_window()
        if active_window and active_window._impl.interface.visible:
            return active_window._impl
        else:  # pragma: no cover
            # Can't test the case of having no window, as the testbed
            # must always have a window.
            return None

    def set_current_window(self, window):
        window._impl.native.present()
