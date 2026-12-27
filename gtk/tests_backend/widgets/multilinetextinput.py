import pytest

from toga_gtk.libs import GTK_VERSION, Gtk

from .base import SimpleProbe
from .properties import toga_color, toga_font, toga_text_align_from_justification


class MultilineTextInputProbe(SimpleProbe):
    native_class = Gtk.ScrolledWindow
    redo_available = True
    supports_simulate_mouse_wheel = False

    def __init__(self, widget):
        super().__init__(widget)
        self.native_textview = self.impl.native_textview
        assert isinstance(self.native_textview, Gtk.TextView)

        # Keypress events must be sent to the inner textview
        self._keypress_target = self.native_textview

    @property
    def alt_label(self):
        return self._alt_label(self.native_textview)

    @property
    def value(self):
        buffer = self.impl.placeholder if self.placeholder_visible else self.impl.buffer
        return buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)

    @property
    def value_hidden(self):
        return False

    @property
    def has_focus(self):
        return self.native_textview.has_focus()

    @property
    def placeholder_visible(self):
        return self.native_textview.get_buffer() == self.impl.placeholder

    @property
    def placeholder_hides_on_focus(self):
        return True

    @property
    def color(self):
        # This is a weak test; the widget requires the style to be set
        # on the child ``text`` node, but Gtk doesn't expose that style
        # as something that can be inspected. As a workaround, we check
        # that the style property has been set on the base widget, and
        # that there is a CSS style provider targeting both the base node
        # and the ``text`` child node
        try:
            css_provider = self.impl.style_providers[
                ("color", id(self.native_textview))
            ]
        except KeyError:
            # No style provider exists yet, so defaults will be in effect
            css_provider = None
        else:
            name = self.native_textview.get_name()
            assert f"#{name}.toga {{\n" in css_provider.to_string()
            assert f"#{name}.toga text {{\n" in css_provider.to_string()

        if GTK_VERSION < (4, 0, 0):
            sc = self.native_textview.get_style_context()
            return toga_color(sc.get_property("color", sc.get_state()))
        elif css_provider:
            return toga_color(css_provider.to_string().split(": ")[1].split(";")[0])
        return None

    @property
    def background_color(self):
        # This is a weak test; the widget requires the style to be set
        # on the child ``text`` node, but Gtk doesn't expose that style
        # as something that can be inspected. As a workaround, we check
        # that the style property has been set on the base widget, and
        # that there is a CSS style provider targeting both the base node
        # and the ``text`` child node
        try:
            css_provider = self.impl.style_providers[
                ("background_color", id(self.native_textview))
            ]
        except KeyError:
            # No style provider exists yet, so defaults will be in effect
            css_provider = None
        else:
            name = self.native_textview.get_name()
            assert f"#{name}.toga {{\n" in css_provider.to_string()
            assert f"#{name}.toga text {{\n" in css_provider.to_string()

        if GTK_VERSION < (4, 0, 0):
            sc = self.native_textview.get_style_context()
            return toga_color(sc.get_property("background-color", sc.get_state()))
        elif css_provider:
            return toga_color(css_provider.to_string().split(": ")[1].split(";")[0])
        return None

    @property
    def font(self):
        if GTK_VERSION < (4, 0, 0):
            sc = self.native_textview.get_style_context()
            return sc.get_property("font", sc.get_state())
        else:
            provider = self.impl.style_providers.get(("font", id(self.native_textview)))
            return toga_font(provider.to_string()) if provider else None

    @property
    def text_align(self):
        return toga_text_align_from_justification(
            self.native_textview.get_justification(),
        )

    def assert_vertical_text_align(self, expected):
        # GTK.TextView vertical alignment is non-configurable
        pass

    @property
    def readonly(self):
        return not self.native_textview.get_property("editable")

    @property
    def document_height(self):
        return self.native.get_vadjustment().get_upper()

    @property
    def document_width(self):
        return self.native.get_hadjustment().get_upper()

    @property
    def vertical_scroll_position(self):
        return self.native.get_vadjustment().get_value()

    async def wait_for_scroll_completion(self):
        pass

    def set_cursor_at_end(self):
        pytest.skip("Cursor positioning not supported on this platform")

    def paste_rich_text(self, text):
        pytest.skip("Pasting rich text not supported on this platform")

    @property
    def typing_font(self):
        pytest.skip("Pasting rich text not supported on this platform")
