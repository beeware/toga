from android.widget import FrameLayout
from travertino.size import at_least

from ..container import Container
from .base import Widget


class DetailContainer(Widget):
    def create(self):
        # The DetailContainer displays the context widget. The detail widget is shown
        # by pushing a new page onto the Scaffold's navigation stack.
        self.native = FrameLayout(self._native_activity)
        self.context_container = Container()
        self.context_container.init_container(self.native)

        # The container holding the detail widget while the detail is shown.
        self.detail_container = None

    def set_bounds(self, x, y, width, height):
        super().set_bounds(x, y, width, height)
        lp = self.native.getLayoutParams()
        self.context_container.resize_content(lp.width, lp.height)

    def set_context(self, widget):
        self.context_container.set_content(widget)

    def set_detail(self, widget):
        # If the detail is being shown, show the new detail widget instead.
        if self.detail_container:
            self.detail_container.set_content(widget)

    def set_detail_title(self, title):
        if self.detail_container:
            self.detail_container.toolbar.setTitle(title)

    def show_detail(self):
        self.detail_container = self.interface.scaffold._impl.push(
            self.interface.detail._impl,
            title=self.interface.detail_title,
            on_pop=self.detail_hidden,
        )

    def detail_hidden(self):
        # The user has returned from the detail view. Clear the selection in the
        # context, so the same item can be selected again.
        self.detail_container = None
        self.interface.context._impl.clear_selection()
        self.interface.on_hide_detail()

    def rehint(self):
        self.interface.intrinsic.width = at_least(self.interface._MIN_WIDTH)
        self.interface.intrinsic.height = at_least(self.interface._MIN_HEIGHT)
