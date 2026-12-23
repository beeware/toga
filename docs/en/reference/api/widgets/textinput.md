{{ component_header("TextInput", width=300) }}

## Usage

```python
import toga

text_input = toga.TextInput()
text_input.value = "Jane Developer"
```

The input can be provided a placeholder value - this is a value that will be displayed to the user as a prompt for appropriate content for the widget. This placeholder will only be displayed if the widget has no content; as soon as a value is provided (either by the user, or programmatically), the placeholder content will be hidden.

Spell checking is enabled by default where the platform provides it. It can be disabled using the `spell_checking` property.

The input can also be provided a list of [validators](../data-representation/validators.md). A validator is a function that will be invoked whenever the content of the input changes. The function should return `None` if the current value of the input is valid; if the current value is invalid, it should return an error message. When `on_change` is invoked, the field will automatically be validated based on specified validators.

## Notes

- Smart typographic substitutions, including smart quotes and dashes, are supported on macOS and iOS. Other platforms ignore the `smart_text` setting.
- Spell checking is supported on Android, GTK, macOS, iOS, and Web. Other platforms ignore the `spell_checking` setting.
- Although an error message is provided when validation fails, Toga does not guarantee that this error message will be displayed to the user.
- WinForms does not support the use of partially or fully transparent colors for the TextInput background. If a color with an alpha value is provided (including `TRANSPARENT`), the alpha channel will be ignored. A `TRANSPARENT` background will be rendered as white.
- On WinForms, if a TextInput is given an explicit height, the rendered widget will not expand to fill that space. The widget will have the fixed height determined by the font used on the widget. In general, you should avoid setting a `height` style property on TextInput widgets.

## Reference

::: toga.TextInput

::: toga.widgets.textinput.OnChangeHandler

::: toga.widgets.textinput.OnConfirmHandler

::: toga.widgets.textinput.OnGainFocusHandler

::: toga.widgets.textinput.OnLoseFocusHandler
