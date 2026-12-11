from android.widget import FrameLayout, ImageButton
from androidx.appcompat import R as appcompat_R

from .base import SimpleProbe, find_view_by_type


class DetailContainerProbe(SimpleProbe):
    native_class = FrameLayout

    def __init__(self, widget):
        super().__init__(widget)
        self.scaffold_impl = widget.scaffold._impl
        activity = self.scaffold_impl._activity
        self.actionbar = activity.getSupportActionBar()
        self.actionbar_view = activity.findViewById(appcompat_R.id.action_bar)

    @property
    def navigation_bar_hidden(self):
        # A pushed page shows its own toolbar; the root page uses the ActionBar.
        if self.scaffold_impl.pushed_containers:
            return not self.scaffold_impl.current_container.toolbar.isShown()
        return not self.actionbar.isShowing()

    def set_navigation_bar_hidden(self, hidden):
        # Simulate a plain Window, which hides the navigation bar.
        self.scaffold_impl.navigation_bar_hidden = hidden

    @property
    def detail_title(self):
        return str(self.scaffold_impl.current_container.toolbar.getTitle())

    def assert_detail_shown(self, detail):
        container = self.scaffold_impl.current_container
        assert container.content is detail._impl
        # Only the top page is visible, and its toolbar replaces the ActionBar.
        assert container.native_page.isShown()
        assert not self.scaffold_impl.container.native_page.isShown()
        assert not self.actionbar.isShowing()
        # Back returns to the previous page.
        assert self.scaffold_impl.back_callback.isEnabled()

    def assert_detail_hidden(self):
        # Only the window's root content is shown, with no page left on top of it.
        assert self.root_view.getChildCount() == 1
        assert self.root_view.getChildAt(0).isShown()

    def go_back(self):
        # Equivalent to the user pressing the Up arrow in the toolbar.
        toolbar = self.scaffold_impl.current_container.toolbar
        find_view_by_type(toolbar, ImageButton).performClick()

    async def wait_for_navigation(self, message):
        # Pages are pushed and popped without animation, but the content of a new
        # page isn't sized until the next layout pass.
        def navigation_complete():
            container = self.scaffold_impl.current_container
            assert container.native_page.isShown()
            assert container.native_height == container.native_parent.getHeight() > 0
            # The ActionBar has finished any show or hide animation, and the layout
            # passes that follow it are done.
            assert self.actionbar_view.isShown() == self.actionbar.isShowing()
            assert not self.root_view.getRootView().isLayoutRequested()

        await self._wait_for_assertion(navigation_complete)
        await self.redraw(message)
