import datetime
from ctypes import byref
from ctypes.wintypes import SIZE
from decimal import ROUND_UP

import System.Windows.Forms as WinForms
from System import DateTime as WinDateTime
from travertino.size import at_least

from toga.handlers import WeakrefCallable

from ..libs.user32 import SendMessageW
from ..libs.win32constants import DTM_GETIDEALSIZE
from .base import Widget


def py_date(native_date):
    return datetime.date(native_date.Year, native_date.Month, native_date.Day)


def native_date(py_date):
    return WinDateTime(py_date.year, py_date.month, py_date.day)


def ideal_width(native):
    # .NET only measures a DateTimePicker's height, but the native control can tell us
    # the width it needs to show its value without clipping.
    size = SIZE()
    SendMessageW(int(native.Handle.ToString()), DTM_GETIDEALSIZE, 0, byref(size))
    return size.cx


class DateInput(Widget):
    def create(self):
        self.native = WinForms.DateTimePicker()
        self.native.ValueChanged += WeakrefCallable(self.winforms_value_changed)

    def get_value(self):
        return py_date(self.native.Value)

    def set_value(self, value):
        self.native.Value = native_date(value)

    def get_min_date(self):
        return py_date(self.native.MinDate)

    def set_min_date(self, value):
        self.native.MinDate = native_date(value)

    def get_max_date(self):
        return py_date(self.native.MaxDate)

    def set_max_date(self, value):
        self.native.MaxDate = native_date(value)

    def rehint(self):
        self.interface.intrinsic.width = self.scale_out(
            at_least(ideal_width(self.native)), ROUND_UP
        )
        self.interface.intrinsic.height = self.scale_out(
            self.native.PreferredSize.Height, ROUND_UP
        )

    def winforms_value_changed(self, sender, event):
        self.interface.on_change()
