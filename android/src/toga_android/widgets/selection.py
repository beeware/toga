import weakref
from decimal import ROUND_UP

from android.graphics import Color
from android.text import InputType
from android.view import View
from android.widget import AdapterView, ArrayAdapter, LinearLayout
from java import dynamic_proxy

from toga.colors import TRANSPARENT
from toga_android.colors import native_color

from .base import Widget, suppress_reference_error

try:
    from com.google.android.material import R as MaterialR
    from com.google.android.material.textfield import (
        MaterialAutoCompleteTextView,
        TextInputLayout,
    )
except ImportError:  # pragma: no cover
    # If you've got an older project that doesn't include the Material library,
    # this import will fail. We can't validate that in CI, so it's marked no cover
    MaterialR = None
    MaterialAutoCompleteTextView = None
    TextInputLayout = None


class TogaOnItemClickListener(dynamic_proxy(AdapterView.OnItemClickListener)):
    def __init__(self, impl):
        super().__init__()
        self.impl = weakref.proxy(impl)

    def onItemClick(self, parent, view, position, id):
        with suppress_reference_error():
            self.impl.on_change(position)


class Selection(Widget):
    focusable = False

    def __init__(self, interface):
        super().__init__(interface)

        # TextInputLayout draws the outline around the field. Fill it with the field,
        # so the outline is the size that the layout gives the widget.
        self.native_toplevel = self.native_layout
        self.native_layout.addView(
            self.native,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.MATCH_PARENT,
            ),
        )

    def create(self):
        if TextInputLayout is None:  # pragma: no cover
            raise RuntimeError(
                "Unable to import TextInputLayout. Ensure that the Material "
                "system package (com.google.android.material:material:1.12.0) "
                "is listed in your app's dependencies."
            )

        self.native_layout = TextInputLayout(
            self._native_activity,
            None,
            MaterialR.attr.textInputOutlinedExposedDropdownMenuStyle,
        )
        # There's no label, so don't leave space for one.
        self.native_layout.setHintEnabled(False)

        # The layout's context has the theme for the field inside it.
        context = self.native_layout.getContext()
        self.native = MaterialAutoCompleteTextView(context)
        # Only allow selecting an item, not typing.
        self.native.setInputType(InputType.TYPE_NULL)
        self.native.setSingleLine()
        self.native.setOnItemClickListener(TogaOnItemClickListener(impl=self))
        self.adapter = ArrayAdapter(
            context, MaterialR.layout.m3_auto_complete_simple_item
        )
        self.native.setAdapter(self.adapter)
        self.last_selection = None

    def set_enabled(self, value):
        # This also sets the enabled state of the field inside the layout.
        self.native_layout.setEnabled(value)

    def set_background_color(self, color):
        # Fill the outline, rather than the rectangle around it.
        self.native_layout.setBoxBackgroundColor(
            Color.TRANSPARENT if color in (None, TRANSPARENT) else native_color(color)
        )

    # The native widget only knows the text of the selected item, which may not be
    # unique, so self.last_selection is the index of the selected item.
    def show_title(self, title):
        # Don't filter the list of items to the ones that match the text.
        self.native.setText(title, False)

    def on_change(self, index):
        if index != self.last_selection:
            self.last_selection = index
            self.interface.on_change()

    # Alias for backwards compatibility:
    # March 2026: In 0.5.3 and earlier, notification methods
    # didn't start with 'source_'
    def insert(self, index, item):
        import warnings

        warnings.warn(
            "The insert() method is deprecated. Use source_insert() instead.",
            DeprecationWarning,
            stacklevel=1,
        )
        self.source_insert(index=index, item=item)

    def source_insert(self, *, index, item):
        self.adapter.insert(self.interface._title_for_item(item), index)
        if self.last_selection is None:
            self.select_item(0)
        elif index <= self.last_selection:
            # Adjust the selection index, but do not generate an event.
            self.last_selection += 1
            self.select_item(self.last_selection)

    # Alias for backwards compatibility:
    # March 2026: In 0.5.3 and earlier, notification methods
    # didn't start with 'source_'
    def change(self, item):
        import warnings

        warnings.warn(
            "The change() method is deprecated. Use source_change() instead.",
            DeprecationWarning,
            stacklevel=1,
        )
        self.source_change(item=item)

    def source_change(self, *, item):
        # Instead of calling self.insert and self.remove, use direct native calls to
        # avoid disturbing the selection.
        index = self.interface._items.index(item)
        self.adapter.insert(self.interface._title_for_item(item), index)
        self.adapter.remove(self.adapter.getItem(index + 1))
        if index == self.last_selection:
            self.show_title(self.adapter.getItem(index))

    # Alias for backwards compatibility:
    # March 2026: In 0.5.3 and earlier, notification methods
    # didn't start with 'source_'
    def remove(self, index, item=None):
        import warnings

        warnings.warn(
            "The remove() method is deprecated. Use source_remove() instead.",
            DeprecationWarning,
            stacklevel=1,
        )
        self.source_remove(index=index, item=item)

    def source_remove(self, *, index, item=None):
        self.adapter.remove(self.adapter.getItem(index))

        # Adjust the selection index, but only generate an event if the selected item
        # has been removed.
        removed_selection = self.last_selection == index
        if index <= self.last_selection:
            if self.adapter.getCount() == 0:
                self.last_selection = None
                self.show_title("")
            else:
                self.last_selection = max(0, self.last_selection - 1)
                self.select_item(self.last_selection)

        if removed_selection:
            self.interface.on_change()

    def select_item(self, index, item=None):
        self.show_title(self.adapter.getItem(index))
        self.on_change(index)

    def get_selected_index(self):
        return self.last_selection

    # Alias for backwards compatibility:
    # March 2026: In 0.5.3 and earlier, notification methods
    # didn't start with 'source_'
    def clear(self):
        import warnings

        warnings.warn(
            "The clear() method is deprecated. Use source_clear() instead.",
            DeprecationWarning,
            stacklevel=1,
        )
        self.source_clear()

    def source_clear(self):
        self.adapter.clear()
        self.show_title("")
        self.on_change(None)

    def rehint(self):
        self.native_layout.measure(
            View.MeasureSpec.UNSPECIFIED, View.MeasureSpec.UNSPECIFIED
        )
        self.interface.intrinsic.height = self.scale_out(
            self.native_layout.getMeasuredHeight(), ROUND_UP
        )
