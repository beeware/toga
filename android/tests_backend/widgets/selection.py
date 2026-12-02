from android.widget import ListView
from java import jclass
from pytest import xfail

from .base import SimpleProbe, find_view_by_type
from .properties import toga_color


class SelectionProbe(SimpleProbe):
    native_class = jclass(
        "com.google.android.material.textfield.MaterialAutoCompleteTextView"
    )
    supports_justify = False
    closes_on_source_change = False
    minimum_required_height = 56

    def assert_container(self, container):
        assert self.widget._impl.container is container._impl.container
        assert (
            self.native_toplevel.getParent() is container._impl.container.native_content
        )
        # TextInputLayout puts the field inside an inner frame.
        assert self.native.getParent().getParent() is self.native_toplevel

    @property
    def background_color(self):
        return toga_color(self.native_toplevel.getBoxBackgroundColor())

    def assert_resizes_on_content_change(self):
        xfail("Selection doesn't resize on content changes on this backend")

    @property
    def text_align(self):
        xfail("Can't change the text alignment of Selection on this backend")

    @property
    def color(self):
        xfail("Can't change the color of Selection on this backend")

    @property
    def typeface(self):
        xfail("Can't change the font of Selection on this backend")

    @property
    def text_size(self):
        xfail("Can't change the font of Selection on this backend")

    @property
    def titles(self):
        adapter = self.native.getAdapter()
        return [adapter.getItem(i) for i in range(adapter.getCount())]

    @property
    def selected_title(self):
        return str(self.native.getText()) or None

    async def select_item(self):
        self.native.showDropDown()
        await self.redraw("Dropdown should be open")
        menu = find_view_by_type(self.get_dialog_view(), ListView)
        menu.performItemClick(menu.getChildAt(1), 1, 0)
