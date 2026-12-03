import re
from abc import ABC, abstractmethod
from datetime import UTC, date, datetime, time, timedelta

from android.widget import GridView
from com.google.android.material import R as MaterialR
from java import jclass

from .base import find_view_by_type
from .label import LabelProbe
from .properties import toga_color


def py_date(native_date):
    return datetime.fromtimestamp(native_date / 1000, UTC).date()


def native_date(py_date):
    return int(datetime.combine(py_date, time.min, UTC).timestamp() * 1000)


class DateTimeInputProbe(LabelProbe, ABC):
    native_class = jclass("com.google.android.material.textfield.TextInputEditText")
    default_font_size = 16
    minimum_required_height = 56

    def assert_container(self, container):
        assert self.widget._impl.container is container._impl.container
        assert (
            self.native_toplevel.getParent() is container._impl.container.native_content
        )
        # TextInputLayout puts the field inside an inner frame.
        assert self.native.getParent().getParent() is self.native_toplevel

    @property
    def background_color(self):
        return toga_color(self.native_toplevel.getBoxBackgroundColor())

    @property
    @abstractmethod
    def _ok_button_id(self):
        pass

    @abstractmethod
    async def _check_dialog_value(self):
        pass

    @abstractmethod
    async def _change_dialog_value(self):
        pass

    async def change(self, delta):
        try:
            self.native.performClick()
            dialog = self._dialog

            # Tapping twice doesn't open a second dialog.
            self.native.performClick()
            assert self._dialog is dialog

            await self.redraw("Show dialog")
            assert dialog.getDialog().isShowing()

            await self._check_dialog_value()
            await self._change_dialog_value(delta)

            dialog.getDialog().findViewById(self._ok_button_id).performClick()
            await self.redraw("Click OK")
            assert dialog.getDialog() is None
        except Exception:
            self._dialog.dismissAllowingStateLoss()  # Clean up for the next test
            raise

    @property
    def _dialog(self):
        return self.widget._impl._dialog


class DateInputProbe(DateTimeInputProbe):
    supports_limits = True
    _ok_button_id = MaterialR.id.confirm_button

    @property
    def value(self):
        text = str(self.native.getText())
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", text)
        return date.fromisoformat(text)

    @property
    def min_value(self):
        value = self.widget.min
        assert self._can_select(value)
        assert not self._can_select(value - timedelta(days=1))
        return value

    @property
    def max_value(self):
        value = self.widget.max
        assert self._can_select(value)
        assert not self._can_select(value + timedelta(days=1))
        return value

    def _can_select(self, value):
        dialog = self.widget._impl._create_dialog()
        constraints = dialog.getArguments().getParcelable("CALENDAR_CONSTRAINTS_KEY")
        return constraints.getDateValidator().isValid(native_date(value))

    async def _check_dialog_value(self):
        assert py_date(self._dialog.getSelection()) == self.value

    async def _change_dialog_value(self, delta):
        new_value = self.value + timedelta(days=delta)
        months = self._dialog.getDialog().findViewById(
            MaterialR.id.mtrl_calendar_months
        )
        grid = find_view_by_type(months, GridView)
        items = [
            grid.getItemAtPosition(position) for position in range(grid.getCount())
        ]
        if native_date(new_value) not in items:
            raise ValueError("Cannot cross month boundaries")

        grid.performItemClick(None, items.index(native_date(new_value)), 0)
        await self.redraw(f"Change value by {delta} days")
