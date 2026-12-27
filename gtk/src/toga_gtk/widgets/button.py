from travertino.size import at_least

from toga.colors import TRANSPARENT

from ..libs import GTK_VERSION, Gtk, Pango
from .base import Widget


class Button(Widget):
    def create(self):
        self.native = Gtk.Button()
        self.native.connect("clicked", self.gtk_clicked)

        self._icon = None
        if GTK_VERSION >= (4, 0, 0):  # pragma: no-cover-if-gtk3  # pragma: no branch
            self._label = self.native.get_child()

    def get_text(self):
        text = self.native.get_label()
        return text if text else ""

    def set_text(self, text):
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            self.native.set_label(text)
            # Setting the text replaces the button's content. Without an icon, the
            # content is a label; if the button is narrower than its text, end the
            # text with "…".
            if self._icon is None:
                self.native.get_child().set_ellipsize(Pango.EllipsizeMode.END)
        else:  # pragma: no-cover-if-gtk3
            # Detects the case where the text is being set as ""
            # to be cleared.  The interface layer always sets
            # icon before text, so calls setting no icon and no
            # text will give no text (since no icon is set first).
            if text == "" and self._icon:
                return
            self.native.set_label(text)
            self._label = self.native.get_child()
            # If the button is narrower than its text, end the text with "…".
            self._label.set_ellipsize(Pango.EllipsizeMode.END)

    def get_icon(self):
        return self._icon

    def set_icon(self, icon):
        self._icon = icon
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            if icon:
                self.native.set_image(Gtk.Image.new_from_pixbuf(icon._impl.native(32)))
                self.native.set_always_show_image(True)
            else:
                self.native.set_image(None)
                self.native.set_always_show_image(False)
        else:  # pragma: no-cover-if-gtk3
            if icon:
                icon._impl.native().set_icon_size(Gtk.IconSize.LARGE)
                self.native.set_child(icon._impl.native())
                print(icon._impl.native())
            else:
                self.native.set_child(self._label)

    def set_enabled(self, value):
        self.native.set_sensitive(value)

    def set_background_color(self, color):
        # Buttons interpret TRANSPARENT backgrounds as a reset
        super().set_background_color(None if color is TRANSPARENT else color)

    def rehint(self):
        if GTK_VERSION < (4, 0, 0):  # pragma: no-cover-if-gtk4
            # print(
            #     "REHINT",
            #     self,
            #     self.native.get_preferred_width(),
            #     self.native.get_preferred_height(),
            # )
            width = self.native.get_preferred_width()
            height = self.native.get_preferred_height()

            # Use the preferred width rather than the minimum width, because the
            # ellipsis lets the button shrink to a minimum of just 3 dots.
            self.interface.intrinsic.width = at_least(width[1])
            self.interface.intrinsic.height = height[1]
        else:  # pragma: no-cover-if-gtk3
            # print(
            #     "REHINT",
            #     self,
            #     self.native.get_preferred_size()[0].width,
            #     self.native.get_preferred_size()[0].height,
            # )
            _, size = self.native.get_preferred_size()

            # Use the preferred width rather than the minimum width, because the
            # ellipsis lets the button shrink to a minimum of just 3 dots.
            self.interface.intrinsic.width = at_least(size.width)
            self.interface.intrinsic.height = size.height

    def gtk_clicked(self, event):
        self.interface.on_press()
