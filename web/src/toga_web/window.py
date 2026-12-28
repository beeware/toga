from toga.command import Group, Separator
from toga.constants import WindowState
from toga.types import Position, Size
from toga_web.libs import create_element, create_proxy, js

from .screens import Screen as ScreenImpl


class Window:
    def __init__(self, interface, title, position, size):
        self.interface = interface
        self.interface._impl = self

        self.native = create_element(
            "main",
            id=f"toga_{self.interface.id}",
            classes=["toga", "window", "container"],
            role="main",
        )

        app_placeholder = js.document.getElementById("app-placeholder")
        app_placeholder.appendChild(self.native)

        js.document.body.addEventListener(
            "focus", create_proxy(self.dom_on_gain_focus), True
        )
        js.document.body.addEventListener(
            "blur", create_proxy(self.dom_on_lose_focus), True
        )
        js.document.addEventListener(
            "visibilitychange", create_proxy(self.dom_on_visibility_change)
        )
        js.document.addEventListener("resize", self.window_on_resize)

        self.set_title(title)

    ######################################################################
    # Native event handlers
    ######################################################################

    def on_close(self, *args):
        pass

    def on_size_allocate(self, widget, allocation):
        pass

    def dom_on_gain_focus(self, event):
        self.interface.on_gain_focus()

    def dom_on_lose_focus(self, event):
        self.interface.on_lose_focus()

    def dom_on_visibility_change(self, event):
        # A hidden window isn't affected by the tab being hidden or shown.
        if not self.get_visible():
            return

        if js.document.visibilityState == "visible":
            self.interface.on_show()
        else:
            self.interface.on_hide()

    def window_on_resize(self, sender, event):
        self.interface.on_resize()

    ######################################################################
    # Window properties
    ######################################################################

    def get_title(self):
        return js.document.title

    def set_title(self, title):
        js.document.title = title

    ######################################################################
    # Window lifecycle
    ######################################################################

    def close(self):
        self.interface.factory.not_implemented("Window.close()")

    def set_app(self, app):
        pass

    def show(self):
        self.native.style = "visibility: visible;"
        self.interface.on_show()

    ######################################################################
    # Window content and resources
    ######################################################################

    def clear_content(self):
        if self.interface.content:
            for child in self.interface.content.children:
                child._impl.container = None

    def set_content(self, widget):
        # Remove existing content of the window.
        for child in self.native.childNodes:
            self.native.removeChild(child)

        # widget.native is a NativeProxy (a Python wrapper, not a JsProxy).
        # NativeProxy.__getattr__ auto-unwraps NativeProxy arguments when you
        # call a JS method on a NativeProxy — but self.native here is a plain
        # JsProxy (Window doesn't use _create_native_widget), so auto-unwrap
        # doesn't apply. We must manually unwrap to give JS a real Node.
        self.native.appendChild(widget.native.unwrap())

    ######################################################################
    # Window size
    ######################################################################

    def get_size(self) -> Size:
        return Size(self.native.offsetWidth, self.native.offsetHeight)

    def set_size(self, size):
        # Does nothing on web
        pass

    ######################################################################
    # Window position
    ######################################################################

    def get_current_screen(self):
        return ScreenImpl(js.document.documentElement)

    def get_position(self) -> Position:
        return Position(0, 0)

    def set_position(self, position):
        # Does nothing on web
        pass

    ######################################################################
    # Window visibility
    ######################################################################

    def get_visible(self):
        return self.native.style.visibility != "hidden"

    def hide(self):
        self.native.style = "visibility: hidden;"
        self.interface.on_hide()

    ######################################################################
    # Window state
    ######################################################################

    def get_window_state(self, in_progress_state=False):
        # Windows are always normal
        return WindowState.NORMAL

    def set_window_state(self, state):
        self.interface.factory.not_implemented("Window.set_window_state()")

    ######################################################################
    # Window capabilities
    ######################################################################

    def get_image_data(self):
        self.interface.factory.not_implemented("Window.get_image_data()")


class MainWindow(Window):
    def _create_submenu(self, group, items):
        submenu = create_element(
            "wa-dropdown",
            children=[
                create_element(
                    "span",
                    id=f"menu-{id(group)}",
                    classes=["menu"],
                    slot="trigger",
                    content=group.text,
                ),
            ]
            + items,
        )
        return submenu

    def create_menus(self):
        self._menu_groups = {}
        submenu = None

        for cmd in self.interface.app.commands:
            if isinstance(cmd, Separator):
                # TODO - add a section break
                pass
            else:
                # TODO - this doesn't handle submenus properly;
                # all menu items will appear in their root group.
                submenu = self._menu_groups.setdefault(cmd.group, [])

                menu_item = create_element(
                    "wa-dropdown-item",
                    content=cmd.text,
                    disabled=not cmd.enabled,
                )
                menu_item.onclick = cmd._impl.dom_click

                submenu.append(menu_item)

        menu_container = create_element("nav", classes=["menubar"])
        help_menu_container = create_element("nav", classes=["menubar"])

        # If there isn't an explicit app menu group, add an inert placeholder
        if Group.APP not in self._menu_groups:
            menu_container.appendChild(
                create_element(
                    "span",
                    classes=["app"],
                    content=self.interface.app.formal_name,
                )
            )

        for group, items in self._menu_groups.items():
            submenu = self._create_submenu(group, items)
            if group != Group.HELP:
                menu_container.appendChild(submenu)
            else:
                help_menu_container.appendChild(submenu)

        menubar_id = f"{self.interface.id}-header"
        self.menubar = create_element(
            "header",
            id=menubar_id,
            classes=["toga"],
            children=[
                create_element(
                    "a",
                    classes=["brand"],
                    children=[
                        create_element(
                            "img",
                            src="static/logo-32.png",
                            alt=f"{self.interface.app.formal_name} logo",
                            loading="lazy",
                        )
                    ],
                ),
                menu_container,
                help_menu_container,
            ],
        )

        # If there's an existing menubar, replace it.
        old_menubar = js.document.getElementById(menubar_id)
        if old_menubar:
            old_menubar.replaceWith(self.menubar)
        else:
            self.native.prepend(self.menubar)

    def create_toolbar(self):
        self.interface.factory.not_implemented("Window.create_toolbar()")
