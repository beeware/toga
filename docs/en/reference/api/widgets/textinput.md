{{ component_header("TextInput", width=300) }}

## Usage

```python
import toga

text_input = toga.TextInput()
text_input.value = "Jane Developer"
```

The input can be provided a placeholder value - this is a value that will be displayed to the user as a prompt for appropriate content for the widget. This placeholder will only be displayed if the widget has no content; as soon as a value is provided (either by the user, or programmatically), the placeholder content will be hidden.

The input can also be provided a list of [validators](../data-representation/validators.md). A validator is a function that will be invoked whenever the content of the input changes. The function should return `None` if the current value of the input is valid; if the current value is invalid, it should return an error message. When `on_change` is invoked, the field will automatically be validated based on specified validators.

The input can also say what it holds, using [`autofill`][toga.TextInput.autofill], so the platform's password manager can fill it. On a sign-in form, use [`Autofill.USERNAME`][toga.constants.Autofill.USERNAME] for the account name, even if it's an email address:

```python
import toga
from toga.constants import Autofill

username = toga.TextInput(autofill=Autofill.USERNAME)
```

## Notes

- Although an error message is provided when validation fails, Toga does not guarantee that this error message will be displayed to the user.
- WinForms does not support the use of partially or fully transparent colors for the TextInput background. If a color with an alpha value is provided (including `TRANSPARENT`), the alpha channel will be ignored. A `TRANSPARENT` background will be rendered as white.
- On WinForms, if a TextInput is given an explicit height, the rendered widget will not expand to fill that space. The widget will have the fixed height determined by the font used on the widget. In general, you should avoid setting a `height` style property on TextInput widgets.
- `autofill` has no effect on GTK, Qt, Textual or WinForms. On Android, it needs Android 8.0 (API level 26) or later. On macOS, [`Autofill.EMAIL`][toga.constants.Autofill.EMAIL] and [`Autofill.NEW_PASSWORD`][toga.constants.Autofill.NEW_PASSWORD] need macOS 14 or later.

## Reference

::: toga.TextInput

::: toga.widgets.textinput.OnChangeHandler

::: toga.widgets.textinput.OnConfirmHandler

::: toga.widgets.textinput.OnGainFocusHandler

::: toga.widgets.textinput.OnLoseFocusHandler
