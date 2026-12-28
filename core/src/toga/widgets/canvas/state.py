from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from contextlib import AbstractContextManager
from dataclasses import KW_ONLY, InitVar, dataclass
from math import pi
from typing import TYPE_CHECKING, Any

from toga.constants import Baseline, FillRule
from toga.fonts import Font
from toga.images import Image

from .drawingaction import (
    NOT_PROVIDED,
    Arc,
    BeginPath,
    BezierCurveTo,
    DrawImage,
    DrawingAction,
    Ellipse,
    FillText,
    LineTo,
    MoveTo,
    QuadraticCurveTo,
    Rect,
    ResetTransform,
    RoundRect,
    StrokeText,
    color_property,
)
from .geometry import CornerRadiusT

if TYPE_CHECKING:
    from toga.colors import ColorT


class DrawingActionDispatch(ABC):
    @property
    @abstractmethod
    def _action_target(self):
        """The state that should receive the drawing actions."""

    def _add_to_target(self, drawing_action: DrawingAction):
        if actions := self._action_target.drawing_actions:
            last = actions[-1]
            if isinstance(last, BaseState):
                # If the most recent drawing action is (potentially) a context manager,
                # disable it so it can't be entered later, out of order.
                last._can_be_entered = False

        actions.append(drawing_action)

    ###########################################################################
    # Path manipulation
    ###########################################################################

    def begin_path(self) -> BeginPath:
        """Start a new path.

        :returns: The `BeginPath`
            [`DrawingAction`][toga.widgets.canvas.DrawingAction] for the operation.
        """
        begin_path = BeginPath()
        self._add_to_target(begin_path)
        self.redraw()
        return begin_path

    def close_path(self) -> AbstractContextManager[ClosePath]:
        """Close the current path.

        This closes the current path as a simple drawing operation. It should be paired
        with a [`begin_path()`][toga.Canvas.begin_path] operation, or else used as a
        context manager. If used as a context manager, it begins a path when entering,
        and closes it upon exiting.

        :returns: The `ClosePath`
            [`DrawingAction`][toga.widgets.canvas.DrawingAction] for the operation.
        """
        close_path = ClosePath()
        self._add_to_target(close_path)
        self.redraw()
        return close_path

    def move_to(self, x: float, y: float) -> MoveTo:
        """Moves the current point without drawing.

        :param x: The x coordinate of the new current point.
        :param y: The y coordinate of the new current point.
        :returns: The `MoveTo` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the operation.
        """
        move_to = MoveTo(x, y)
        self._add_to_target(move_to)
        self.redraw()
        return move_to

    def line_to(self, x: float, y: float) -> LineTo:
        """Draw a line segment ending at a point.

        :param x: The x coordinate for the end point of the line segment.
        :param y: The y coordinate for the end point of the line segment.
        :returns: The `LineTo` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the operation.
        """
        line_to = LineTo(x, y)
        self._add_to_target(line_to)
        self.redraw()
        return line_to

    def bezier_curve_to(
        self,
        cp1x: float,
        cp1y: float,
        cp2x: float,
        cp2y: float,
        x: float,
        y: float,
    ) -> BezierCurveTo:
        """Draw a Bézier curve.

        A Bézier curve requires three points. The first two are control points; the
        third is the end point for the curve. The starting point is the last point in
        the current path, which can be changed using `move_to()` before creating the
        Bézier curve.

        :param cp1y: The y coordinate for the first control point of the Bézier curve.
        :param cp1x: The x coordinate for the first control point of the Bézier curve.
        :param cp2x: The x coordinate for the second control point of the Bézier curve.
        :param cp2y: The y coordinate for the second control point of the Bézier curve.
        :param x: The x coordinate for the end point.
        :param y: The y coordinate for the end point.
        :returns: The `BezierCurveTo`
            [`DrawingAction`][toga.widgets.canvas.DrawingAction] for the operation.
        """
        bezier_curve_to = BezierCurveTo(cp1x, cp1y, cp2x, cp2y, x, y)
        self._add_to_target(bezier_curve_to)
        self.redraw()
        return bezier_curve_to

    def quadratic_curve_to(
        self,
        cpx: float,
        cpy: float,
        x: float,
        y: float,
    ) -> QuadraticCurveTo:
        """Draw a quadratic curve.

        A quadratic curve requires two points. The first point is a control point; the
        second is the end point. The starting point of the curve is the last point in
        the current path, which can be changed using `moveTo()` before creating the
        quadratic curve.

        :param cpx: The x axis of the coordinate for the control point of the quadratic
            curve.
        :param cpy: The y axis of the coordinate for the control point of the quadratic
            curve.
        :param x: The x axis of the coordinate for the end point.
        :param y: The y axis of the coordinate for the end point.
        :returns: The `QuadraticCurveTo`
            [`DrawingAction`][toga.widgets.canvas.DrawingAction] for the operation.
        """
        quadratic_curve_to = QuadraticCurveTo(cpx, cpy, x, y)
        self._add_to_target(quadratic_curve_to)
        self.redraw()
        return quadratic_curve_to

    def arc(
        self,
        x: float,
        y: float,
        radius: float,
        startangle: float = 0.0,
        endangle: float = 2 * pi,
        counterclockwise: bool = False,
    ) -> Arc:
        """Draw a circular arc.

        A full circle will be drawn by default; an arc can be drawn by specifying a
        start and end angle.

        :param x: The X coordinate of the circle's center.
        :param y: The Y coordinate of the circle's center.
        :param startangle: The start angle in radians, measured clockwise from the
            positive X axis.
        :param endangle: The end angle in radians, measured clockwise from the positive
            X axis.
        :param counterclockwise: If true, the arc is swept counterclockwise. The default
            is clockwise.
        :returns: The `Arc` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the operation.
        """
        arc = Arc(x, y, radius, startangle, endangle, counterclockwise)
        self._add_to_target(arc)
        self.redraw()
        return arc

    def ellipse(
        self,
        x: float,
        y: float,
        radiusx: float,
        radiusy: float,
        rotation: float = 0.0,
        startangle: float = 0.0,
        endangle: float = 2 * pi,
        counterclockwise: bool = False,
    ) -> Ellipse:
        """Draw an elliptical arc.

        A full ellipse will be drawn by default; an arc can be drawn by specifying a
        start and end angle.

        :param x: The X coordinate of the ellipse's center.
        :param y: The Y coordinate of the ellipse's center.
        :param radiusx: The ellipse's horizontal axis radius.
        :param radiusy: The ellipse's vertical axis radius.
        :param rotation: The ellipse's rotation in radians, measured clockwise around
            its center.
        :param startangle: The start angle in radians, measured clockwise from the
            positive X axis.
        :param endangle: The end angle in radians, measured clockwise from the positive
            X axis.
        :param counterclockwise: If true, the arc is swept counterclockwise. The default
            is clockwise.
        :returns: The `Ellipse` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the operation.
        """
        ellipse = Ellipse(
            x,
            y,
            radiusx,
            radiusy,
            rotation,
            startangle,
            endangle,
            counterclockwise,
        )
        self._add_to_target(ellipse)
        self.redraw()
        return ellipse

    def rect(self, x: float, y: float, width: float, height: float) -> Rect:
        """Draw a rectangle.

        :param x: The horizontal coordinate of the left of the rectangle.
        :param y: The vertical coordinate of the top of the rectangle.
        :param width: The width of the rectangle.
        :param height: The height of the rectangle.
        :returns: The `Rect` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the operation.
        """
        rect = Rect(x, y, width, height)
        self._add_to_target(rect)
        self.redraw()
        return rect

    def round_rect(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        radii: float | CornerRadiusT | Iterable[float | CornerRadiusT],
    ) -> RoundRect:
        """Draw a rounded rectangle.

        Corner radii can be provided as:
        - a single numerical radius for both x and y radius for all corners
        - an object with attributes "x" and "y" for the x and y radius for all corners
        - a list of 1 to 4 of the above

        If the list has:
        - length 1, then the item gives the radius of all corners
        - length 2, then the upper left and lower right corners use the first radius,
          and upper right and lower left use the second radius
        - length 3, then the upper left corner uses the first radius, the upper right
          and lower left use the second radius, and the lower right corner uses the
          third radius
        - length 4, then the radii are given in order upper left, upper right, lower
          left, lower right

        If the radii are too large for the width or height, then they will be scaled.

        :param x: The horizontal coordinate of the left of the rounded rectangle.
        :param y: The vertical coordinate of the top of the rounded rectangle.
        :param width: The width of the rounded rectangle.
        :param height: The height of the roundedrectangle.
        :param radii: The corner radii of the rounded rectangle.
        :returns: The `RoundRect` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the operation.
        """
        round_rect = RoundRect(x, y, width, height, radii)
        self._add_to_target(round_rect)
        self.redraw()
        return round_rect

    def fill(
        self,
        fill_rule: FillRule = FillRule.NONZERO,
        *,
        fill_style: ColorT | None | object = NOT_PROVIDED,
        color: ColorT | None | object = NOT_PROVIDED,
    ) -> AbstractContextManager[Fill]:
        """Fill the current path.

        The fill can use either the
        [Non-Zero](https://en.wikipedia.org/wiki/Nonzero-rule) or
        [Even-Odd](https://en.wikipedia.org/wiki/Even-odd_rule) winding
        rule for filling paths.

        If used as a context manager, this begins a new path, and moves to the specified
        (`x`, `y`) coordinates (if both are specified). When the context is exited, the
        path is filled.

        :param fill_rule: `nonzero` is the non-zero winding rule; `evenodd` is the
            even-odd winding rule.
        :param fill_style: The fill style. At present, only accepts colors; gradients
            and patterns are not supported.
        :param color: Alias for fill_style.
        :returns: The `Fill` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the operation.
        :raises TypeError: If both `fill_style` and `color` are provided.
        """
        fill = Fill(fill_rule, fill_style=fill_style, color=color)
        self._add_to_target(fill)
        self.redraw()
        return fill

    def stroke(
        self,
        *,
        stroke_style: ColorT | None | object = NOT_PROVIDED,
        color: ColorT | None | object = NOT_PROVIDED,
        line_width: float | None = None,
        line_dash: list[float] | None = None,
    ) -> AbstractContextManager[Stroke]:
        """Draw the current path as a stroke.

        If used as a context manager, this begins a new path, and moves to the specified
        (`x`, `y`) coordinates (if both are specified). When the context is exited, the
        path is stroked.

        :param stroke_style: The stroke style. At present, only accepts colors;
            gradients and patterns are not supported.
        :param color: Alias for fill_style.
        :param line_width: The width of the stroke.
        :param line_dash: The dash pattern to follow when drawing the line, expressed as
            alternating lengths of dashes and spaces. The default is a solid line.
        :returns: The `Stroke` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the operation.
        :raises TypeError: If both `stroke_style` and `color` are provided.
        """
        stroke = Stroke(
            stroke_style=stroke_style,
            color=color,
            line_width=line_width,
            line_dash=line_dash,
        )
        self._add_to_target(stroke)
        self.redraw()
        return stroke

    ###########################################################################
    # Text drawing
    ###########################################################################

    def fill_text(
        self,
        text: str,
        x: float = 0.0,
        y: float = 0.0,
        # TODO: add optional max_width parameter
        *,
        font: Font | None = None,
        baseline: Baseline = Baseline.ALPHABETIC,
        line_height: float | None = None,
    ) -> FillText:
        """Write text at a given position, filled in with the current fill style.

        :param text: The text to draw. Newlines will cause line breaks, but long lines
            will not be wrapped.
        :param x: The X coordinate of the text's left edge.
        :param y: The Y coordinate: its meaning depends on `baseline`.
        :param font: The font in which to draw the text. The default is the system font.
        :param baseline: Alignment of text relative to the Y coordinate.
        :param line_height: Height of the line box as a multiple of the font size
            when multiple lines are present.
        :returns: The `FillText` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the operation.
        """
        fill_text = FillText(
            text,
            x,
            y,
            font=font,
            baseline=baseline,
            line_height=line_height,
        )
        self._add_to_target(fill_text)
        self.redraw()
        return fill_text

    def stroke_text(
        self,
        text: str,
        x: float = 0.0,
        y: float = 0.0,
        # TODO: add optional max_width parameter
        *,
        font: Font | None = None,
        baseline: Baseline = Baseline.ALPHABETIC,
        line_height: float | None = None,
    ) -> StrokeText:
        """Write text at a given position, outlined with the current stroke settings.

        :param text: The text to draw. Newlines will cause line breaks, but long lines
            will not be wrapped.
        :param x: The X coordinate of the text's left edge.
        :param y: The Y coordinate: its meaning depends on `baseline`.
        :param font: The font in which to draw the text. The default is the system font.
        :param baseline: Alignment of text relative to the Y coordinate.
        :param line_height: Height of the line box as a multiple of the font size
            when multiple lines are present.
        :returns: The `StrokeText` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the operation.
        """
        stroke_text = StrokeText(
            text,
            x,
            y,
            font=font,
            baseline=baseline,
            line_height=line_height,
        )
        self._add_to_target(stroke_text)
        self.redraw()
        return stroke_text

    ###########################################################################
    # Bitmap drawing
    ###########################################################################

    def draw_image(
        self,
        image: Image,
        x: float = 0.0,
        y: float = 0.0,
        width: float | None = None,
        height: float | None = None,
    ):
        """Draw a Toga Image.

        The x, y coordinates specify the location of the bottom-left corner of the
        image. If supplied, the width and height specify the size of the image when it
        is rendered; the image will be scaled to fit.

        Drawing of images is performed with the current transformation matrix applied,
        so the destination rectangle of the image will be rotated, scaled and
        translated by any transformations which are currently applied.

        :param image: a Toga Image
        :param x: The x-coordinate of the bottom-left corner of the image when
            it is drawn.
        :param y: The y-coordinate of the bottom-left corner of the image when
            it is drawn.
        :param width: The width of the destination rectangle where the image
            will be drawn. The image will be scaled to fit the width. If the
            width is omitted, the natural width of the image will be used and
            no scaling will be done.
        :param height: The height of the destination rectangle where the image
            will be drawn. The image will be scaled to fit the height. If the
            height is omitted, the natural height of the image will be used and
            no scaling will be done.
        """
        draw_image = DrawImage(image, x, y, width, height)
        self._add_to_target(draw_image)
        self.redraw()
        return draw_image

    ###########################################################################
    # Transformations
    ###########################################################################
    def rotate(self, radians: float) -> Rotate:
        """Add a rotation.

        If used as a context manager, this saves state and applies the rotation when
        entering, then restores state upon exiting.

        :param radians: The angle to rotate clockwise in radians.
        :returns: The `Rotate` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the transformation.
        """
        rotate = Rotate(radians)
        self._add_to_target(rotate)
        self.redraw()
        return rotate

    def scale(self, sx: float, sy: float) -> Scale:
        """Add a scaling transformation.

        If used as a context manager, this saves state and applies the scaling when
        entering, then restores state upon exiting.

        :param sx: Scale factor for the X dimension. A negative value flips the
            image horizontally.
        :param sy: Scale factor for the Y dimension. A negative value flips the
            image vertically.
        :returns: The `Scale` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the transformation.
        """
        scale = Scale(sx, sy)
        self._add_to_target(scale)
        self.redraw()
        return scale

    def translate(self, tx: float, ty: float) -> Translate:
        """Add a translation.

        If used as a context manager, this saves state and applies the translation when
        entering, then restores state upon exiting.

        :param tx: Translation for the X dimension.
        :param ty: Translation for the Y dimension.
        :returns: The `Translate` [`DrawingAction`][toga.widgets.canvas.DrawingAction]
            for the transformation.
        """
        translate = Translate(tx, ty)
        self._add_to_target(translate)
        self.redraw()
        return translate

    def reset_transform(self) -> ResetTransform:
        """Reset all transformations.

        :returns: A `ResetTransform`
            [`DrawingAction`][toga.widgets.canvas.DrawingAction].
        """
        reset_transform = ResetTransform()
        self._add_to_target(reset_transform)
        self.redraw()
        return reset_transform

    ###########################################################################
    # Sub-states of this state
    ###########################################################################

    def state(
        self,
        *,
        fill_style: ColorT | None = None,
        stroke_style: ColorT | None = None,
        line_width: float | None = None,
        line_dash: list[float] | None = None,
    ) -> AbstractContextManager[State]:
        """A context manager that saves the current state of the Canvas context, and
        restores it upon exiting.

        All parameters to `state()` are optional. If provided, they will set the
        corresponding drawing context attribute upon entering the context manager.

        :param fill_style: Sets the [`fill_style`][toga.Canvas.fill_style].
        :param stroke_style: Sets the [`stroke_style`][toga.Canvas.stroke_style].
        :param line_width: Sets the [`line_width`][toga.Canvas.line_width].
        :param line_dash: Sets the [`line_dash`][toga.Canvas.line_dash].

        :return: Yields the new `State`
          [`DrawingAction`][toga.widgets.canvas.DrawingAction].
        """
        state = State(
            fill_style=fill_style,
            stroke_style=stroke_style,
            line_width=line_width,
            line_dash=line_dash,
        )
        self._add_to_target(state)
        self.redraw()
        return state


class BaseState(DrawingAction, ABC):
    """A base class for all drawing actions that can function as state-saving context
    managers.
    """

    drawing_actions: list[DrawingAction]
    """The list of all drawing actions contained by this state.

    If you add or remove drawing actions to this list, you'll need to call
    [`Canvas.redraw()`][toga.Canvas.redraw] for the changes to be rendered.
    """

    def __post_init__(self):
        self.drawing_actions = []
        self._can_be_entered = True

    @abstractmethod
    def _draw(self, context: Any) -> None: ...

    @property
    def _active_state(self):
        """Return the currently active state, either this or a sub-state."""
        if self.drawing_actions:
            # If a sub-state is active, it must be the last action in the list;
            # subsequent actions would be added to that sub-state (or a sub-state of
            # it).
            last = self.drawing_actions[-1]
            if getattr(last, "_is_open", False):
                return last._active_state

        return self

    def __enter__(self):
        if not self._can_be_entered:
            raise RuntimeError(
                "A Canvas context manager can only be entered once, and only before "
                "any subsequent drawing actions are added."
            )

        self._is_open = True
        self._can_be_entered = False
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._is_open = False
        # Don't suppress any exceptions
        return False


@dataclass(repr=False)
class State(BaseState):
    """The [DrawingAction][toga.widgets.canvas.DrawingAction] representing the
    [state()][toga.Canvas.state] method. Functions as a context manager.
    """

    _: KW_ONLY
    fill_style: ColorT | None = color_property()
    stroke_style: ColorT | None = color_property()
    line_width: float | None = None
    line_dash: list[float] | None = None

    def _draw(self, context: Any) -> None:
        context.save()

        if self.fill_style is not None:
            context.set_fill_style(self.fill_style)
        if self.stroke_style is not None:
            context.set_stroke_style(self.stroke_style)
        if self.line_width is not None:
            context.set_line_width(self.line_width)
        if self.line_dash is not None:
            context.set_line_dash(self.line_dash)

        for action in self.drawing_actions:
            action._draw(context)

        context.restore()


@dataclass(repr=False)
class ClosePath(BaseState):
    """The [DrawingAction][toga.widgets.canvas.DrawingAction] representing the
    [close_path()][toga.Canvas.close_path] method. Can function as a context manager.
    """

    def _draw(self, context: Any) -> None:
        if not (hasattr(self, "_is_open") or self.drawing_actions):
            # Wasn't used as a context manager, nor had drawing actions manually added
            context.close_path()
            return

        context.save()
        context.begin_path()

        for action in self.drawing_actions:
            action._draw(context)

        context.close_path()
        context.restore()


def _assign_style(action, name, color):
    """Determine fill_style/stroke_style based on "actual" arg and color."""
    style = getattr(action, f"{name}_style")

    # For each, normalize to NOT_PROVIDED if it's the property itself.
    color = NOT_PROVIDED if isinstance(color, color_property) else color
    style = NOT_PROVIDED if isinstance(style, color_property) else style

    if style is not NOT_PROVIDED and color is not NOT_PROVIDED:
        raise TypeError(f"Both {name}_style and color provided")

    if style is NOT_PROVIDED:
        return None if color is NOT_PROVIDED else color

    return style


@dataclass(repr=False)
class Fill(BaseState):
    """The [DrawingAction][toga.widgets.canvas.DrawingAction] representing the
    [fill()][toga.Canvas.fill] method. Can function as a context manager.
    """

    # This will need to change to a pair of positional arguments in order to accommodate
    # (path), (fill_rule), or (path, fill_rule) usage as in JavaScript.
    fill_rule: FillRule = FillRule.NONZERO
    _: KW_ONLY
    fill_style: ColorT | None | object = color_property(aliased=True)
    color: InitVar[ColorT | None | object] = color_property(aliased=True)

    def __post_init__(self, color):
        super().__post_init__()
        self.fill_style = _assign_style(self, "fill", color)

    def _draw(self, context: Any) -> None:
        context.save()
        if self.fill_style is not None:
            context.set_fill_style(self.fill_style)

        if hasattr(self, "_is_open") or self.drawing_actions:
            # Was used as a context manager (or had drawing actions manually added)
            context.begin_path()

            for action in self.drawing_actions:
                action._draw(context)

        context.fill(self.fill_rule)
        context.restore()


@dataclass(repr=False)
class Stroke(BaseState):
    """The [DrawingAction][toga.widgets.canvas.DrawingAction] representing the
    [stroke()][toga.Canvas.stroke] method. Can function as a context manager.
    """

    # Path parameter (positional/keyword) will go here.
    _: KW_ONLY
    stroke_style: ColorT | None | object = color_property(aliased=True)
    color: InitVar[ColorT | None | object] = color_property(aliased=True)
    line_width: float | None = None
    line_dash: list[float] | None = None

    def __post_init__(self, color):
        super().__post_init__()
        self.stroke_style = _assign_style(self, "stroke", color)

    def _draw(self, context: Any) -> None:
        context.save()
        if self.stroke_style is not None:
            context.set_stroke_style(self.stroke_style)
        if self.line_width is not None:
            context.set_line_width(self.line_width)
        if self.line_dash is not None:
            context.set_line_dash(self.line_dash)

        if hasattr(self, "_is_open") or self.drawing_actions:
            # Was used as a context manager (or had drawing actions manually added)
            context.begin_path()

            for action in self.drawing_actions:
                action._draw(context)

        context.stroke()
        context.restore()


class TransformState(BaseState, ABC):
    @abstractmethod
    def _call_method(self, context: Any) -> None: ...

    def _draw(self, context: Any) -> None:
        if not (hasattr(self, "_is_open") or self.drawing_actions):
            # Wasn't used as a context manager (nor had drawing actions manually added)
            self._call_method(context)
            return

        context.save()
        self._call_method(context)

        for action in self.drawing_actions:
            action._draw(context)

        context.restore()


@dataclass(repr=False)
class Rotate(TransformState):
    """The [`DrawingAction`][toga.widgets.canvas.DrawingAction] representing the
    [rotate()][toga.Canvas.rotate] method. Can function as a context manager.
    """

    radians: float

    def _call_method(self, context: Any) -> None:
        context.rotate(self.radians)


@dataclass(repr=False)
class Scale(TransformState):
    """The [`DrawingAction`][toga.widgets.canvas.DrawingAction] representing the
    [scale()][toga.Canvas.scale] method. Can function as a context manager.
    """

    sx: float
    sy: float

    def _call_method(self, context: Any) -> None:
        context.scale(self.sx, self.sy)


@dataclass(repr=False)
class Translate(TransformState):
    """The [`DrawingAction`][toga.widgets.canvas.DrawingAction] representing the
    [translate()][toga.Canvas.translate] method. Can function as a context manager.
    """

    tx: float
    ty: float

    def _call_method(self, context: Any) -> None:
        context.translate(self.tx, self.ty)
