import platform

import pytest

from toga_iOS.libs import UITabBarController

from .base import SimpleProbe, UIControlEventTouchUpInside


class OptionContainerProbe(SimpleProbe):
    native_attr = "native_controller"
    native_class = UITabBarController
    disabled_tab_selectable = False
    max_tabs = None
    uses_more = platform.system() not in ["iPadOS"]
    more_option_is_stateful = True

    @property
    def width(self):
        return self.native.bounds.size.width

    @property
    def height(self):
        return self.native.bounds.size.height

    def assert_supports_content_based_rehint(self):
        pytest.skip("Content-based rehinting not yet supported on this platform")

    def press_tab(self, tab_index):
        # UIKit doesn't publicly expose the buttons on the tab bar. However, pressing
        # the button generates the same sequence of events as a real tap;
        # programmatically changing the selection doesn't.
        item = self.impl.native_controller.tabBar.items[tab_index]
        button = item.valueForKey("view")
        button.sendActionsForControlEvents(UIControlEventTouchUpInside)

    def select_tab(self, index):
        # Can't select a disabled tab, so make the call a no-op.
        if self.impl.sub_containers[index].enabled:
            # selectedIndex doesn't account for disabled tabs, so
            # reduce index by the number of disabled tabs less than index
            n_disabled = sum(
                not self.impl.sub_containers[i].enabled for i in range(index)
            )
            tab_index = index - n_disabled

            if self.uses_more and tab_index > 4:
                # The tab is on the "more" menu, not the tab bar.
                self.impl.native_controller.selectedIndex = tab_index
            else:
                self.press_tab(tab_index)

    def select_more(self):
        # iPhones use the More mechanism, iPads scroll
        if self.uses_more:
            # "More" is always the last tab on the tab bar.
            self.press_tab(-1)

    async def wait_for_tab(self, message):
        await self.redraw(message, delay=0.1)

    def reset_more(self):
        # iPhones use the More mechanism, iPads scroll
        if self.uses_more:
            more = self.impl.native_controller.moreNavigationController
            more.popToRootViewControllerAnimated(False)

    def tab_enabled(self, index):
        return self.impl.sub_containers[index].enabled

    def assert_tab_icon(self, index, expected):
        actual = self.widget.content[index].icon
        if expected is None:
            assert actual is None
        else:
            assert actual.path.name == expected
            assert actual._impl.path.name == f"{expected}-iOS.png"
