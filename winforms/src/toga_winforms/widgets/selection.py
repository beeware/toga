from contextlib import contextmanager
from decimal import ROUND_UP

import System.Windows.Forms as WinForms
from travertino.size import at_least

from toga.handlers import WeakrefCallable

from .base import Widget


class Selection(Widget):
    def create(self):
        self.native = WinForms.ComboBox()
        self.native.DropDownStyle = WinForms.ComboBoxStyle.DropDownList
        self.native.SelectedIndexChanged += WeakrefCallable(
            self.winforms_selected_index_changed
        )
        self._send_notifications = True

    def winforms_selected_index_changed(self, sender, event):
        self.on_change()

    @contextmanager
    def suspend_notifications(self):
        self._send_notifications = False
        yield
        self._send_notifications = True

    def on_change(self):
        if self._send_notifications:
            self.interface.on_change()

    def source_clear(self):
        self.native.Items.Clear()
        self.on_change()

    def source_insert(self, *, index, item):
        self.native.Items.Insert(index, self.interface._title_for_item(item))

        # WinfForm.ComboBox does not select the first item, so it's done here.
        if self.native.SelectedIndex == -1:
            self.native.SelectedIndex = 0

    def source_change(self, *, item):
        index = self.interface._items.index(item)
        with self.suspend_notifications():
            self.source_insert(index=index, item=item)
            self.source_remove(index=index + 1, item=item)

        # Changing the item text can change the layout size.
        self.interface.refresh()

    def source_remove(self, *, index, item):
        selection_change = self.get_selected_index() == index
        self.native.Items.RemoveAt(index)

        # Removing the selected item will initially cause *nothing* to be selected.
        # Select an adjacent item if there is one.
        if selection_change:
            if self.native.Items.Count == 0:
                self.on_change()
            else:
                self.native.SelectedIndex = max(0, index - 1)

    def select_item(self, index, item):
        self.native.SelectedIndex = index

    def get_selected_index(self):
        index = self.native.SelectedIndex
        return None if index == -1 else index

    def rehint(self):
        # .NET doesn't measure a ComboBox's width, so measure the widest item, then
        # add the drop-down button, and the borders .NET uses for the ComboBox's height.
        text_width = max(
            (
                WinForms.TextRenderer.MeasureText(item, self.native.Font).Width
                for item in self.native.Items
            ),
            default=0,
        )
        width = (
            text_width
            + WinForms.SystemInformation.VerticalScrollBarWidth
            + 2 * WinForms.SystemInformation.FixedFrameBorderSize.Width
            + WinForms.SystemInformation.Border3DSize.Width
        )
        self.interface.intrinsic.width = self.scale_out(at_least(width), ROUND_UP)
        self.interface.intrinsic.height = self.scale_out(
            self.native.PreferredSize.Height, ROUND_UP
        )
