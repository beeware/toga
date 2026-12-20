from contextlib import contextmanager

from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QComboBox,
    QStyle,
    QStyleOptionComboBox,
    QStylePainter,
)
from travertino.size import at_least

from .base import Widget


class TogaComboBox(QComboBox):
    def paintEvent(self, event):
        # Draw the combo box as Qt does, but if it's narrower than its text, end the
        # text with "…".
        painter = QStylePainter(self)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        rect = self.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox,
            option,
            QStyle.SubControl.SC_ComboBoxEditField,
            self,
        )
        option.currentText = self.fontMetrics().elidedText(
            option.currentText, Qt.TextElideMode.ElideRight, rect.width()
        )
        painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, option)


class Selection(Widget):
    def create(self):
        self.native = TogaComboBox()
        self.native.currentIndexChanged.connect(self.qt_on_current_index_changed)
        self._item_id_count = 0
        self._last_selected_item_id = 0

        self._send_notifications = True
        # QComboBox uses default background and foreground roles to draw the dropdown,
        # so we need to explicitly override.
        self._background_color_role = QPalette.ColorRole.Button
        self._foreground_color_role = QPalette.ColorRole.ButtonText

    @contextmanager
    def suspend_notifications(self):
        self._send_notifications = False
        yield
        self._send_notifications = True

    def qt_on_current_index_changed(self):
        # Insertions can change the current index, but we should only keep track
        # of things if the current change is an actual change in the *item*, not
        # just the index.
        if self._last_selected_item_id != self.native.currentData():
            if self._send_notifications:
                self.interface.on_change()
            self._last_selected_item_id = self.native.currentData()

    def source_clear(self):
        self.native.clear()

    def source_insert(self, *, index, item):
        self._item_id_count += 1
        self.native.insertItem(
            index, self.interface._title_for_item(item), self._item_id_count
        )

    def source_change(self, *, item):
        index = self.interface._items.index(item)
        self.native.setItemText(index, self.interface._title_for_item(item))
        self.interface.refresh()

    def source_remove(self, *, index, item):
        current_index = self.native.currentIndex()
        with self.suspend_notifications():
            self.native.removeItem(index)
        if index == current_index:
            if self.native.count() > 0:
                self.native.setCurrentIndex(0)
            else:
                self.interface.on_change()

    def select_item(self, index, item):
        self.native.setCurrentIndex(index)

    def get_selected_index(self):
        index = self.native.currentIndex()
        return None if index == -1 else index

    def rehint(self):
        # Qt only sizes the hint to the full item list under the AdjustToContents
        # policy. However, that policy also schedules a deferred adjustSize() 20ms
        # after any change to the items, which would override the geometry set by
        # Toga's layout. Use the policy only to read the hint (changing the policy
        # forces Qt to recompute it), then revert to the default policy, under which
        # the deferred adjustment is a no-op.
        self.native.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        content_size = self.native.sizeHint()
        self.native.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToContentsOnFirstShow
        )
        self.interface.intrinsic.width = at_least(content_size.width())
        self.interface.intrinsic.height = content_size.height()
