from decimal import ROUND_UP

from android import R
from android.content.res import ColorStateList
from android.text import TextUtils
from android.view import View
from java import dynamic_proxy
from travertino.size import at_least

from toga.colors import TRANSPARENT
from toga_android.colors import native_color

from .label import TextViewWidget

try:
    from com.google.android.material.button import MaterialButton
except ImportError:  # pragma: no cover
    # If you've got an older project that doesn't include the Material library,
    # this import will fail. We can't validate that in CI, so it's marked no cover
    MaterialButton = None


class TogaOnClickListener(dynamic_proxy(View.OnClickListener)):
    def __init__(self, button_impl):
        super().__init__()
        self.button_impl = button_impl

    def onClick(self, _view):
        self.button_impl.interface.on_press()


class Button(TextViewWidget):
    focusable = False

    def create(self):
        self.require_material(MaterialButton, "MaterialButton")

        self.native = MaterialButton(self._native_activity)
        # A button shows text or an icon, never both, so it doesn't need a gap
        # between them. Without this, an icon is off-center.
        self.native.setCompoundDrawablePadding(0)
        # If the button is narrower than its text, end the text with "…", rather than
        # wrapping it onto a second line.
        self.native.setMaxLines(1)
        self.native.setEllipsize(TextUtils.TruncateAt.END)
        self._default_background_tint = self.native.getBackgroundTintList()
        self.native.setOnClickListener(TogaOnClickListener(button_impl=self))
        self.cache_textview_defaults()

        self._icon = None

    def get_text(self):
        return str(self.native.getText())

    def set_text(self, text):
        self.native.setText(text)

    def get_icon(self):
        return self._icon

    def set_icon(self, icon):
        self._icon = icon
        if icon:
            # Scale icon to to a 48x48 CSS pixel bitmap drawable.
            drawable = icon._impl.as_drawable(self, 48)
        else:
            drawable = None

        self.native.setCompoundDrawablesRelative(drawable, None, None, None)

    def set_enabled(self, value):
        self.native.setEnabled(value)

    def enabled_color(self, color, default):
        # Only use the custom color while the button is enabled. While it's disabled,
        # use the default color, which is faded by the theme.
        return ColorStateList(
            [[R.attr.state_enabled], []],
            [
                native_color(color),
                default.getColorForState([], default.getDefaultColor()),
            ],
        )

    def set_color(self, color):
        self.native.setTextColor(
            self._default_text_color
            if color is None
            else self.enabled_color(color, self._default_text_color)
        )

    def set_background_color(self, color):
        # MaterialButton draws its own background, so tint it rather than replacing
        # it. TRANSPARENT resets the button to its default color.
        self.native.setBackgroundTintList(
            self._default_background_tint
            if color in (None, TRANSPARENT)
            else self.enabled_color(color, self._default_background_tint)
        )

    def rehint(self):
        # The measured size includes the icon, and the padding around it.
        self.native.measure(
            View.MeasureSpec.UNSPECIFIED,
            View.MeasureSpec.UNSPECIFIED,
        )
        self.interface.intrinsic.width = self.scale_out(
            at_least(self.native.getMeasuredWidth()), ROUND_UP
        )
        self.interface.intrinsic.height = self.scale_out(
            self.native.getMeasuredHeight(), ROUND_UP
        )
