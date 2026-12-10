import weakref
from decimal import ROUND_UP

from android.view import View, ViewGroup
from android.widget import FrameLayout, LinearLayout
from androidx.activity import OnBackPressedDispatcherKt
from androidx.appcompat import R as appcompat_R
from java import dynamic_proxy
from kotlin import Unit
from kotlin.jvm.functions import Function1
from org.beeware.android import MainActivity

from ..container import Container
from ..widgets.base import suppress_reference_error


class UpClickListener(dynamic_proxy(View.OnClickListener)):
    def onClick(self, view):
        # The Up arrow does the same thing as Back: return to the previous page.
        MainActivity.singletonThis.getOnBackPressedDispatcher().onBackPressed()


class BackHandler(dynamic_proxy(Function1)):
    # See BackPressedHandler in app.py for why this is a Function1.
    def __init__(self, scaffold):
        super().__init__()
        self.scaffold = weakref.proxy(scaffold)

    def invoke(self, callback):
        with suppress_reference_error():
            self.scaffold.pop()
        return Unit.INSTANCE


class Scaffold:
    def __init__(self, interface):
        self.interface = interface
        self._title = ""
        self._navigation_bar_hidden = False
        # The activity this scaffold is displayed in; None while not attached.
        self._activity = None

        self.container = Container()
        self.container.create_container(
            MainActivity.singletonThis,
            pre_refresh=self.container_pre_refresh,
        )
        # The container is created unparented, but it can be refreshed (e.g., when
        # content is assigned) before it is attached to a window, so it needs layout
        # params of its own. These match the defaults the root content view would
        # have generated; they're converted to the parent's type on attachment.
        self.container.native_content.setLayoutParams(
            ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT,
            )
        )
        # The view that displays each page; the root page is just the container.
        self.container.native_page = self.container.native_content

        # Containers for the pages that have been pushed on top of the root content,
        # in the order they were pushed.
        self.pushed_containers = []

    @property
    def current_container(self):
        return self.pushed_containers[-1] if self.pushed_containers else self.container

    def set_content(self, widget):
        # Pages pushed on top of the old content go away with it.
        self.pop_to_root()
        self.container.set_content(widget)

    def refresh(self):
        if self.container.content:
            self.container.content.interface.refresh()

    ######################################################################
    # Navigation stack
    ######################################################################

    def push(self, widget, title, on_pop):
        """Show a new page containing `widget`, on top of the current page.

        :param widget: The widget impl to show on the new page.
        :param title: The title to show in the toolbar of the new page.
        :param on_pop: A callable to invoke once the page has been popped.
        :returns: The container that holds the widget on the new page.
        """
        # Only apps that push pages need the Material library.
        from com.google.android.material.appbar import AppBarLayout, MaterialToolbar

        # Each page has its own toolbar, with an Up arrow to return to the
        # previous page.
        toolbar = MaterialToolbar(self._activity)
        toolbar.setTitle(title)
        attrs = self._activity.getTheme().obtainStyledAttributes(
            [appcompat_R.attr.homeAsUpIndicator]
        )
        toolbar.setNavigationIcon(attrs.getDrawable(0))
        attrs.recycle()
        toolbar.setNavigationContentDescription(
            appcompat_R.string.abc_action_bar_up_description
        )
        toolbar.setNavigationOnClickListener(UpClickListener())
        app_bar = AppBarLayout(self._activity)
        app_bar.addView(toolbar)

        # The page's content fills the space below the toolbar.
        content_frame = FrameLayout(self._activity)
        container = Container()
        container.init_container(content_frame)

        page = LinearLayout(self._activity)
        page.setOrientation(LinearLayout.VERTICAL)
        page.addView(app_bar)
        page.addView(
            content_frame,
            LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1),
        )

        container.native_page = page
        container.toolbar = toolbar
        container.on_pop = on_pop
        container.set_content(widget)

        # Hide the current page, so it can't be seen or touched under the new one.
        self.current_container.native_page.setVisibility(View.INVISIBLE)
        self.pushed_containers.append(container)
        self.container.native_parent.addView(page)
        self.update_navigation()
        return container

    def pop(self):
        """Return to the previous page."""
        container = self.pushed_containers.pop()
        self.container.native_parent.removeView(container.native_page)
        self.current_container.native_page.setVisibility(View.VISIBLE)
        self.update_navigation()

        container.set_content(None)
        container.on_pop()

    def pop_to_root(self):
        while self.pushed_containers:
            self.pop()

    def update_navigation(self):
        self.apply_navigation_bar()
        # Android needs to know whether the app will handle Back before it's pressed,
        # so the Back callback is only enabled while there's a page to return to.
        self.back_callback.setEnabled(bool(self.pushed_containers))

    ######################################################################
    # Title and navigation bar
    ######################################################################

    @property
    def title(self):
        return self._title

    @title.setter
    def title(self, value):
        self._title = value
        if self._activity is not None:
            self._activity.setTitle(value)

    @property
    def navigation_bar_hidden(self):
        return self._navigation_bar_hidden

    @navigation_bar_hidden.setter
    def navigation_bar_hidden(self, hidden):
        self._navigation_bar_hidden = hidden
        if self._activity is not None:
            self.apply_navigation_bar()

    def apply_navigation_bar(self, force_hidden=False):
        # Android has a single, Activity-level ActionBar; the scaffold that is
        # currently displayed controls whether it is visible. A pushed page shows its
        # own toolbar, so the ActionBar is hidden while there is one.
        actionbar = self._activity.getSupportActionBar()
        if force_hidden or self._navigation_bar_hidden or self.pushed_containers:
            actionbar.hide()
        else:
            actionbar.show()

    ######################################################################
    # Attachment to a window
    ######################################################################

    def attach(self, activity, native_parent):
        self._activity = activity
        self.container.attach_container(native_parent)
        activity.setTitle(self._title)
        self.apply_navigation_bar()
        self.back_callback = OnBackPressedDispatcherKt.addCallback(
            activity.getOnBackPressedDispatcher(),
            activity,
            False,
            BackHandler(self),
        )

    def detach(self):
        # Pages are shown in the window's content view, not in the Scaffold's own
        # container, so they would otherwise be left on top of the next Scaffold.
        self.pop_to_root()
        self.back_callback.remove()
        self.container.detach_container()
        self._activity = None

    ######################################################################
    # Layout
    ######################################################################

    def resize_content(self, width, height):
        self.container.resize_content(width, height)
        # The content of a pushed page fills the space below its toolbar.
        for container in self.pushed_containers:
            frame = container.native_parent
            container.resize_content(frame.getWidth(), frame.getHeight())

    def container_pre_refresh(self, container):
        if container.native_width and container.native_height:
            layout = self.interface.content.layout
            available_width = container.scale_out(container.native_width, ROUND_UP)
            available_height = container.scale_out(container.native_height, ROUND_UP)
            if (layout.width > available_width) or (layout.height > available_height):
                # Show the sizes in terms of CSS pixels.
                print(
                    f"Warning: Window content {(layout.width, layout.height)} "
                    f"exceeds available space {(available_width, available_height)}"
                )
