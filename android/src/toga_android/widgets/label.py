from decimal import ROUND_UP

from android.os import Build
from android.text import Layout
from android.util import TypedValue
from android.view import Gravity, View
from android.widget import TextView
from travertino.size import at_least

from toga.constants import JUSTIFY
from toga_android.colors import native_color

from .base import Widget, android_text_align


def set_textview_font(textview, font, default_typeface, default_size):
    textview.setTypeface(font.typeface(default=default_typeface))
    textview.setTextSize(TypedValue.COMPLEX_UNIT_PX, font.size(default=default_size))


def px_to_sp(px, metrics):
    # Android 14 (API level 34) scales large text non-linearly, so dividing by the
    # scaled density doesn't undo it.
    if Build.VERSION.SDK_INT >= 34:  # pragma: no cover
        return TypedValue.deriveDimension(TypedValue.COMPLEX_UNIT_SP, px, metrics)
    return px / metrics.scaledDensity


class TextViewWidget(Widget):
    def cache_textview_defaults(self):
        # Keep the colors for every state, so that disabled text looks disabled.
        self._default_text_color = self.native.getTextColors()
        # Keep the default text size in SP, so that it follows a change to the system
        # font scale while the app is running.
        self._default_text_size = px_to_sp(
            self.native.getTextSize(), self.native.getResources().getDisplayMetrics()
        )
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
        self.cache_textview_defaults()

    def get_text(self):
        return self.native.getText()

    def set_text(self, value):
        self.native.setText(value)

    def rehint(self):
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
