from decimal import ROUND_UP

from android.content.res import ColorStateList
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
        if MaterialButton is None:  # pragma: no cover
            raise RuntimeError(
                "Unable to import MaterialButton. Ensure that the Material "
                "system package (com.google.android.material:material:1.12.0) "
                "is listed in your app's dependencies."
            )

        self.native = MaterialButton(self._native_activity)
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

    def set_background_color(self, color):
        # MaterialButton draws its own background, so tint it rather than replacing
        # it. TRANSPARENT resets the button to its default color.
        self.native.setBackgroundTintList(
            self._default_background_tint
            if color in (None, TRANSPARENT)
            else ColorStateList.valueOf(native_color(color))
        )

    def rehint(self):
        if self._icon:
            # Icons aren't considered "inside" the button, so they aren't part of the
            # "measured" size. Hardcode a button size of 48x48 pixels with 10px of
            # padding (in CSS pixels).
            self.interface.intrinsic.width = at_least(68)
            self.interface.intrinsic.height = 68
        else:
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
