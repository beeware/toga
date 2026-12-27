{{ component_header("PasswordInput", width=300) }}

## Usage

Any value typed by the user will be obscured, allowing the user to see the number of characters they have typed, but not the actual characters.

The `PasswordInput` is functionally identical to a [`TextInput`][toga.TextInput], except for how the text is displayed. All features supported by [`TextInput`][toga.TextInput] are also supported by PasswordInput.

```python
import toga

password = toga.PasswordInput()
```

A PasswordInput has no [`autofill`][toga.TextInput.autofill] hint by default, because it doesn't always hold an account's password. You'll probably want to set one, so the platform's password manager can fill it. On a sign-in form, use [`Autofill.CURRENT_PASSWORD`][toga.constants.Autofill.CURRENT_PASSWORD]; on a sign-up or change-password form, use [`Autofill.NEW_PASSWORD`][toga.constants.Autofill.NEW_PASSWORD]:

```python
import toga
from toga.constants import Autofill

password = toga.PasswordInput(autofill=Autofill.CURRENT_PASSWORD)
```

## Notes

- WinForms does not support the use of partially or fully transparent colors for the PasswordInput background. If a color with an alpha value is provided (including `TRANSPARENT`), the alpha channel will be ignored. A `TRANSPARENT` background will be rendered as white.
- On WinForms, if a PasswordInput is given an explicit height, the rendered widget will not expand to fill that space. The widget will have the fixed height determined by the font used on the widget. In general, you should avoid setting a `height` style property on PasswordInput widgets.

## Reference

::: toga.PasswordInput
