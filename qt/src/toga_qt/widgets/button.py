from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QPushButton,
    QStyle,
    QStyleOptionButton,
    QStylePainter,
)
from travertino.size import at_least

from .base import Widget


class TogaButton(QPushButton):
    def paintEvent(self, event):
        # Draw the button as Qt does, but if it's narrower than its text, end the text
        # with "…".
        option = QStyleOptionButton()
        self.initStyleOption(option)
        rect = self.style().subElementRect(
            QStyle.SubElement.SE_PushButtonContents, option, self
        )
        option.text = self.fontMetrics().elidedText(
            option.text, Qt.TextElideMode.ElideRight, rect.width()
        )
        QStylePainter(self).drawControl(QStyle.ControlElement.CE_PushButton, option)


class Button(Widget):
    def create(self):
        self.native = TogaButton()
        self.native.setIconSize(QSize(32, 32))

        self.native.clicked.connect(self.clicked)

        self._icon = None

    def clicked(self):
        self.interface.on_press()

    def get_text(self):
        return str(self.native.text())

    def set_text(self, text):
        self.native.setText(text)

    def get_icon(self):
        return self._icon

    def set_icon(self, icon):
        if icon is not None:
            self.native.setIcon(icon._impl.native)
        else:
            self.native.setIcon(QIcon())
        # Qt does not round-trip the same instance of the icon back.
        self._icon = icon

    def rehint(self):
        width = self.native.sizeHint().width()
        height = self.native.sizeHint().height()

        self.interface.intrinsic.width = at_least(width)
        # Height of a button is known.
        self.interface.intrinsic.height = height

    def set_color(self, color):
        super().set_color(color)

    def set_background_color(self, color):
        if color == "transparent":
            color = None
        super().set_background_color(color)
