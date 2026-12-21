import html

from travertino.size import at_least

from toga.handlers import WeakrefCallable
from toga_gtk.libs import (
    GTK_VERSION,
    Gdk,
    Gio,
    Gtk,
    Pango,
    get_background_color_css,
    get_color_css,
)

from .base import Widget


class DetailedListRow(Gtk.ListBoxRow):
    """A row in a DetailedList."""

    def __init__(self, dl, row):
        super().__init__()
        self.row = row
        self.row._impl = self

        # The row is a built as a stack, so that the action buttons can be pushed onto
        # the stack as required.
        self.stack = Gtk.Stack()

        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            self.stack.set_homogeneous(True)
            self.add(self.stack)
        else:  # pragma: no-cover-if-gtk3
            pass

        self.content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)

        # Initial Icon is empty; it will be populated on the initial update
        self.icon = None

        self.text = Gtk.Label(xalign=0)

        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            # The three line below are necessary for right to left text.
            self.text.set_hexpand(True)
            self.text.set_ellipsize(Pango.EllipsizeMode.END)
            self.text.set_margin_end(12)

            self.content.pack_end(self.text, True, True, 5)

            # Each row has its own style provider, so it's discarded with the row.
            self.style_provider = Gtk.CssProvider()
            self.get_style_context().add_provider(
                self.style_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
            self.connect("state-flags-changed", WeakrefCallable(self.update_text))

            # Update the content for the row.
            self.update(dl, row)

            self.stack.add_named(self.content, "content")

            # Make sure the widgets have been made visible.
            self.show_all()
        else:  # pragma: no-cover-if-gtk3
            pass

    def update(self, dl, row):
        """Update the contents of the rendered row, using data from `row`,
        and accessors from the detailedList"""

        # Set the title and subtitle as a block of HTML text. A selected row has the
        # theme's colors, rather than its own.
        title = html.escape(dl._title(self.row))
        subtitle = f"<small>{html.escape(dl._subtitle(self.row))}</small>"
        self.selected_markup = f"{title}\n{subtitle}"
        title = self._add_colors(title, *dl._colors(self.row, "title"))
        subtitle = self._add_colors(subtitle, *dl._colors(self.row, "subtitle"))
        self.markup = f"{title}\n{subtitle}"
        self.update_text()

        css = get_background_color_css(dl._colors(self.row)[1]) or {}
        styles = " ".join(f"{key}: {value};" for key, value in css.items())
        self.style_provider.load_from_data(f"row:not(:selected) {{{styles}}}".encode())

        # Update the icon
        if self.icon:
            self.content.remove(self.icon)

        icon = dl._icon(self.row)
        if icon is not None:
            self.icon = Gtk.Image.new_from_pixbuf(icon._impl.native(32))
            self.content.pack_start(self.icon, False, False, 6)
        else:
            self.icon = None

    def _add_colors(self, markup, color, background_color):
        attributes = ""
        for name, alpha_name, value in [
            ("foreground", "fgalpha", color),
            ("background", "bgalpha", background_color),
        ]:
            if value:
                r, g, b = (round(c) for c in (value.rgb.r, value.rgb.g, value.rgb.b))
                # Pango doesn't accept an alpha of 0.
                alpha = max(round(value.a * 0xFFFF), 1)
                attributes += f' {name}="#{r:02x}{g:02x}{b:02x}" {alpha_name}="{alpha}"'
        return f"<span{attributes}>{markup}</span>" if attributes else markup

    def update_text(self, *args):
        markup = self.selected_markup if self.is_selected() else self.markup
        if self.text.get_label() != markup:
            self.text.set_markup(markup)

    def show_actions(self, action_buttons):
        self.stack.add_named(action_buttons, "actions")
        self.stack.set_visible_child_name("actions")

    def hide_actions(self):
        self.stack.set_visible_child_name("content")
        self.stack.remove(self.stack.get_child_by_name("actions"))


class DetailedList(Widget):
    def create(self):
        # Not the same as selected row. _active_row is the one with its buttons exposed.
        self._active_row = None

        # Main functional widget is a ListBox.
        self.native_detailedlist = Gtk.ListBox()
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            self.native_detailedlist.set_name(f"toga-{self.interface.id}-list")
            self.native_detailedlist.get_style_context().add_class("toga")
            self.native_detailedlist.set_selection_mode(Gtk.SelectionMode.SINGLE)
            self.native_detailedlist.connect(
                "row-selected", WeakrefCallable(self.gtk_on_row_selected)
            )
        else:  # pragma: no-cover-if-gtk3
            pass

        self.store = Gio.ListStore()
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            # We need to provide a function that transforms whatever is in the
            # store into a `Gtk.ListBoxRow`, but the items in the store already
            # are `Gtk.ListBoxRow`, so this is the identity function.
            self.native_detailedlist.bind_model(self.store, lambda a: a)
        else:  # pragma: no-cover-if-gtk3
            pass

        # Put the ListBox into a vertically scrolling window.
        scrolled_window = Gtk.ScrolledWindow()
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            scrolled_window.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scrolled_window.set_min_content_width(self.interface._MIN_WIDTH)
            scrolled_window.set_min_content_height(self.interface._MIN_HEIGHT)
            scrolled_window.add(self.native_detailedlist)
        else:  # pragma: no-cover-if-gtk3
            pass

        self.native_vadj = scrolled_window.get_vadjustment()
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            self.native_vadj.connect(
                "value-changed", WeakrefCallable(self.gtk_on_value_changed)
            )
        else:  # pragma: no-cover-if-gtk3
            pass

        # Define a revealer widget that can be used to show/hide with a crossfade.
        self.native_revealer = Gtk.Revealer()
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            self.native_revealer.set_transition_type(
                Gtk.RevealerTransitionType.CROSSFADE
            )
            self.native_revealer.set_valign(Gtk.Align.END)
            self.native_revealer.set_halign(Gtk.Align.CENTER)
            self.native_revealer.set_margin_bottom(12)
            self.native_revealer.set_reveal_child(False)

            # Define a refresh button.
            self.native_refresh_button = Gtk.Button.new_from_icon_name(
                "view-refresh-symbolic", Gtk.IconSize.BUTTON
            )
            self.native_refresh_button.set_can_focus(False)
            self.native_refresh_button.connect(
                "clicked", WeakrefCallable(self.gtk_on_refresh_clicked)
            )

            style_context = self.native_refresh_button.get_style_context()
            style_context.add_class("osd")
            style_context.add_class("toga-detailed-list-floating-buttons")
            style_context.remove_class("button")

            # Add the refresh button to the revealer
            self.native_revealer.add(self.native_refresh_button)
        else:  # pragma: no-cover-if-gtk3
            pass

        # The actual native widget is an overlay, made up of the scrolled window, with
        # the revealer over the top.
        self.native = Gtk.Overlay()

        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            self.native.add_overlay(scrolled_window)
            self.native.add_overlay(self.native_revealer)
            # Set up a gesture to capture right clicks.
            self.gesture = Gtk.GestureMultiPress.new(self.native_detailedlist)
            self.gesture.set_button(3)
            self.gesture.set_propagation_phase(Gtk.PropagationPhase.BUBBLE)
            self.gesture.connect("pressed", WeakrefCallable(self.gtk_on_right_click))

            # Set up a box that contains action buttons. This widget can be reused
            # for any row when it is activated.
            self.native_action_buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            action_buttons_hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)

            # TODO: Can we replace "magic words" like delete with an appropriate icon?
            # self.native_primary_action_button = Gtk.Button.new_from_icon_name(
            #     "user-trash-symbolic", Gtk.IconSize.BUTTON
            # )
            action_buttons_hbox.pack_start(Gtk.Box(), True, True, 0)
        else:  # pragma: no-cover-if-gtk3
            pass

        self.native_primary_action_button = Gtk.Button.new_with_label(
            self.interface._primary_action
        )
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            self.native_primary_action_button.connect(
                "clicked", WeakrefCallable(self.gtk_on_primary_clicked)
            )
            action_buttons_hbox.pack_start(
                self.native_primary_action_button, False, False, 10
            )

            # TODO: Can we replace "magic words" like delete with an appropriate icon?
            # self.native_secondary_action_button = Gtk.Button.new_from_icon_name(
            #     "user-trash-symbolic", Gtk.IconSize.BUTTON
            # )
        else:  # pragma: no-cover-if-gtk3
            pass
        self.native_secondary_action_button = Gtk.Button.new_with_label(
            self.interface._secondary_action
        )
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            self.native_secondary_action_button.connect(
                "clicked", WeakrefCallable(self.gtk_on_secondary_clicked)
            )
            action_buttons_hbox.pack_start(
                self.native_secondary_action_button, False, False, 10
            )

            action_buttons_hbox.pack_start(Gtk.Box(), True, True, 0)

            self.native_action_buttons.pack_start(action_buttons_hbox, True, False, 0)
            self.native_action_buttons.show_all()
        else:  # pragma: no-cover-if-gtk3
            pass

    def row_factory(self, item):
        return DetailedListRow(self.interface, item)

    def change_source(self, source):
        self.store.remove_all()
        for item in source:
            self.store.append(self.row_factory(item))

    def source_insert(self, *, index, item):
        self.hide_actions()
        item_impl = self.row_factory(item)
        self.store.insert(index, item_impl)
        self.native_detailedlist.show_all()
        self.update_refresh_button()

    def source_change(self, *, item):
        item._impl.update(self.interface, item)

    def source_remove(self, *, index, item):
        self.hide_actions()
        self.store.remove(index)
        self.update_refresh_button()

    def source_clear(self):
        self.hide_actions()
        self.store.remove_all()
        self.update_refresh_button()

    def get_selection(self):
        item_impl = self.native_detailedlist.get_selected_row()
        if item_impl is None:
            return None
        else:
            return item_impl.get_index()

    def scroll_to_row(self, row: int):
        # Rows are equally spaced; so the top of row N of M is at N/M of the overall
        # height. We set the position based on the top of the window, so aim to put the
        # scroller half the widget height above the start of the selected row, clipping
        # at 0
        self.native_vadj.set_value(
            max(
                row / len(self.store) * self.native_vadj.get_upper()
                - self.native.get_allocation().height / 2,
                0,
            )
        )

    def set_color(self, color):
        self.apply_css("color", get_color_css(color), native=self.native_detailedlist)

    def set_background_color(self, color):
        self.apply_css(
            "background_color",
            get_background_color_css(color),
            native=self.native_detailedlist,
        )

    def set_refresh_enabled(self, enabled):
        self.update_refresh_button()

    @property
    def refresh_enabled(self):
        return self.interface.on_refresh._raw is not None

    def set_primary_action_enabled(self, enabled):
        self.native_primary_action_button.set_visible(enabled)

    def set_secondary_action_enabled(self, enabled):
        self.native_secondary_action_button.set_visible(enabled)

    @property
    def primary_action_enabled(self):
        return self.interface.on_primary_action._raw is not None

    @property
    def secondary_action_enabled(self):
        return self.interface.on_secondary_action._raw is not None

    @property
    def actions_enabled(self):
        return self.primary_action_enabled or self.secondary_action_enabled

    def after_on_refresh(self, widget, result):
        pass

    def gtk_on_value_changed(self, adj):
        # The vertical scroll value has changed.
        # Update the refresh button; hide the buttons on the active row
        # (if they're active)
        self.update_refresh_button()
        self.hide_actions()

    def gtk_on_refresh_clicked(self, widget):
        self.interface.on_refresh()

    def gtk_on_row_selected(self, w: Gtk.ListBox, item_impl: Gtk.ListBoxRow):
        self.hide_actions()
        self.interface.on_select()

    def gtk_on_right_click(self, gesture, n_press, x, y):
        rect = Gdk.Rectangle()
        item_impl = self.native_detailedlist.get_row_at_y(y)
        rect.x, rect.y = item_impl.translate_coordinates(self.native_detailedlist, x, y)

        self.hide_actions()

        if self.actions_enabled:
            self.native_detailedlist.select_row(item_impl)
            self._active_row = item_impl
            self._active_row.show_actions(self.native_action_buttons)

    def hide_actions(self):
        if self._active_row is not None:
            self._active_row.hide_actions()
            self._active_row = None

    def gtk_on_primary_clicked(self, widget):
        self.interface.on_primary_action(row=self._active_row.row)
        self.hide_actions()

    def gtk_on_secondary_clicked(self, widget):
        self.interface.on_secondary_action(row=self._active_row.row)
        self.hide_actions()

    def update_refresh_button(self):
        # If the scroll is currently at the top, and refresh is currently enabled,
        # reveal the refresh widget.
        show_refresh = self.refresh_enabled and (
            self.native_vadj.get_value() == self.native_vadj.get_lower()
        )
        self.native_revealer.set_reveal_child(show_refresh)

    def set_alt_label(self, value):
        self._set_alt_label(self.native_detailedlist, value)

    def rehint(self):
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            self.interface.intrinsic.width = at_least(self.interface._MIN_WIDTH)
            self.interface.intrinsic.height = at_least(self.interface._MIN_HEIGHT)
        else:  # pragma: no-cover-if-gtk3
            pass
