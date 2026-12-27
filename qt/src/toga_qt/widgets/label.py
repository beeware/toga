from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QLabel
from travertino.constants import TOP, TRANSPARENT
from travertino.size import at_least

from ..libs import qt_text_align
from .base import Widget


class TogaLabel(QLabel):
    def paintEvent(self, event):
        # If the label is narrower than its text, end each line with "…".
        rect = self.contentsRect()
        metrics = self.fontMetrics()
        lines = self.text().split("\n")
        if all(metrics.horizontalAdvance(line) <= rect.width() for line in lines):
            super().paintEvent(event)
        else:
            text = "\n".join(
                metrics.elidedText(line, Qt.TextElideMode.ElideRight, rect.width())
                for line in lines
            )
            self.style().drawItemText(
                QPainter(self),
                rect,
                self.alignment(),
                self.palette(),
                self.isEnabled(),
                text,
                self.foregroundRole(),
            )


class Label(Widget):
    def create(self):
        self.native = TogaLabel()
        self.native.setAutoFillBackground(True)
        # Background is not autofilled by default; but since we're
        # enabling it here, let the default color be transparent
        # so it autofills nothing.
        self._default_background_color = TRANSPARENT

    def get_text(self):
        return self.native.text()

    def set_text(self, value):
        self.native.setText(value)
        self.refresh()

    def rehint(self):
        content_size = self.native.sizeHint()
        self.interface.intrinsic.width = at_least(content_size.width())
        self.interface.intrinsic.height = content_size.height()

    def set_text_align(self, value):
        self.native.setAlignment(qt_text_align(value, TOP))
