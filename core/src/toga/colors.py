from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

# Color, rgb, and hsl need to be explicitly imported in order for mkdocstrings to see
# them. However, we also want to import all 148 named colors, and it seems silly to
# list them here individually.
from travertino.colors import *  # noqa: F403
from travertino.colors import Color, hsl, rgb  # noqa: F401

if TYPE_CHECKING:
    from typing import TypeAlias

    ColorT: TypeAlias = Color | str
    """
    Toga's color APIs accept:

    - An instance of Toga's [`rgb`][toga.colors.rgb] or [`hsl`][toga.colors.hsl] class.
    - The name of a [CSS named color](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/named-color).
      Strings of all available color names are available as constants. These constants
      are named the same as their value, except in all caps, as is the convention for
      Python constants. In other words, `toga.colors.ORANGE == "orange"`.
    - A string representing the color as [hexadecimal RGB or RGBA](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/hex-color).

    The following color definitions would all be equivalent:

    ```python
    import toga
    from toga.colors import hsl, rgb, REBECCAPURPLE

    toga.Box(color=rgb(102, 51, 153))
    toga.Box(color=hsl(270, 0.5, 0.4))
    toga.Box(color="rebeccapurple")
    toga.Box(color=REBECCAPURPLE)
    toga.Box(color="#639")
    toga.Box(color="#663399")
    ```

    None of these specify alpha (transparency), so the color defaults to fully opaque.
    [`rgb`][toga.colors.rgb], [`hsl`][toga.colors.hsl], and the hex string format allow
    alpha to be specified as well. Thus, the following, which explicitly set the alpha
    to opaque, are *also* equivalent:

    ```python
    toga.Box(color=rgb(102, 51, 153, 1.0))
    toga.Box(color=hsl(270, 0.5, 0.4, 1.0))
    toga.Box(color="#639F")
    toga.Box(color="#663399FF")
    ```

    As is the case in CSS, `rgba` and `hsla` are available as aliases for `rgb` and
    `hsl`, respectively. `rgb` and `hsl` are the preferred forms, but either will work
    identically.
    """


@dataclass(frozen=True)
class ColorSet:
    """A color that follows the user's dark mode and high contrast settings.

    A `ColorSet` can be used as the value of the [`color`][toga.style.pack.Pack.color]
    and [`background_color`][toga.style.pack.Pack.background_color] style properties.
    When the user turns dark mode or high contrast on or off, Toga applies the matching
    variant to every widget that uses the set.

    Only `default` is required. A variant that isn't provided falls back to the closest
    one that is: `dark_high_contrast` falls back to `dark`, then to `default`; `dark`
    and `high_contrast` fall back to `default`.

    ```python
    import toga
    from toga.colors import ColorSet

    brand = ColorSet("#663399", dark="#b19cd9", high_contrast="#330066")
    toga.Label("Hello", color=brand)
    ```

    Each variant can be any [color][toga.colors.ColorT].
    """

    default: ColorT
    """The color to use when neither dark mode nor high contrast is enabled."""

    dark: ColorT | None = field(default=None, kw_only=True)
    """The color to use in dark mode."""

    high_contrast: ColorT | None = field(default=None, kw_only=True)
    """The color to use when high contrast is enabled."""

    dark_high_contrast: ColorT | None = field(default=None, kw_only=True)
    """The color to use in dark mode when high contrast is enabled."""

    def __post_init__(self):
        for name in ["default", "dark", "high_contrast", "dark_high_contrast"]:
            if (value := getattr(self, name)) is not None:
                object.__setattr__(self, name, Color.parse(value))
