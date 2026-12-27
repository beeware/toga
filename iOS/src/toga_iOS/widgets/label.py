from math import ceil

from rubicon.objc import CGRect, NSInteger, NSMakeRect, objc_method, send_super
from travertino.size import at_least

from toga.constants import PRE_WRAP
from toga_iOS.colors import native_color
from toga_iOS.libs import (
    NSLineBreakByClipping,
    NSLineBreakByWordWrapping,
    NSTextAlignment,
    UILabel,
)
from toga_iOS.widgets.base import Widget


class TogaLabel(UILabel):
    @objc_method
    def drawTextInRect_(self, rect: CGRect) -> None:
        # Evaluate the size of the rectangle needed to actually render the text
        minimal_rect = send_super(
            __class__,
            self,
            "textRectForBounds:limitedToNumberOfLines:",
            self.bounds,
            self.numberOfLines,
            restype=CGRect,
            argtypes=[CGRect, NSInteger],
        )
        # Draw using the minimal rectangle. As this has the minimum height,
        # drawn at the origin, it results in the text being drawn at the top
        # of the available rectangle.
        send_super(__class__, self, "drawTextInRect:", minimal_rect, argtypes=[CGRect])


class Label(Widget):
    def create(self):
        self.native = TogaLabel.new()

        # Add the layout constraints
        self.add_constraints()

    def set_text_align(self, value):
        self.native.textAlignment = NSTextAlignment(value)

    def set_color(self, value):
        self.native.textColor = native_color(value)

    def set_font(self, font):
        self.native.font = font._impl.native

    def get_text(self):
        value = str(self.native.text)
        if value == "\u200b":
            return ""
        return value

    def set_text(self, value):
        if value == "":
            value = "\u200b"
        self.native.text = value

    def rehint(self):
        lines = len(self.interface.text.split("\n"))
        if self.interface.style.white_space == PRE_WRAP:
            # Allow any number of lines, breaking between words.
            self.native.numberOfLines = 0
            self.native.lineBreakMode = NSLineBreakByWordWrapping
            self.interface.intrinsic.height_for_width = self.height_for_width
        else:
            # Only allow the lines in the text; if they don't fit, clip.
            self.native.numberOfLines = lines
            self.native.lineBreakMode = NSLineBreakByClipping
            self.interface.intrinsic.height_for_width = None

        # Ask the widget for the rendered size of the text, provided infinite
        # available space but a fixed number of lines
        fitting_size = self.native.textRectForBounds(
            NSMakeRect(0, 0, 100000, 100000),
            limitedToNumberOfLines=lines,
        ).size

        # print(
        #     f"REHINT label {self} {self.get_text()!r} "
        #     f"{fitting_size.width} {fitting_size.height}"
        # )
        self.interface.intrinsic.width = at_least(ceil(fitting_size.width))
        self.interface.intrinsic.height = ceil(fitting_size.height)

    def height_for_width(self, width):
        return ceil(
            self.native.textRectForBounds(
                NSMakeRect(0, 0, width, 100000), limitedToNumberOfLines=0
            ).size.height
        )
