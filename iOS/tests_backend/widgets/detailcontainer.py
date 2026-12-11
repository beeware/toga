from toga_iOS.container import TogaContainerView
from toga_iOS.libs import NSIndexPath, UITableViewCellAccessoryDisclosureIndicator

from .base import SimpleProbe


class DetailContainerProbe(SimpleProbe):
    native_class = TogaContainerView

    def __init__(self, widget):
        super().__init__(widget)
        self.scaffold_impl = widget.scaffold._impl
        self.nav_controller = self.scaffold_impl.nav_controller

    @property
    def navigation_bar_hidden(self):
        return bool(self.nav_controller.isNavigationBarHidden())

    def set_navigation_bar_hidden(self, hidden):
        # Simulate a plain Window, which hides the navigation bar.
        self.scaffold_impl.navigation_bar_hidden = hidden

    @property
    def detail_title(self):
        return str(self.nav_controller.navigationBar.topItem.title)

    def assert_detail_shown(self, detail):
        container = self.scaffold_impl.current_container
        assert self.nav_controller.topViewController == container.controller
        assert container.content is detail._impl

    def assert_detail_hidden(self):
        # No screen is left pushed on top of the root content.
        assert not self.scaffold_impl.pushed_containers
        assert len(self.nav_controller.viewControllers) == 1

    def go_back(self):
        # Equivalent to the user pressing the back button.
        self.scaffold_impl.pop()

    async def wait_for_navigation(self, message):
        # Wait until a push or pop animation has completed, and the Scaffold has
        # caught up with the navigation stack.
        def navigation_complete():
            assert self.nav_controller.transitionCoordinator() is None
            assert self.nav_controller.topViewController.view.window is not None
            assert len(self.scaffold_impl.pushed_containers) == (
                len(self.nav_controller.viewControllers) - 1
            )

        await self._wait_for_assertion(navigation_complete)
        await self.redraw(message)

    def has_detail_indicator(self, context):
        # Need to use the long form of this method because the first argument when used
        # as a selector is ambiguous with a property of the same name on the object.
        cell = context._impl.native.delegate.tableView_cellForRowAtIndexPath_(
            context._impl.native,
            NSIndexPath.indexPathForRow(0, inSection=0),
        )
        return cell.accessoryType == UITableViewCellAccessoryDisclosureIndicator
