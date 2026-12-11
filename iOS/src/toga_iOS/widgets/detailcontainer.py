from travertino.size import at_least

from toga_iOS.container import Container
from toga_iOS.widgets.base import Widget


class DetailContainer(Widget):
    def create(self):
        # The DetailContainer displays the context widget. The detail widget is shown
        # by pushing a new screen onto the Scaffold's navigation stack.
        self.context_container = Container(
            on_refresh=self.context_refreshed,
            on_native_layout=self.context_native_layout,
        )
        self.native = self.context_container.native
        self.last_refreshed_size = (0, 0)

        # The container holding the detail widget while the detail is shown.
        self.detail_container = None

        # Add the layout constraints
        self.add_constraints()

    def context_refreshed(self, container):
        # The context fills the DetailContainer; there's no other layout to update.
        pass

    def context_native_layout(self, container):
        # The DetailContainer has been laid out; if its size has changed, lay out
        # the context to fit.
        size = (container.width, container.height)
        if container.content and size != self.last_refreshed_size:
            self.last_refreshed_size = size
            container.content.interface.refresh()

    def set_context(self, widget):
        self._set_detail_indicator(self.context_container.content, False)
        self.context_container.content = widget
        self._set_detail_indicator(widget, True)

    def _set_detail_indicator(self, widget, enabled):
        # A list context shows an arrow on each row, indicating that selecting it
        # shows more detail. Other contexts have no rows to mark.
        if hasattr(widget, "set_detail_indicator"):
            widget.set_detail_indicator(enabled)

    def set_detail(self, widget):
        # If the detail is being shown, show the new detail widget instead.
        if self.detail_container:
            self.detail_container.content = widget

    def set_detail_title(self, title):
        if self.detail_container:
            self.detail_container.controller.title = title

    def show_detail(self):
        self.detail_container = self.interface.scaffold._impl.push(
            self.interface.detail._impl,
            title=self.interface.detail_title,
            on_pop=self.detail_hidden,
        )

    def detail_hidden(self):
        # The user has returned from the detail view.
        self.detail_container = None
        self.interface._detail_hidden()

    def rehint(self):
        self.interface.intrinsic.width = at_least(self.interface._MIN_WIDTH)
        self.interface.intrinsic.height = at_least(self.interface._MIN_HEIGHT)
