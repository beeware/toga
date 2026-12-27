import weakref
from decimal import ROUND_UP

from android.text import TextUtils
from android.view import View
from android.widget import CompoundButton
from java import dynamic_proxy
from travertino.size import at_least

from .base import ContainedWidget, suppress_reference_error
from .label import TextViewWidget

try:
    from com.google.android.material.materialswitch import MaterialSwitch
except ImportError:  # pragma: no cover
    # If you've got an older project that doesn't include the Material library,
    # this import will fail. We can't validate that in CI, so it's marked no cover
    MaterialSwitch = None


class OnCheckedChangeListener(dynamic_proxy(CompoundButton.OnCheckedChangeListener)):
    def __init__(self, impl):
        super().__init__()
        self._impl = weakref.proxy(impl)

    def onCheckedChanged(self, _button, _checked):
        with suppress_reference_error():
            self._impl.interface.on_change()


class Switch(TextViewWidget, ContainedWidget):
    focusable = False

    def create(self):
        self.require_material(MaterialSwitch, "MaterialSwitch")

        self.native = MaterialSwitch(self._native_activity)
        self.native.setOnCheckedChangeListener(OnCheckedChangeListener(self))
        # If the switch is narrower than its text, end the text with "…".
        self.native.setEllipsize(TextUtils.TruncateAt.END)
        self.cache_textview_defaults()

    def get_text(self):
        return str(self.native.getText())

    def set_text(self, text):
        # When changing the text, Android needs a `setSingleLine(False)` call in order
        # to be willing to recompute the width of the text. Without the call, it will
        # constrain the new text to have the same line width as the old text, resulting
        # in unnecessary creation of new lines. In other words, `setSingleLine(False)`
        # is required to get the text to truly **use** one single line!
        self.native.setSingleLine(False)
        self.native.setText(str(text))
        # Ellipsizing needs a line limit; allow one line per line of text.
        self.native.setMaxLines(len(str(text).split("\n")))

    def get_value(self):
        return self.native.isChecked()

    def set_value(self, value):
        self.native.setChecked(bool(value))

    def rehint(self):
        self.native.measure(View.MeasureSpec.UNSPECIFIED, View.MeasureSpec.UNSPECIFIED)
        self.interface.intrinsic.width = self.scale_out(
            at_least(self.native.getMeasuredWidth()), ROUND_UP
        )
        self.interface.intrinsic.height = self.scale_out(
            self.native.getMeasuredHeight(), ROUND_UP
        )
