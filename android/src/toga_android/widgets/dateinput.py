import weakref
from datetime import UTC, date, datetime, time

from java import dynamic_proxy, jlong
from java.util import Arrays

from .base import suppress_reference_error
from .internal.pickers import PickerBase

try:
    from com.google.android.material import R as MaterialR
    from com.google.android.material.datepicker import (
        CalendarConstraints,
        CompositeDateValidator,
        DateValidatorPointBackward,
        DateValidatorPointForward,
        MaterialDatePicker,
        MaterialPickerOnPositiveButtonClickListener,
    )
except ImportError:  # pragma: no cover
    # If you've got an older project that doesn't include the Material library,
    # this import will fail. We can't validate that in CI, so it's marked no cover
    MaterialPickerOnPositiveButtonClickListener = None


# MaterialDatePicker represents a date as midnight UTC, in milliseconds.
def py_date(native_date):
    return datetime.fromtimestamp(native_date / 1000, UTC).date()


def native_date(py_date):
    return int(datetime.combine(py_date, time.min, UTC).timestamp() * 1000)


if MaterialPickerOnPositiveButtonClickListener is not None:  # pragma: no branch

    class DatePickerListener(
        dynamic_proxy(MaterialPickerOnPositiveButtonClickListener)
    ):
        def __init__(self, impl):
            super().__init__()
            self.impl = weakref.proxy(impl)

        def onPositiveButtonClick(self, selection):
            with suppress_reference_error():
                self.impl.interface.value = py_date(selection)


class DateInput(PickerBase):
    @classmethod
    def _get_icon(cls):
        return MaterialR.drawable.material_ic_calendar_black_24dp

    def create(self):
        super().create()

        # Dummy initial values
        self.native.setText("2000-01-01")
        self._min_date = date(1800, 1, 1)
        self._max_date = date(8999, 12, 31)

    def get_value(self):
        return date.fromisoformat(str(self.native.getText()))

    def set_value(self, value):
        self.native.setText(value.isoformat())
        self.interface.on_change()

    def get_min_date(self):
        return self._min_date

    def set_min_date(self, value):
        self._min_date = value

    def get_max_date(self):
        return self._max_date

    def set_max_date(self, value):
        self._max_date = value

    def _create_dialog(self):
        native_min = native_date(self._min_date)
        native_max = native_date(self._max_date)

        # The start and end only limit which months are shown. The validator limits
        # which days can be selected.
        constraints = (
            CalendarConstraints.Builder()
            .setStart(native_min)
            .setEnd(native_max)
            .setValidator(
                CompositeDateValidator.allOf(
                    Arrays.asList(
                        DateValidatorPointForward.from_(native_min),
                        DateValidatorPointBackward.before(native_max),
                    )
                )
            )
            .build()
        )
        dialog = (
            MaterialDatePicker.Builder.datePicker()
            .setSelection(jlong(native_date(self.get_value())))
            .setCalendarConstraints(constraints)
            .build()
        )
        dialog.addOnPositiveButtonClickListener(DatePickerListener(self))
        return dialog
