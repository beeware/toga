import weakref
from decimal import ROUND_UP

from android.view import View
from android.widget import RelativeLayout
from java import dynamic_proxy

from toga.widgets.slider import IntSliderImpl

from .base import ContainedWidget, suppress_reference_error

try:
    from com.google.android.material.slider import (
        LabelFormatter,
        Slider as MaterialSlider,
    )
except ImportError:  # pragma: no cover
    # If you've got an older project that doesn't include the Material library,
    # this import will fail. We can't validate that in CI, so it's marked no cover
    MaterialSlider = None

# Implementation notes
# ====================
#
# The native widget's value must be a whole number of steps between valueFrom and
# valueTo, and valueFrom must be less than valueTo, otherwise it raises an exception
# when it's drawn. To keep within those rules for any range Toga allows, the native
# widget always counts whole steps from 0, and the IntSliderImpl base class converts
# between those integers and Toga's float values.


if MaterialSlider is not None:  # pragma: no branch

    class TogaOnChangeListener(dynamic_proxy(MaterialSlider.OnChangeListener)):
        def __init__(self, impl):
            super().__init__()
            self.impl = weakref.proxy(impl)

        def onValueChange(self, _slider, _value, _from_user):
            with suppress_reference_error():
                self.impl.on_change()

    class TogaOnSliderTouchListener(
        dynamic_proxy(MaterialSlider.OnSliderTouchListener)
    ):
        def __init__(self, impl):
            super().__init__()
            self.impl = weakref.proxy(impl)

        def onStartTrackingTouch(self, _slider):
            with suppress_reference_error():
                self.impl.interface.on_press()

        def onStopTrackingTouch(self, _slider):
            with suppress_reference_error():
                self.impl.interface.on_release()


class Slider(ContainedWidget, IntSliderImpl):
    focusable = False

    def __init__(self, interface):
        super().__init__(interface)
        # The native slider always has the same height, so center it vertically in
        # the space the layout gives the widget.
        layout_params = RelativeLayout.LayoutParams(
            RelativeLayout.LayoutParams.MATCH_PARENT,
            RelativeLayout.LayoutParams.WRAP_CONTENT,
        )
        layout_params.addRule(RelativeLayout.CENTER_VERTICAL)
        self.native.setLayoutParams(layout_params)

    def create(self):
        if MaterialSlider is None:  # pragma: no cover
            raise RuntimeError(
                "Unable to import the Material Slider. Ensure that the Material "
                "system package (com.google.android.material:material:1.12.0) "
                "is listed in your app's dependencies."
            )

        self.native = MaterialSlider(self._native_activity)
        self.native.setStepSize(1)
        # The native value isn't the value Toga reports, so don't show it.
        self.native.setLabelBehavior(LabelFormatter.LABEL_GONE)
        self.native.addOnChangeListener(TogaOnChangeListener(self))
        self.native.addOnSliderTouchListener(TogaOnSliderTouchListener(self))

    def get_int_value(self):
        return round(self.native.getValue())

    def set_int_value(self, value):
        self.native.setValue(value)

    def get_int_max(self):
        return round(self.native.getValueTo())

    def set_int_max(self, max):
        self.native.setValueTo(max)
        # Unlike SeekBar.setMax(), setValueTo() doesn't clip the current value.
        if self.native.getValue() > max:
            self.native.setValue(max)

    def set_ticks_visible(self, visible):
        self.native.setTickVisible(visible)

    def rehint(self):
        self.native.measure(View.MeasureSpec.UNSPECIFIED, View.MeasureSpec.UNSPECIFIED)
        self.interface.intrinsic.height = self.scale_out(
            self.native.getMeasuredHeight(), ROUND_UP
        )
