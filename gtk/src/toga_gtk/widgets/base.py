from abc import ABC, abstractmethod

from travertino.size import at_least

from toga.widgets.base import DECORATIVE

from ..libs import (
    GTK_VERSION,
    Gdk,
    GLib,
    Gtk,
    get_background_color_css,
    get_color_css,
    get_font_css,
)


class Widget(ABC):
    def __init__(self, interface):
        super().__init__()
        self.interface = interface
        self._container = None
        self.native = None
        self.style_providers = {}
        self._default_accessible_name = None
        self.create()

        # Ensure the native widget has links to the interface and impl
        self.native.interface = self.interface
        self.native._impl = self

        # Ensure the native widget has GTK CSS style attributes; create() should
        # ensure any other widgets are also styled appropriately.
        self.native.set_name(f"toga-{self.interface.id}")
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            self.native.get_style_context().add_class("toga")
        else:  # pragma: no-cover-if-gtk3
            self.native.add_css_class("toga")

    @abstractmethod
    def create(self): ...

    def set_app(self, app):  # noqa B027
        pass

    def set_window(self, window):  # noqa B027
        pass

    @property
    def container(self):
        return self._container

    @container.setter
    def container(self, container):
        if self.container:
            assert container is None, "Widget already has a container"

            # container is set to None, removing self from the container.native
            # Note from pygtk documentation: Note that the container will own a
            # reference to widget, and that this may be the last reference held;
            # so removing a widget from its container can cause that widget to be
            # destroyed. If you want to use widget again, you should add a
            # reference to it.
            self._container.remove(self.native)
            self._container = None
        elif container:
            # setting container, adding self to container.native
            self._container = container
            if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
                self._container.add(self.native)
                self.native.show_all()
            else:  # pragma: no-cover-if-gtk3
                self._container.append(self.native)

        for child in self.interface.children:
            child._impl.container = container

        self.refresh()

    def get_enabled(self):
        return self.native.get_sensitive()

    def set_enabled(self, value):
        self.native.set_sensitive(value)

    def set_alt_text(self, value):
        self._set_alt_text(self.native, value)

    def _set_alt_text(self, native, value):
        if value is DECORATIVE:
            # GTK3 can't hide a widget from assistive technology, and GTK4 resets
            # a widget's hidden state every time it's shown.
            self.interface.factory.not_implemented("Widget.alt_text = DECORATIVE")
        label = value if isinstance(value, str) else None
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            # ATK can't clear a name, so restore the name the widget started with.
            accessible = native.get_accessible()
            if self._default_accessible_name is None:
                self._default_accessible_name = accessible.get_name() or ""
            accessible.set_name(
                self._default_accessible_name if label is None else label
            )
        else:  # pragma: no-cover-if-gtk3
            if label is None:
                native.reset_property(Gtk.AccessibleProperty.LABEL)
            else:
                native.update_property([Gtk.AccessibleProperty.LABEL], [label])

    @property
    def has_focus(self):
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            return self.native.has_focus()
        else:  # pragma: no-cover-if-gtk3
            root = self.native.get_root()
            focus_widget = root.get_focus()
            if focus_widget:
                if focus_widget == self.native:
                    return self.native.has_focus()
                else:
                    return focus_widget.is_ancestor(self.native)
            else:
                return False

    def focus(self):
        if not self.has_focus:
            self.native.grab_focus()

    def get_tab_index(self):
        self.interface.factory.not_implemented("Widget.get_tab_index()")

    def set_tab_index(self, tab_index):
        self.interface.factory.not_implemented("Widget.set_tab_index()")

    ######################################################################
    # CSS tools
    ######################################################################

    def apply_css(self, property, css, native=None, selector=".toga"):
        """Apply a CSS style controlling a specific property type.

        GTK controls appearance with CSS; each GTK widget can have an
        independent style sheet, composed out of multiple providers.

        Toga uses a separate provider for each property that needs to be
        controlled (e.g., color, font, ...). When that property is modified, the
        old provider for that property is removed; if new CSS has been provided,
        a new provider is constructed and added to the widget.

        It is assumed that every Toga widget will have the class ``toga``.

        :param property: The style property to modify
        :param css: A dictionary of string key-value pairs, describing the new
            CSS for the given property. If ``None``, the Toga style for that
            property will be reset
        :param native: The native widget to which the style should be applied.
            Defaults to ``self.native``.
        :param selector: The CSS selector used to target the style. Defaults to
            ``.toga``.
        """
        if native is None:
            native = self.native

        style_provider = self.style_providers.pop((property, id(native)), None)

        # For GTK versions before 4.10, use the native widget's own style context.
        # For future GTK versions, this functionality is deprecated; therefore,
        # style providers must be added into the display (with appropriate selector
        # applied.
        # Coverage is set at GTK3 and 4 only by virtue of the version used to test
        # in CI; incomplete coverage may be ignored if running on GTK 4.0 to 4.9.
        if GTK_VERSION < (4, 10, 0):  # pragma: no-cover-if-gtk4
            style_context = native.get_style_context()

            if style_provider:
                style_context.remove_provider(style_provider)
        else:  # pragma: no-cover-if-gtk3
            if style_provider:
                Gtk.StyleContext.remove_provider_for_display(
                    Gdk.Display.get_default(),
                    style_provider,
                )

        # If there's new CSS to apply, construct a new provider, and install it.
        if css is not None:
            # Create a new CSS StyleProvider
            style_provider = Gtk.CssProvider()
            styles = " ".join(f"{key}: {value};" for key, value in css.items())
            declaration = f"#{native.get_name()}{selector}{{{styles}}}"
            # GTK 4.12 deprecated the API load_from_data, providing a replacement
            # load_from_string.  Both are approximately equivalent except for some
            # cosmetics.
            # Coverage is set at GTK3 and 4 only by virtue of the version used to test
            # in CI; incomplete coverage may be ignored if running on GTK 4.0 to 4.11.
            if GTK_VERSION < (4, 12, 0):  # pragma: no-cover-if-gtk4
                style_provider.load_from_data(declaration.encode())
            else:  # pragma: no-cover-if-gtk3
                style_provider.load_from_string(declaration)

            if GTK_VERSION < (4, 10, 0):  # pragma: no-cover-if-gtk4
                # Add the provider to the widget
                style_context.add_provider(
                    style_provider,
                    Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
                )
            else:  # pragma: no-cover-if-gtk3
                # Add the provider to the display
                Gtk.StyleContext.add_provider_for_display(
                    Gdk.Display.get_default(),
                    style_provider,
                    Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
                )
            # Store the provider so it can be removed later
            self.style_providers[(property, id(native))] = style_provider

    ######################################################################
    # APPLICATOR
    ######################################################################

    def set_bounds(self, x, y, width, height):
        # Any position changes are applied by the container during do_size_allocate.
        self.container.make_dirty()

    def set_text_align(self, alignment):  # noqa B027
        # By default, alignment can't be changed
        pass

    def set_hidden(self, hidden):
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            # show_all() is used when a widget is added to a container, and when a
            # window is shown; it would otherwise make a hidden widget visible again.
            self.native.set_no_show_all(hidden)
        else:  # pragma: no-cover-if-gtk3
            pass
        self.native.set_visible(not hidden)
        if self.container:
            self.container.make_dirty()

    def set_color(self, color):
        self.apply_css("color", get_color_css(color))

    def set_background_color(self, color):
        self.apply_css("background_color", get_background_color_css(color))

    def set_font(self, font):
        self.apply_css("font", get_font_css(font))

    ######################################################################
    # INTERFACE
    ######################################################################

    def add_child(self, child):
        child.container = self.container

    def insert_child(self, index, child):
        self.add_child(child)

    def remove_child(self, child):
        child.container = None

    def refresh(self):
        # GTK doesn't/can't immediately evaluate the hinted size of the widget.
        # Instead, put the widget onto a dirty list to be rehinted before the
        # next layout.
        if self.container:
            self.container.make_dirty(self)

    def rehint(self):
        # Perform the actual GTK rehint.
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            # print(
            #     "REHINT",
            #     self,
            #     self.native.get_preferred_width(),
            #     self.native.get_preferred_height(),
            # )
            width = self.native.get_preferred_width()
            height = self.native.get_preferred_height()

            self.interface.intrinsic.width = at_least(width[0])
            self.interface.intrinsic.height = at_least(height[0])
        else:  # pragma: no-cover-if-gtk3
            min_size, _ = self.native.get_preferred_size()
            # print("REHINT", self, f"{width_info[0]}x{height_info[0]}")
            self.interface.intrinsic.width = at_least(min_size.width)
            self.interface.intrinsic.height = at_least(min_size.height)

    def flush_gtk_events(self):
        flushed = False

        # Queue a no-op sentinel event at low priority
        def _sentinel():
            nonlocal flushed
            flushed = True
            return GLib.SOURCE_REMOVE

        GLib.idle_add(_sentinel, priority=GLib.PRIORITY_DEFAULT_IDLE)
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            while not flushed:
                Gtk.main_iteration_do(blocking=False)
        else:  # pragma: no-cover-if-gtk3
            context = GLib.main_context_default()
            while not flushed:
                context.iteration(may_block=False)
