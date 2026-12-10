{{ component_header("DetailContainer") }}

## Usage

A DetailContainer has two parts: a *context* widget, which lists the items the user can select, and a *detail* widget, which shows more about the selected item. The context can be any widget with an `on_select` handler and a `selection`, such as a [`DetailedList`][toga.DetailedList]. Assigning a widget as the context makes the DetailContainer that widget's `on_select` handler. If you don't provide a detail widget, an empty [`Box`][toga.Box] is used.

When the user selects an item in the context, the DetailContainer invokes its `on_show_detail` handler with the selected item. The handler is responsible for making the detail widget and the `detail_title` ready to display that item. It can update the existing detail widget, or assign a new one. The detail is shown once the handler completes.

```python
import toga

name = toga.Label("")


def show_detail(widget, selection, **kwargs):
    name.text = selection.title
    widget.detail_title = selection.title


container = toga.DetailContainer(
    context=toga.DetailedList(data=["Apple", "Banana", "Cherry"]),
    detail=toga.Box(children=[name]),
    on_show_detail=show_detail,
)
```

The `on_hide_detail` handler is invoked when the user leaves the detail view. You can use it to save any changes the user made.

## Notes

* On iOS, the DetailContainer displays the context widget. Selecting an item shows the detail widget on a new screen, with the `detail_title` in its navigation bar. The user returns to the context with the back button, or by swiping back. Returning clears the selection in the context, but keeps the context's scroll position. The navigation bar is shown while the detail is visible, even in a window that doesn't otherwise have one.
* On iOS, the context must be a [`DetailedList`][toga.DetailedList]. Each row of the list shows an arrow, indicating that selecting it shows more detail.
* On Android, the DetailContainer displays the context widget. Selecting an item shows the detail widget on a new page, with the `detail_title` in its toolbar. The user returns to the context with the Up arrow in the toolbar, or with the Back button or gesture. Returning clears the selection in the context, but keeps the context's scroll position.
* On Android, the context must be a [`DetailedList`][toga.DetailedList]. Using DetailContainer requires the Material package in your project's Gradle dependencies. Ensure your app declares a dependency on `com.google.android.material:material:1.12.0` or later.

## Reference

::: toga.DetailContainer

::: toga.widgets.detailcontainer.OnShowDetailHandler

::: toga.widgets.detailcontainer.OnHideDetailHandler
