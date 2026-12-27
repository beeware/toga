from decimal import ROUND_UP

import System.Windows.Forms as WinForms
from System.Drawing import Bitmap, Size
from travertino.size import at_least

from toga.colors import TRANSPARENT
from toga.handlers import WeakrefCallable

from .base import Widget


class Button(Widget):
    def create(self):
        self.native = WinForms.Button()
        self.native.AutoSizeMode = WinForms.AutoSizeMode.GrowAndShrink
        # If the button is narrower than its text, end the text with "…".
        self.native.AutoEllipsis = True
        self.native.Click += WeakrefCallable(self.winforms_click)

        self._icon = None

    def winforms_click(self, sender, event):
        self.interface.on_press()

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

    def get_icon(self):
        return self._icon

    def set_icon(self, icon):
        self._icon = icon
        if icon:
            self.native.Image = Bitmap(
                icon._impl.bitmap,
                Size(self.scale_in(32), self.scale_in(32)),
            )
        else:
            self.native.Image = None

    # Refreshing could change icon DPI, which means that the
    # icon should be reassigned by the new scale.
    def refresh(self):
        super().refresh()
        if self._icon:
            self.native.Image = Bitmap(
                self._icon._impl.bitmap,
                Size(self.scale_in(32), self.scale_in(32)),
            )

    def set_background_color(self, color):
        super().set_background_color(None if color in {None, TRANSPARENT} else color)

    def rehint(self):
        self.interface.intrinsic.width = self.scale_out(
            at_least(self.native.PreferredSize.Width), ROUND_UP
        )
        self.interface.intrinsic.height = self.scale_out(
            self.native.PreferredSize.Height, ROUND_UP
        )
