from ..container import Container
from .base import Widget


class DetailContainer(Widget):
    def create(self):
        self._action("create DetailContainer")
        self.context_container = Container()

    def set_context(self, widget):
        self._action("set context", widget=widget)
        self.context_container.content = widget

    def set_detail(self, widget):
        self._action("set detail", widget=widget)

    def set_detail_title(self, title):
        self._set_value("detail_title", title)

    def show_detail(self):
        self._action("show detail")

    def simulate_hide_detail(self):
        # The user has left the detail view.
        self.interface._detail_hidden()
