from decimal import ROUND_UP

from android.os import Build
from android.text import Layout, TextUtils
from android.util import TypedValue
from android.view import Gravity, View
from android.widget import TextView
from travertino.size import at_least

from toga.constants import JUSTIFY
from toga_android.colors import native_color
from toga_android.fonts import px_to_sp

from .base import Widget, android_text_align


def set_textview_font(textview, font, default_typeface, default_size):
    textview.setTypeface(font.typeface(default=default_typeface))
    textview.setTextSize(TypedValue.COMPLEX_UNIT_PX, font.size(default=default_size))


class TextViewWidget(Widget):
    def cache_textview_defaults(self):
        # Keep the colors for every state, so that disabled text looks disabled.
        self._default_text_color = self.native.getTextColors()
        # Keep the default text size in SP, so that it follows a change to the system
        # font scale while the app is running.
        self._default_text_size = px_to_sp(self.native.getTextSize())
        self._default_typeface = self.native.getTypeface()

    def set_font(self, font):
        default_size = TypedValue.applyDimension(
            TypedValue.COMPLEX_UNIT_SP,
            self._default_text_size,
            self.native.getResources().getDisplayMetrics(),
        )
        set_textview_font(self.native, font._impl, self._default_typeface, default_size)

    def set_color(self, value):
        if value is None:
            self.native.setTextColor(self._default_text_color)
        else:
            self.native.setTextColor(native_color(value))

    def set_textview_alignment(self, value, vertical_gravity):
        # Justified text wasn't added until API level 26.
        # We only run the test suite on API 31, so we need to disable branch coverage.
        if Build.VERSION.SDK_INT >= 26:  # pragma: no branch
            self.native.setJustificationMode(
                Layout.JUSTIFICATION_MODE_INTER_WORD
                if value == JUSTIFY
                else Layout.JUSTIFICATION_MODE_NONE
            )

        self.native.setGravity(vertical_gravity | android_text_align(value))


class Label(TextViewWidget):
    def create(self):
        self.native = TextView(self._native_activity)
        # If the label is narrower than its text, end the text with "…".
        self.native.setEllipsize(TextUtils.TruncateAt.END)
        self.cache_textview_defaults()

    def get_text(self):
        return self.native.getText()

    def set_text(self, value):
        self.native.setText(value)

    def rehint(self):
        # Don't let the TextView wrap the text onto lines that the label's height
        # hides; the ellipsis shows that it's been cut off.
        self.native.setMaxLines(len(self.interface.text.split("\n")))
        # Ask the Android TextView first for its minimum possible height.
        # This is the height with word-wrapping disabled.
        self.native.measure(View.MeasureSpec.UNSPECIFIED, View.MeasureSpec.UNSPECIFIED)
        min_height = self.native.getMeasuredHeight()
        self.interface.intrinsic.height = self.scale_out(min_height, ROUND_UP)
        # Ask it how wide it would be if it had to be the minimum height.
        self.native.measure(
            View.MeasureSpec.UNSPECIFIED,
            View.MeasureSpec.makeMeasureSpec(min_height, View.MeasureSpec.AT_MOST),
        )
        self.interface.intrinsic.width = self.scale_out(
            at_least(self.native.getMeasuredWidth()), ROUND_UP
        )

    def set_text_align(self, value):
        self.set_textview_alignment(value, Gravity.TOP)
