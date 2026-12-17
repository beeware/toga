import itertools
import weakref
from copy import deepcopy
from math import degrees
from typing import NamedTuple

from android.graphics import (
    Bitmap,
    Canvas as A_Canvas,
    DashPathEffect,
    Matrix,
    Paint,
    Path,
)
from android.view import MotionEvent, View
from java import dynamic_proxy, jint
from java.io import ByteArrayOutputStream
from org.beeware.android import DrawHandlerView, IDrawHandler

from toga.colors import rgb
from toga.constants import Baseline, FillRule
from toga.widgets.canvas.geometry import arc_to_bezier, round_rect, sweepangle

from ..colors import native_color
from ..libs.events import PythonRunnable
from .base import Widget, suppress_reference_error

BLACK = jint(native_color(rgb(0, 0, 0)))


class State(NamedTuple):
    fill: Paint
    stroke: Paint
    transform: Matrix

    def __deepcopy__(self, memo):
        return type(self)(Paint(self.fill), Paint(self.stroke), Matrix())


class Context:
    def __init__(self, impl, native):
        self.native = native
        self.impl = impl
        self.path = Path()

        fill = Paint()
        fill.setAntiAlias(True)
        fill.setStyle(Paint.Style.FILL)
        fill.setColor(BLACK)

        stroke = Paint()
        stroke.setAntiAlias(True)
        stroke.setStyle(Paint.Style.STROKE)
        stroke.setStrokeWidth(1.0)
        stroke.setColor(BLACK)
        stroke.setStrokeMiter(10.0)

        self.states = [State(fill, stroke, Matrix())]
        self.reset_transform()

    @property
    def state(self):
        return self.states[-1]

    # Context management

    def save(self):
        self.native.save()
        self.states.append(deepcopy(self.state))

    def restore(self):
        self.native.restore()
        # Transform active path to current coordinates
        self.path.transform(self.state.transform)
        self.states.pop()

    # Setting attributes
    def set_fill_style(self, color):
        self.state.fill.setColor(jint(native_color(color)))

    def set_line_dash(self, line_dash):
        if line_dash:
            if len(line_dash) % 2:
                line_dash = line_dash * 2  # Avoid *= in case it's mutable
            effect = DashPathEffect(line_dash, 0)
        else:
            effect = None

        self.state.stroke.setPathEffect(effect)

    def set_line_width(self, line_width):
        self.state.stroke.setStrokeWidth(line_width)

    def set_stroke_style(self, color):
        self.state.stroke.setColor(jint(native_color(color)))

    # Basic paths

    def begin_path(self):
        self.path.reset()

    def close_path(self):
        self.path.close()

    def move_to(self, x, y):
        self.path.moveTo(x, y)

    def line_to(self, x, y):
        self._ensure_subpath(x, y)
        self.path.lineTo(x, y)

    def _ensure_subpath(self, x, y):
        if self.path.isEmpty():
            self.move_to(x, y)

    # Basic shapes

    def bezier_curve_to(self, cp1x, cp1y, cp2x, cp2y, x, y):
        self._ensure_subpath(cp1x, cp1y)
        self.path.cubicTo(cp1x, cp1y, cp2x, cp2y, x, y)

    def quadratic_curve_to(self, cpx, cpy, x, y):
        self._ensure_subpath(cpx, cpy)
        self.path.quadTo(cpx, cpy, x, y)

    def arc(self, x, y, radius, startangle, endangle, counterclockwise):
        self.ellipse(x, y, radius, radius, 0, startangle, endangle, counterclockwise)

    def ellipse(
        self,
        x,
        y,
        radiusx,
        radiusy,
        rotation,
        startangle,
        endangle,
        counterclockwise,
    ):
        matrix = Matrix()
        matrix.preTranslate(x, y)
        matrix.preRotate(degrees(rotation))
        matrix.preScale(radiusx, radiusy)
        matrix.preRotate(degrees(startangle))

        coords = list(
            itertools.chain(
                *arc_to_bezier(sweepangle(startangle, endangle, counterclockwise))
            )
        )
        matrix.mapPoints(coords)

        self.line_to(coords[0], coords[1])
        i = 2
        while i < len(coords):
            self.bezier_curve_to(*coords[i : i + 6])
            i += 6

    def rect(self, x, y, width, height):
        self.path.addRect(x, y, x + width, y + height, Path.Direction.CW)

    def round_rect(self, x, y, width, height, radii):
        round_rect(self, x, y, width, height, radii)

    # Drawing Paths

    def fill(self, fill_rule):
        self.path.setFillType(
            {
                FillRule.EVENODD: Path.FillType.EVEN_ODD,
                FillRule.NONZERO: Path.FillType.WINDING,
            }.get(fill_rule, Path.FillType.WINDING)
        )
        self.native.drawPath(self.path, self.state.fill)

    def stroke(self):
        # The stroke respects the canvas transform, so we don't need to scale it here.
        self.native.drawPath(self.path, self.state.stroke)

    # Transformations

    def rotate(self, radians):
        self.native.rotate(degrees(radians))

        # Update state transform
        self.state.transform.preRotate(degrees(radians))

        # Transform active path to current coordinates
        inverse = Matrix()
        inverse.setRotate(-degrees(radians))
        self.path.transform(inverse)

    def scale(self, sx, sy):
        # Can't apply inverse transform if scale is 0,
        # so use a small epsilon which will almost be the same
        if sx == 0:
            sx = 2**-24
        if sy == 0:
            sy = 2**-24

        self.native.scale(sx, sy)

        # Update state transform
        self.state.transform.preScale(sx, sy)

        # Transform active path to current coordinates
        inverse = Matrix()
        inverse.setScale(1 / sx, 1 / sy)
        self.path.transform(inverse)

    def translate(self, tx, ty):
        self.native.translate(tx, ty)

        # Update state transform
        self.state.transform.preTranslate(tx, ty)

        # Transform active path to current coordinates
        inverse = Matrix()
        inverse.setTranslate(-tx, -ty)
        self.path.transform(inverse)

    def reset_transform(self):
        # Unwind all previous state transforms via concat() instead of setMatrix(None),
        # which would discard any initial canvas transform (such as a parent ViewGroup's
        # offset when drawing into a software Bitmap for Window.as_image()).
        for state in reversed(self.states):
            self.path.transform(state.transform)
            inverse = Matrix()
            # if we can't invert, ignore for now
            if state.transform.invert(inverse):  # pragma: no branch
                self.native.concat(inverse)
                # Update current state transform
                self.state.transform.preConcat(inverse)

        # Rescale to standard units
        self.scale(self.impl.dpi_scale, self.impl.dpi_scale)

    # Text
    def fill_text(self, text, x, y, font, baseline, line_height):
        self._fill_or_stroke_text(
            text,
            x,
            y,
            font,
            baseline,
            line_height,
            self.state.fill,
        )

    def stroke_text(self, text, x, y, font, baseline, line_height):
        self._fill_or_stroke_text(
            text,
            x,
            y,
            font,
            baseline,
            line_height,
            self.state.stroke,
        )

    def _fill_or_stroke_text(self, text, x, y, font, baseline, line_height, paint):
        lines = text.splitlines()
        text_paint = self.impl._text_paint(font)
        scaled_line_height = self.impl._line_height(text_paint, line_height)
        total_height = scaled_line_height * len(lines)

        # paint.ascent returns a negative number.
        match baseline:
            case Baseline.TOP:
                top = y - text_paint.ascent()
            case Baseline.MIDDLE:
                top = y - text_paint.ascent() - (total_height / 2)
            case Baseline.BOTTOM:
                top = y - text_paint.ascent() - total_height
            case _:
                # Default to Baseline.ALPHABETIC
                top = y

        # Avoid mutating state.
        paint = Paint(paint)
        paint.setTypeface(font.typeface())
        paint.setTextSize(self.impl.scale_out(font.size()))

        for line_num, line in enumerate(lines):
            self.native.drawText(line, x, top + (scaled_line_height * line_num), paint)

    # Bitmaps
    def draw_image(self, image, x, y, width, height):
        self.native.save()
        self.native.translate(x, y)
        self.native.scale(width / image.width, height / image.height)
        self.native.drawBitmap(
            image._impl.native,
            0,
            0,
            None,
        )
        self.native.restore()


class DrawHandler(dynamic_proxy(IDrawHandler)):
    def __init__(self, impl):
        super().__init__()
        self.impl = weakref.proxy(impl)
        self.interface = weakref.proxy(impl.interface)

    def handleDraw(self, canvas):
        with suppress_reference_error():
            context = Context(self.impl, canvas)
            self.interface.root_state._draw(context)


class TouchListener(dynamic_proxy(View.OnTouchListener)):
    def __init__(self, impl):
        super().__init__()
        self.impl = weakref.proxy(impl)
        self.interface = weakref.proxy(impl.interface)

    def onTouch(self, canvas, event):
        with suppress_reference_error():
            x, y = map(self.impl.scale_out, (event.getX(), event.getY()))
            match event.getAction():
                case MotionEvent.ACTION_DOWN:
                    self.interface.on_press(x, y)
                case MotionEvent.ACTION_MOVE:
                    self.interface.on_drag(x, y)
                case MotionEvent.ACTION_UP:
                    self.interface.on_release(x, y)
                case _:  # pragma: no cover
                    return False
        return True


class LayoutChangeListener(dynamic_proxy(View.OnLayoutChangeListener)):
    def __init__(self, impl):
        super().__init__()
        self.impl = weakref.proxy(impl)
        self.interface = weakref.proxy(impl.interface)

    def onLayoutChange(
        self, view, left, top, right, bottom, old_left, old_top, old_right, old_bottom
    ):
        # The resize handler may alter the layout, and changing the layout
        # during a layout pass raises warnings; defer the notification until the
        # current pass is complete.
        width = right - left
        height = bottom - top
        view.post(PythonRunnable(lambda: self.notify_resize(width, height)))

    def notify_resize(self, width, height):
        with suppress_reference_error():
            self.interface.on_resize(
                width=self.impl.scale_out(width),
                height=self.impl.scale_out(height),
            )


class Canvas(Widget):
    def create(self):
        self.native = DrawHandlerView(self._native_activity)
        self.native.setDrawHandler(DrawHandler(self))
        self.native.setOnTouchListener(TouchListener(self))
        self.layout_change_listener = LayoutChangeListener(self)
        self.native.addOnLayoutChangeListener(self.layout_change_listener)

    def redraw(self):
        self.native.invalidate()

    def measure_text(self, text, font, line_height):
        paint = self._text_paint(font)
        sizes = [paint.measureText(line) for line in text.splitlines()]
        return (
            max(sizes),
            self._line_height(paint, line_height) * len(sizes),
        )

    def _line_height(self, paint, line_height):
        if line_height is None:
            return paint.getFontSpacing()
        else:
            return paint.getTextSize() * line_height

    def _text_paint(self, font):
        # font.size applies the scale factor, and the canvas transformation matrix will
        # apply it again, so we need to cancel one of those with a scale_out.
        paint = Paint()
        paint.setTypeface(font.typeface())
        paint.setTextSize(self.scale_out(font.size()))
        return paint

    def get_image_data(self):
        bitmap = Bitmap.createBitmap(
            self.native.getWidth(), self.native.getHeight(), Bitmap.Config.ARGB_8888
        )
        canvas = A_Canvas(bitmap)
        background = self.native.getBackground()
        if background:
            background.draw(canvas)
        self.native.draw(canvas)

        stream = ByteArrayOutputStream()
        bitmap.compress(Bitmap.CompressFormat.PNG, 0, stream)
        return bytes(stream.toByteArray())
