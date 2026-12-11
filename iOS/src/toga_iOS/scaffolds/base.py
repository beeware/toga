from rubicon.objc import objc_method, objc_property

from toga_iOS.container import ControlledContainer
from toga_iOS.libs import UIColor, UINavigationController


class TogaNavigationController(UINavigationController):
    impl = objc_property(object, weak=True)

    # UINavigationControllerDelegate methods. The system back button and the
    # swipe-back gesture pop screens without asking Toga, so these are how
    # the Scaffold finds out.
    @objc_method
    def navigationController_willShowViewController_animated_(
        self, navigationController, viewController, animated: bool
    ) -> None:
        self.impl.update_navigation_bar(viewController)

    @objc_method
    def navigationController_didShowViewController_animated_(
        self, navigationController, viewController, animated: bool
    ) -> None:
        # If the user started to swipe back, but changed their mind, the screen
        # they stayed on is shown again; make sure the bar is right for it.
        self.impl.update_navigation_bar(viewController)
        self.impl.drop_popped_containers()


class Scaffold:
    def __init__(self, interface):
        self.interface = interface
        self.last_refreshed_size = (0, 0)
        self._navigation_bar_hidden = False
        self.container = ControlledContainer(
            on_refresh=self.content_refreshed, on_native_layout=self.on_native_layout
        )
        # Containers for the screens that have been pushed on top of the root
        # content, in the order they were pushed.
        self.pushed_containers = []
        self.nav_controller = (
            TogaNavigationController.alloc().initWithRootViewController(
                self.container.controller
            )
        )
        self.nav_controller.impl = self
        self.nav_controller.delegate = self.nav_controller

    @property
    def navigation_bar_hidden(self):
        return self._navigation_bar_hidden

    @property
    def current_container(self):
        return self.pushed_containers[-1] if self.pushed_containers else self.container

    @navigation_bar_hidden.setter
    def navigation_bar_hidden(self, hidden):
        self._navigation_bar_hidden = hidden
        self.nav_controller.setNavigationBarHidden(hidden, animated=True)

    def set_content(self, widget):
        # Screens pushed on top of the old content go away with it.
        self.pop_to_root()
        self.container.content = widget

    ######################################################################
    # Navigation stack
    ######################################################################

    def push(self, widget, title, on_pop):
        """Show a new screen containing `widget`, on top of the current screen.

        :param widget: The widget impl to show on the new screen.
        :param title: The title to show in the navigation bar of the new screen.
        :param on_pop: A callable to invoke once the screen has been popped.
        :returns: The container that holds the widget on the new screen.
        """
        container = ControlledContainer(
            on_refresh=self.pushed_content_refreshed,
            on_native_layout=self.pushed_native_layout,
        )
        # Give the new screen an opaque background, so the screen below doesn't
        # show through while the new screen slides in.
        container.native.backgroundColor = UIColor.systemBackgroundColor()
        container.last_refreshed_size = (0, 0)
        container.on_pop = on_pop
        container.content = widget
        container.controller.title = title

        self.pushed_containers.append(container)
        self.nav_controller.pushViewController(container.controller, animated=True)
        return container

    def pop(self):
        """Return to the previous screen."""
        self.nav_controller.popViewControllerAnimated(True)

    def pop_to_root(self):
        """Return to the root screen straight away."""
        self.nav_controller.popToRootViewControllerAnimated(False)
        # Without an animation, the stack has already changed; drop the popped
        # containers now, rather than waiting for the delegate.
        self.drop_popped_containers()

    def update_navigation_bar(self, controller):
        # A window that hides its navigation bar still needs one while there's a
        # screen to go back to; hide it again on return to the root screen.
        self.nav_controller.setNavigationBarHidden(
            self._navigation_bar_hidden and controller == self.container.controller,
            animated=True,
        )

    def drop_popped_containers(self):
        # The root content is always the first controller on the stack; drop any
        # pushed container whose controller is no longer on the stack.
        while len(self.pushed_containers) >= len(self.nav_controller.viewControllers):
            container = self.pushed_containers.pop()
            container.content = None
            container.on_pop()

    def pushed_content_refreshed(self, container):
        # Pushed screens have no minimum size to check.
        pass

    def pushed_native_layout(self, container):
        # A pushed screen always shows the navigation bar.
        container.top_inset = (
            self.nav_controller.navigationBar.frame.origin.y
            + self.nav_controller.navigationBar.frame.size.height
        )
        size = (container.width, container.height)
        if size != container.last_refreshed_size:
            container.last_refreshed_size = size
            container.content.interface.refresh()

    @property
    def title(self):
        return self.container.controller.title

    @title.setter
    def title(self, value):
        self.container.controller.title = value

    def refresh(self):
        if self.container.content:
            self.container.content.interface.refresh()

    def content_refreshed(self, container):
        min_width = self.interface.content.layout.min_width
        min_height = self.interface.content.layout.min_height

        # An initial layout uses (0, 0) or negative values (from insets);
        # in this case nothing is even being shown on screen so we can ignore
        # that safely. Else, If the minimum layout is bigger than the current
        # window, log a warning
        if 0 < container.width < min_width or 0 < container.height < min_height:
            print(
                f"Warning: Window content {(min_width, min_height)} "
                f"exceeds available space "
                f"{(container.width, container.height)}"
            )

    @property
    def window(self):
        return self.interface.window._impl if self.interface.window else None

    def notify_resize(self, container):
        if (container.width, container.height) != self.last_refreshed_size:
            self.last_refreshed_size = (container.width, container.height)
            self.window.interface.on_resize()
            self.refresh()

    def on_native_layout(self, container):
        # If the navigation bar is hidden, then we must query for the size
        # of the status bar to use as our inset.
        # The testbed will not instantiate a simple app so no-cover the first
        # branch
        if self.navigation_bar_hidden:
            # When status bar heights change, a relayout of the window will
            # be triggered by the native layer, which is how we can catch this
            # and use this value correctly here.
            if self.window:
                # Do this because of line length...
                status_bar_manager = self.window.native.windowScene.statusBarManager
                status_bar_height = status_bar_manager.statusBarFrame.size.height
                # On iPadOS, the status bar height may not always be in the
                # window of the application.  This can be detected by seeing if
                # the status bar height is influencing the safe area insets of
                # the container, as iPadOS window corners are smaller than the
                # top status bar.
                if container.native.safeAreaInsets.top >= status_bar_height:
                    container.top_inset = status_bar_height
                # No testing done on iPadOS (and even if we tested, no way to
                # programmatically move app window to make this true), so no-covered
                else:  # pragma: no cover
                    container.top_inset = 0
            # Usually, native layout will not happen unless we have a window
            # already; since this is already so edge-case, no-cover!
            else:  # pragma: no cover
                container.top_inset = 0
        else:
            # Instead of manually computing the geometry at the top,
            # this check is used because iOS's algorithms to place the
            # navigation bar at an appropriate height appears to be
            # a mystery... also, when the navigation bar metrics change,
            # a layout appears to be triggered in the innner subview,
            # and that's how we can catch it.
            container.top_inset = (
                self.nav_controller.navigationBar.frame.origin.y
                + self.nav_controller.navigationBar.frame.size.height
            )

        self.notify_resize(container)
