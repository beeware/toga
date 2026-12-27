from decimal import ROUND_UP

import System.Windows.Forms as WinForms
from System.Drawing import Color
from travertino.size import at_least

from toga.handlers import WeakrefCallable

from .base import Widget


class Switch(Widget):
    def create(self):
        self.native = WinForms.CheckBox()
        # If the switch is narrower than its text, end the text with "…".
        self.native.AutoEllipsis = True
        self._default_background_color = Color.Transparent
        self.native.CheckedChanged += WeakrefCallable(self.winforms_checked_changed)

    def winforms_checked_changed(self, sender, event):
        self.interface.on_change()

    def get_text(self):
        value = self.native.Text
        # Normalize a standalone ZERO WIDTH SPACE to an empty string.
        if value == "\u200b":
            return ""
        return value

    def set_text(self, text):
        if text == "":
            # An empty label would cause the widget's height to collapse, so display a
            # Unicode ZERO WIDTH SPACE instead.
            text = "\u200b"
        self.native.Text = text

    def get_value(self):
        return self.native.Checked

    def set_value(self, value):
        self.native.Checked = value

    def rehint(self):
        self.interface.intrinsic.width = self.scale_out(
            at_least(self.native.PreferredSize.Width), ROUND_UP
        )
        self.interface.intrinsic.height = self.scale_out(
            self.native.PreferredSize.Height, ROUND_UP
        )
