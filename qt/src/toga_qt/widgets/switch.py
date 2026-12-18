from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QStyle, QStyleOptionButton, QStylePainter
from travertino.size import at_least

from .base import Widget


class TogaCheckBox(QCheckBox):
    def paintEvent(self, event):
        # Draw the check box as Qt does, but if it's narrower than its text, end the
        # text with "…".
        option = QStyleOptionButton()
        self.initStyleOption(option)
        rect = self.style().subElementRect(
            QStyle.SubElement.SE_CheckBoxContents, option, self
        )
        option.text = self.fontMetrics().elidedText(
            option.text, Qt.TextElideMode.ElideRight, rect.width()
        )
        QStylePainter(self).drawControl(QStyle.ControlElement.CE_CheckBox, option)


class Switch(Widget):
    def create(self):
        self.native = TogaCheckBox()
        self.native.setText("\u200b")
        self.native.setMinimumHeight(self.native.sizeHint().height())
        self.native.setText("")
        self.native.checkStateChanged.connect(self.qt_on_change)

    def qt_on_change(self, state):
        self.interface.on_change()

    def get_text(self):
        return self.native.text()

    def set_text(self, text):
        self.native.setText(text)
        self.refresh()

    def get_value(self):
        return self.native.isChecked()

    def set_value(self, value):
        self.native.setChecked(value)

    def rehint(self):
        content_size = self.native.sizeHint()
        self.interface.intrinsic.width = at_least(content_size.width())
        self.interface.intrinsic.height = content_size.height()
