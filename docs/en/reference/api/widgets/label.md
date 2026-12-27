{{ component_header("Label", width=300) }}

## Usage

```python
import toga

label = toga.Label("Hello world")
```

## Notes

- A label only wraps its text if its [`white_space`][toga.style.pack.Pack.white_space] style is `"pre-wrap"`. This is currently only supported on Android and iOS.
- WinForms does not support a text alignment value of `JUSTIFIED`. If this alignment value is used, the label will default to left alignment.

## Reference

::: toga.Label
