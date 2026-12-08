import re
from datetime import time

from android.view import View
from com.google.android.material import R as MaterialR

from .dateinput import DateTimeInputProbe


class TimeInputProbe(DateTimeInputProbe):
    supports_limits = False
    supports_seconds = False
    _ok_button_id = MaterialR.id.material_timepicker_ok_button

    @property
    def value(self):
        text = str(self.native.getText())
        assert re.fullmatch(r"\d{2}:\d{2}", text)
        return time.fromisoformat(text)

    async def _check_dialog_value(self):
        assert time(self._dialog.getHour(), self._dialog.getMinute()) == self.value

        # The AM/PM buttons are hidden in 24-hour mode.
        am_pm = self._dialog.getDialog().findViewById(
            MaterialR.id.material_clock_period_toggle
        )
        assert am_pm.getVisibility() == View.GONE

    async def _change_dialog_value(self, delta):
        new_minute = self._dialog.getMinute() + delta
        if not (0 <= new_minute <= 59):
            raise ValueError("Cannot cross minute boundaries")

        self._dialog.setMinute(new_minute)
        await self.redraw(f"Change value by {delta} minutes")
