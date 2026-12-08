{{ component_header("Widget") }}

## Usage

This class exists only for actual widgets to inherit from; it should not be be instantiated directly.

Every widget has a `style` object that controls its layout and presentation. By default, this is a [`Pack`][toga.style.Pack] style. Style properties can be set in any of these equivalent ways:

```python
import toga
from toga.style import Pack

# Provide a style object.
widget = toga.Label("Hello", style=Pack(margin=10))

# Provide style properties as constructor keyword arguments.
widget = toga.Label("Hello", margin=10)

# Read or write a style property directly on the widget.
widget.margin = 10
assert widget.margin == widget.style.margin
```

When both a `style` object and style keyword arguments are provided, the keyword arguments override matching properties from the style object. See the [Pack reference][toga.style.Pack] for the available default style properties.

### Alt text

Screen readers and other assistive technology describe each widget using text the platform provides, such as a button's label. Use `alt_text` to replace that description, for example on an image or an icon-only button. Set it to [`toga.DECORATIVE`][] to hide a widget that is purely decorative:

```python
import toga

# Describe an image.
logo = toga.ImageView("resources/logo.png", alt_text="BeeWare logo")

# Hide a decorative divider.
divider = toga.Divider(alt_text=toga.DECORATIVE)

# Go back to the platform's own description.
logo.alt_text = None
```

## Notes

- `toga.DECORATIVE` hides a widget on Android, iOS, macOS and the web. GTK, Windows and Qt can't hide a widget from assistive technology yet; setting `toga.DECORATIVE` there clears any custom alt text, but the widget is still described.
- On macOS, marking a container such as a [`toga.Box`][] as decorative doesn't hide the widgets inside it.
- Textual has no screen reader support, so `alt_text` has no effect there.

## Reference

<!-- REMOVE WHEN RESOLVED -->
<!-- rumdl-disable MD013 -->
::: toga.Widget
    options:
        show_bases: false
        show_if_no_docstring: true
<!-- rumdl-enable MD013 -->

::: toga.DECORATIVE

::: toga.widgets.base.StyleT
