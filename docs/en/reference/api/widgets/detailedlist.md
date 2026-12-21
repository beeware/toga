{{ component_header("DetailedList", width=450) }}

## Usage

The simplest way to create a DetailedList is to pass a list of dictionaries, with each dictionary containing three keys: `title`, `subtitle`, and `icon`:

```python
import toga

table = toga.DetailedList(
    data=[
        {
            "title": "Arthur Dent",
            "subtitle": "Where's the tea?",
            "icon": toga.Icon("icons/arthur"),
        },
        {
            "title": "Ford Prefect",
            "subtitle": "Do you know where my towel is?",
            "icon": toga.Icon("icons/ford"),
        },
        {
            "title": "Tricia McMillan",
            "subtitle": "What planet are you from?",
            "icon": toga.Icon("icons/tricia"),
        },
    ]
)
```

If you want to customize the keys used in the dictionary, you can do this by providing an `accessors` argument to the DetailedList when it is constructed. `accessors` is a tuple containing the attributes that will be used to provide the title, subtitle, and icon, respectively:

```python
import toga

table = toga.DetailedList(
    accessors=("name", "quote", "picture"),
    data=[
        {
            "name": "Arthur Dent",
            "quote": "Where's the tea?",
            "picture": toga.Icon("icons/arthur"),
        },
        {
            "name": "Ford Prefect",
            "quote": "Do you know where my towel is?",
            "picture": toga.Icon("icons/ford"),
        },
        {
            "name": "Tricia McMillan",
            "quote": "What planet are you from?",
            "picture": toga.Icon("icons/tricia"),
        },
    ],
)
```

If the value provided by the title or subtitle accessor is `None`, or the accessor isn't defined, the `missing_value` will be displayed. Any other value will be converted into a string. Only the first line of the text is displayed.

The icon accessor should return an [`Icon`][toga.Icon]. If it returns `None` or any other value that isn't an [`Icon`][toga.Icon], or the accessor isn't defined, then no icon will be displayed, but space for the icon will remain in the layout.

Items in a DetailedList will respond to a primary and secondary action if the `on_primary_action` and `on_secondary_action` handlers are set:

* On **Android**, a long press displays a menu with the primary and secondary actions.
* On **iOS**, swiping left triggers the primary action, and swiping right triggers the secondary action.
* On **GTK**, a right click displays buttons for the primary and secondary actions.
* On **macOS** and **Windows**, a right click displays a context menu with the primary and secondary actions.
* On **Qt**, the primary and secondary actions are displayed as standalone buttons.

By default, the primary and secondary action will be labeled as "Delete" and "Action", respectively. These names can be overridden by providing a `primary_action` and `secondary_action` argument when constructing the DetailedList. Although the primary action is labeled "Delete" by default, the DetailedList will not perform any data deletion as part of the UI interaction. It is the responsibility of the application to implement any data deletion behavior as part of the `on_primary_action` handler.

The DetailedList as a whole will also respond to a refresh UI action if an `on_refresh` handler is set:

* On **Android**, **iOS** and **macOS**, pulling down at the top of the list triggers a refresh.
* On **Qt**, a button bar displays a refresh button.
* On **GTK**, a floating refresh button is displayed when scrolled to the top.
* On **Windows**, a right click displays a context menu with a refresh option.

### Styling rows { #detailedlist-row-styles }

To give some rows a different appearance, add a `classes` value to the data for those rows, and use the `row_styles` argument to define a style for each class:

```python
import toga
from toga.style import Pack

table = toga.DetailedList(
    data=[
        {"title": "Arthur Dent", "subtitle": "Needs tea"},
        {"title": "Ford Prefect", "subtitle": "Lost towel", "classes": "warning"},
        {"title": "Marvin", "subtitle": "Pain in diodes", "classes": "danger"},
    ],
    row_styles={
        "warning": Pack(color="black", background_color="orange"),
        "danger": {
            None: Pack(background_color="pink"),
            "title": Pack(color="black"),
            "subtitle": Pack(color="white", background_color="darkred"),
        },
    },
)
```

`classes` is a string, containing any number of class names separated by spaces. Names that aren't in `row_styles` are ignored. To change the style of a row, change the `classes` value of the row's data.

Each key in `row_styles` is a class name, or `None` to style every row. Each value is either a style for the whole row, or a dictionary that styles the elements of the row separately. The keys of that dictionary are `"title"`, `"subtitle"`, or `None` for the row itself. The title and subtitle are always identified by these names, even if the list uses different `accessors`.

When more than one style applies to a row:

* Any class overrides the style for every row, and a class that is defined later in `row_styles` overrides a class that is defined earlier.
* The title and subtitle use the `color` of the row, unless they have a `color` of their own. If neither has a `color`, they use the `color` of the DetailedList.
* The `background_color` of a title or subtitle is only displayed behind the text, on top of the `background_color` of the row.

Only the `color` and `background_color` of a style are used; any other property is ignored. A selected row may be displayed in the platform's selection colors, instead of its own colors.

## Notes

* The iOS Human Interface Guidelines differentiate between "Normal" and "Destructive" actions on a row. Toga will interpret any action with a name of "Delete" or "Remove" as destructive, and will render the action appropriately.
* Using DetailedList on Android requires the AndroidX SwipeRefreshLayout widget in your project's Gradle dependencies. Ensure your app declares a dependency on `androidx.swiperefreshlayout:swiperefreshlayout:1.1.0` or later.

## Reference

::: toga.DetailedList

::: toga.widgets.detailedlist.OnPrimaryActionHandler

::: toga.widgets.detailedlist.OnSecondaryActionHandler

::: toga.widgets.detailedlist.OnRefreshHandler

::: toga.widgets.detailedlist.OnSelectHandler
