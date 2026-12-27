import weakref
from decimal import ROUND_UP

from android.graphics import Color
from android.text import InputType, TextWatcher
from android.view import Gravity, View
from android.widget import LinearLayout
from java import dynamic_proxy

from toga.colors import TRANSPARENT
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
        # set_readonly needs to know whether autocorrect is on. NumberInput, whose
        # interface has no autocorrect property, keeps this default.
        self._autocorrect = True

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
        else:
            # Implicitly calls setFocusable(True)
            self.native.setFocusableInTouchMode(True)
        self._set_no_suggestions()

    def set_autocorrect(self, value):
        self._autocorrect = value
        self._set_input_flag(InputType.TYPE_TEXT_FLAG_AUTO_CORRECT, value)
        self._set_no_suggestions()

    def set_autocapitalize(self, value):
        self._set_input_flag(InputType.TYPE_TEXT_FLAG_CAP_SENTENCES, value)

    def _set_no_suggestions(self):
        # Turn off suggestions in read-only inputs, and when autocorrect is off.
        # Android's own keyboard corrects multi-line inputs even without
        # TYPE_TEXT_FLAG_AUTO_CORRECT, and this flag is the only way to stop it.
        self._set_input_flag(
            InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS,
            self.get_readonly() or not self._autocorrect,
        )

    def _set_input_flag(self, flag, value):
        input_type = self.native.getInputType()
        input_type = (input_type | flag) if value else (input_type & ~flag)
        # Setting the input type of a password input resets its typeface.
        typeface = self.native.getTypeface()
        self.native.setInputType(input_type)
        self.native.setTypeface(typeface)

    def get_placeholder(self):
        return str(self.native.getHint())

    def set_placeholder(self, value):
        self.native.setHint(value)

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
