from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from toga.handlers import wrapped_handler

from .base import StyleT, Widget
from .box import Box

if TYPE_CHECKING:
    from toga.app import App
    from toga.scaffolds.base import Scaffold
    from toga.window import Window


class OnShowDetailHandler(Protocol):
    def __call__(self, widget: DetailContainer, selection: Any, **kwargs: Any) -> None:
        """A handler to invoke before the detail view is shown.

        The handler should ensure that the detail view, and the detail title, are ready
        to display the selected item.

        :param widget: The DetailContainer that is about to show detail.
        :param selection: The item that was selected in the context widget, or that
            was passed to [`show_detail()`][toga.DetailContainer.show_detail].
        :param kwargs: Ensures compatibility with arguments added in future versions.
        """


class OnHideDetailHandler(Protocol):
    def __call__(self, widget: DetailContainer, **kwargs: Any) -> None:
        """A handler to invoke when the user leaves the detail view.

        :param widget: The DetailContainer whose detail view was hidden.
        :param kwargs: Ensures compatibility with arguments added in future versions.
        """


class DetailContainer(Widget):
    def __init__(
        self,
        id: str | None = None,
        style: StyleT | None = None,
        context: Widget | None = None,
        detail: Widget | None = None,
        detail_title: str = "Details",
        on_show_detail: OnShowDetailHandler | None = None,
        on_hide_detail: OnHideDetailHandler | None = None,
        **kwargs,
    ):
        """Create a new DetailContainer.

        :param id: The ID for the widget.
        :param style: A style object. If no style is provided, a default style will be
            applied to the widget.
        :param context: The widget that the user selects items from. See
            [`context`][toga.DetailContainer.context].
        :param detail: The widget that displays the detail of the selected item. If
            not provided, an empty [`Box`][toga.Box] will be used.
        :param detail_title: The title to display for the detail view.
        :param on_show_detail: Initial
            [`on_show_detail`][toga.DetailContainer.on_show_detail] handler.
        :param on_hide_detail: Initial
            [`on_hide_detail`][toga.DetailContainer.on_hide_detail] handler.
        :param kwargs: Initial [Pack](/reference/api/style/pack.md) style properties.
            These override matching properties on the `style` argument.
        """
        self._context: Widget | None = None
        self._detail: Widget | None = None

        super().__init__(id, style, **kwargs)

        self.on_show_detail = on_show_detail
        self.on_hide_detail = on_hide_detail
        self.detail_title = detail_title
        self.context = context
        self.detail = detail

    def _create(self) -> Any:
        return self.factory.DetailContainer(interface=self)

    @Widget.app.setter
    def app(self, app: App | None) -> None:
        # Invoke the superclass property setter
        Widget.app.fset(self, app)

        # Also assign the app to the context and detail widgets
        for content in (self._context, self._detail):
            if content:
                content.app = app

    @Widget.window.setter
    def window(self, window: Window | None) -> None:
        # Invoke the superclass property setter
        Widget.window.fset(self, window)

        # Also assign the window to the context and detail widgets
        for content in (self._context, self._detail):
            if content:
                content.window = window

    @Widget.scaffold.setter
    def scaffold(self, scaffold: Scaffold | None) -> None:
        # Invoke the superclass property setter
        Widget.scaffold.fset(self, scaffold)

        # Also assign the scaffold to the context and detail widgets
        for content in (self._context, self._detail):
            if content:
                content.scaffold = scaffold

    @property
    def context(self) -> Widget | None:
        """The widget that the user selects items from.

        If the context widget has an `on_select` handler, such as a
        [`DetailedList`][toga.DetailedList], selecting an item shows its detail. When
        the widget is assigned as the context, the DetailContainer becomes the
        widget's `on_select` handler, replacing any handler that was previously
        installed. When the widget stops being the context, its `on_select` handler is
        cleared.

        Any other widget, such as a [`Box`][toga.Box] of other widgets, can also be the
        context. Call [`show_detail()`][toga.DetailContainer.show_detail] to show the
        detail, for example from a button's `on_press` handler.
        """
        return self._context

    @context.setter
    def context(self, widget: Widget | None) -> None:
        if self._context:
            if hasattr(self._context, "on_select"):
                self._context.on_select = None
            # Clear the window before the app so that registry entries can be cleared
            self._context.window = None
            self._context.app = None
            self._context.scaffold = None

        if widget:
            widget.app = self.app
            widget.window = self.window
            widget.scaffold = self.scaffold
            if hasattr(widget, "on_select"):
                widget.on_select = self._context_selected
            self._impl.set_context(widget._impl)
        else:
            self._impl.set_context(None)

        self._context = widget
        if widget:
            widget.refresh()

    @property
    def detail(self) -> Widget:
        """The widget that displays the detail of the selected item.

        If set to `None`, an empty [`Box`][toga.Box] will be used.
        """
        return self._detail

    @detail.setter
    def detail(self, widget: Widget | None) -> None:
        if widget is None:
            widget = Box()

        if self._detail:
            # Clear the window before the app so that registry entries can be cleared
            self._detail.window = None
            self._detail.app = None
            self._detail.scaffold = None

        widget.app = self.app
        widget.window = self.window
        widget.scaffold = self.scaffold
        self._impl.set_detail(widget._impl)

        self._detail = widget
        widget.refresh()

    @property
    def detail_title(self) -> str:
        """The title to display for the detail view.

        The [`on_show_detail`][toga.DetailContainer.on_show_detail] handler can set
        this to describe the selected item.
        """
        return self._detail_title

    @detail_title.setter
    def detail_title(self, value: object) -> None:
        self._detail_title = str(value)
        self._impl.set_detail_title(self._detail_title)

    @property
    def on_show_detail(self) -> OnShowDetailHandler:
        """The handler to invoke when the user selects an item in the context widget,
        or when [`show_detail()`][toga.DetailContainer.show_detail] is called.

        The handler is responsible for ensuring the detail view and detail title are
        ready to display the selected item. It can update the content of the existing
        detail widget, or assign a new detail widget. The detail view is shown once the
        handler completes.
        """
        return self._on_show_detail

    @on_show_detail.setter
    def on_show_detail(self, handler: OnShowDetailHandler | None) -> None:
        self._on_show_detail = wrapped_handler(
            self, handler, cleanup=self._detail_ready
        )

    @property
    def on_hide_detail(self) -> OnHideDetailHandler:
        """The handler to invoke when the user leaves the detail view."""
        return self._on_hide_detail

    @on_hide_detail.setter
    def on_hide_detail(self, handler: OnHideDetailHandler | None) -> None:
        self._on_hide_detail = wrapped_handler(self, handler)

    def show_detail(self, selection: Any) -> None:
        """Show the detail of an item.

        Invokes the [`on_show_detail`][toga.DetailContainer.on_show_detail] handler,
        then shows the detail view. Selecting an item in a context widget that has an
        `on_select` handler does this automatically; call this method to show the
        detail in response to any other event, such as a button press.

        :param selection: The item to show the detail of. It is passed to the
            `on_show_detail` handler.
        """
        self.on_show_detail(selection=selection)

    def _context_selected(self, widget: Widget, **kwargs: Any) -> None:
        # The on_select handler of the context widget. A selection of None
        # means the selection has been cleared; there's no detail to show.
        selection = widget.selection
        if selection is not None:
            self.show_detail(selection)

    def _detail_ready(self, widget: DetailContainer, result: object, **kwargs: Any):
        # Invoked when the on_show_detail handler has completed.
        self._impl.show_detail()

    def _detail_hidden(self) -> None:
        # Invoked by the backend when the user has left the detail view. If the
        # context's on_select handler is the DetailContainer, clear the selection, so
        # that the same item can be selected again.
        if hasattr(self._context, "on_select"):
            self._context._impl.clear_selection()
        self.on_hide_detail()
