import weakref
from decimal import ROUND_UP

from android.graphics import Color
from android.os import Build
from android.text import InputType, TextWatcher
from android.view import Gravity, View
from android.widget import LinearLayout
from java import dynamic_proxy

from toga.colors import TRANSPARENT
from toga.constants import Autofill
from toga_android.colors import native_color

from ..keys import toga_key
from .base import suppress_reference_error
from .label import TextViewWidget

try:
    from com.google.android.material.textfield import (
        TextInputEditText,
        TextInputLayout,
    )
except ImportError:  # pragma: no cover
    # If you've got an older project that doesn't include the Material library,
    # this import will fail. We can't validate that in CI, so it's marked no cover
    TextInputEditText = None
    TextInputLayout = None

# The values of View's AUTOFILL_HINT_* constants, which don't exist before API level 26.
# Android has no constant for a new password; "newPassword" is the value of androidx's
# HintConstants.AUTOFILL_HINT_NEW_PASSWORD.
AUTOFILL_HINTS = {
    Autofill.USERNAME: "username",
    Autofill.EMAIL: "emailAddress",
    Autofill.CURRENT_PASSWORD: "password",
    Autofill.NEW_PASSWORD: "newPassword",
}


class TogaTextWatcher(dynamic_proxy(TextWatcher)):
    def __init__(self, impl):
        super().__init__()
        self.impl = weakref.proxy(impl)

    def beforeTextChanged(self, _charSequence, _start, _count, _after):
        pass

    def afterTextChanged(self, _editable):
        with suppress_reference_error():
            self.impl._on_change()

    def onTextChanged(self, _charSequence, _start, _before, _count):
        pass


class TogaKeyListener(dynamic_proxy(View.OnKeyListener)):
    def __init__(self, impl):
        super().__init__()
        self.impl = weakref.proxy(impl)

    def onKey(self, _view, _key, _event):
        with suppress_reference_error():
            event_info = toga_key(_event)
            if event_info is None:
                pass  # pragma: nocover
            else:
                key_pressed = event_info["key"].value
                if (key_pressed == "<enter>" or key_pressed == "numpad:enter") and (
                    int(_event.getAction()) == 1
                ):
                    self.impl._on_confirm()
        return False


class TogaFocusListener(dynamic_proxy(View.OnFocusChangeListener)):
    def __init__(self, impl):
        super().__init__()
        self.impl = weakref.proxy(impl)

    def onFocusChange(self, view, has_focus):
        with suppress_reference_error():
            if has_focus:
                self.impl._on_gain_focus()
            else:
                self.impl._on_lose_focus()


class TextInput(TextViewWidget):
    def __init__(self, interface):
        super().__init__(interface)

        # TextInputLayout draws the outline around the field. Fill it with the field,
        # so the outline is the size that the layout gives the widget.
        self.native_toplevel = self.native_layout
        self.native_layout.addView(
            self.native,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.MATCH_PARENT,
            ),
        )

    def create(self, input_type=InputType.TYPE_CLASS_TEXT):
        self.require_material(TextInputLayout, "TextInputLayout")

        self.native_layout = TextInputLayout(self._native_activity)
        # Don't turn the placeholder into a floating label.
        self.native_layout.setHintEnabled(False)

        # The layout's context has the theme for the field inside it.
        self.native = TextInputEditText(self.native_layout.getContext())
        self.native.setInputType(input_type)
        self.cache_textview_defaults()

        self.native.addTextChangedListener(TogaTextWatcher(self))
        self.native.setOnKeyListener(TogaKeyListener(self))
        self.native.setOnFocusChangeListener(TogaFocusListener(self))

    def set_enabled(self, value):
        # This also sets the enabled state of the field inside the layout.
        self.native_layout.setEnabled(value)

    def set_background_color(self, color):
        # Fill the outline, rather than the rectangle around it.
        self.native_layout.setBoxBackgroundColor(
            Color.TRANSPARENT if color in (None, TRANSPARENT) else native_color(color)
        )

    def get_value(self):
        return str(self.native.getText())

    def set_value(self, value):
        self.native.setText(value)

    def get_readonly(self):
        return not self.native.isFocusable()

    def set_readonly(self, readonly):
        if readonly:
            # Implicitly calls setFocusableInTouchMode(False)
            self.native.setFocusable(False)
            # Add TYPE_TEXT_FLAG_NO_SUGGESTIONS to the input type to disable suggestions
            input_type = (
                self.native.getInputType() | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
            )
            self.native.setInputType(input_type)
        else:
            # Implicitly calls setFocusable(True)
            self.native.setFocusableInTouchMode(True)
            # Remove TYPE_TEXT_FLAG_NO_SUGGESTIONS to enable suggestions
            input_type = (
                self.native.getInputType() & ~InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
            )
            self.native.setInputType(input_type)

    def get_placeholder(self):
        return str(self.native.getHint())

    def set_placeholder(self, value):
        self.native.setHint(value)

    def set_autofill(self, value):
        # Autofill hints were added in API level 26. We only run the test suite on
        # API 31, so we need to disable branch coverage.
        if Build.VERSION.SDK_INT >= 26:  # pragma: no branch
            # An empty list clears the hints.
            hints = [] if value is None else [AUTOFILL_HINTS[value]]
            self.native.setAutofillHints(hints)

    def set_text_align(self, value):
        self.set_textview_alignment(value, Gravity.CENTER_VERTICAL)

    def set_error(self, error_message):
        self.native.setError(error_message)

    def clear_error(self):
        self.native.setError(None)

    def is_valid(self):
        return self.native.getError() is None

    def _on_change(self):
        self.interface._value_changed()

    def _on_confirm(self):
        self.interface.on_confirm()

    def _on_gain_focus(self):
        self.interface.on_gain_focus()

    def _on_lose_focus(self):
        self.interface.on_lose_focus()

    def rehint(self):
        self.native_layout.measure(
            View.MeasureSpec.UNSPECIFIED, View.MeasureSpec.UNSPECIFIED
        )
        self.interface.intrinsic.height = self.scale_out(
            self.native_layout.getMeasuredHeight(), ROUND_UP
        )
