import weakref
from abc import ABC, abstractmethod
from decimal import ROUND_UP

from android.graphics import Color
from android.view import View
from android.widget import LinearLayout
from java import dynamic_proxy
from travertino.size import at_least

from toga.colors import TRANSPARENT
from toga_android.colors import native_color

from ..base import suppress_reference_error
from ..label import TextViewWidget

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


class TogaPickerClickListener(dynamic_proxy(View.OnClickListener)):
    def __init__(self, impl):
        super().__init__()
        self.impl = weakref.proxy(impl)

    def onClick(self, _):
        with suppress_reference_error():
            self.impl._show_dialog()


class PickerBase(TextViewWidget, ABC):
    @classmethod
    @abstractmethod
    def _get_icon(cls): ...

    @abstractmethod
    def _create_dialog(self): ...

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

    def create(self):
        if TextInputLayout is None:  # pragma: no cover
            raise RuntimeError(
                "Unable to import TextInputLayout. Ensure that the Material "
                "system package (com.google.android.material:material:1.12.0) "
                "is listed in your app's dependencies."
            )

        self._dialog = None
        self.native_layout = TextInputLayout(self._native_activity)
        # There's no label, so don't leave space for one.
        self.native_layout.setHintEnabled(False)
        self.native_layout.setStartIconDrawable(self._get_icon())

        # The layout's context has the theme for the field inside it.
        self.native = TextInputEditText(self.native_layout.getContext())
        self.native.setFocusable(False)
        self.native.setClickable(False)
        self.native.setCursorVisible(False)
        self.native.setFocusableInTouchMode(False)
        self.native.setLongClickable(False)
        self.native.setOnClickListener(TogaPickerClickListener(self))
        self.cache_textview_defaults()

    def _show_dialog(self):
        # The dialog can't be changed after it's been created, so create a new one each
        # time. If the user taps twice, don't open a second dialog on top of the first.
        if self._dialog is None or not self._dialog.isAdded():
            self._dialog = self._create_dialog()
            self._dialog.showNow(
                self._native_activity.getSupportFragmentManager(), None
            )

    def set_enabled(self, value):
        # This also sets the enabled state of the field inside the layout.
        self.native_layout.setEnabled(value)

    def set_background_color(self, color):
        # Fill the outline, rather than the rectangle around it.
        self.native_layout.setBoxBackgroundColor(
            Color.TRANSPARENT if color in (None, TRANSPARENT) else native_color(color)
        )

    def rehint(self):
        self.interface.intrinsic.width = at_least(300)
        self.native_layout.measure(
            View.MeasureSpec.UNSPECIFIED, View.MeasureSpec.UNSPECIFIED
        )
        self.interface.intrinsic.height = self.scale_out(
            self.native_layout.getMeasuredHeight(), ROUND_UP
        )
