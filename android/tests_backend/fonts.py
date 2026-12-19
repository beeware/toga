from concurrent.futures import ThreadPoolExecutor

import pytest
from android.content.res import Configuration, Resources
from android.graphics import Typeface
from android.graphics.fonts import FontFamily
from android.util import TypedValue
from fontTools.ttLib import TTFont
from java import jint
from java.lang import Integer, Long

import toga
from toga.fonts import (
    BOLD,
    ITALIC,
    MESSAGE,
    NORMAL,
    OBLIQUE,
    SMALL_CAPS,
    SYSTEM,
    SYSTEM_DEFAULT_FONT_SIZE,
)

SYSTEM_FONTS = {}
nativeGetFamily = new_FontFamily = None


def load_fontmap():
    field = Typeface.getClass().getDeclaredField("sSystemFontMap")
    field.setAccessible(True)
    fontmap = field.get(None)

    for name in fontmap.keySet().toArray():
        typeface = fontmap.get(name)
        SYSTEM_FONTS[typeface] = name
        for native_style in [
            Typeface.BOLD,
            Typeface.ITALIC,
            Typeface.BOLD | Typeface.ITALIC,
        ]:
            SYSTEM_FONTS[Typeface.create(typeface, native_style)] = name


def reflect_font_methods():
    global nativeGetFamily, new_FontFamily

    # Bypass non-SDK interface restrictions by looking them up on a background thread
    # with no Java stack frames (https://stackoverflow.com/a/61600526).
    with ThreadPoolExecutor() as executor:
        nativeGetFamily = executor.submit(
            Typeface.getClass().getDeclaredMethod,
            "nativeGetFamily",
            Long.TYPE,
            Integer.TYPE,
        ).result()
        nativeGetFamily.setAccessible(True)

        new_FontFamily = executor.submit(
            FontFamily.getClass().getConstructor, Long.TYPE
        ).result()


class FontMixin:
    supports_custom_fonts = True
    supports_custom_variable_fonts = True

    def preinstalled_font(self):
        pytest.skip("Use of arbitrary system fonts is not yet supported on Android.")

    # The factor by which change_text_size() has changed the system font scale.
    text_scale = 1

    def change_text_size(self, scale):
        # Simulate the user changing their font scale by a factor of `scale`. A scale
        # of 1 restores the system's own font scale.
        resources = self.native.getResources()
        config = Configuration(resources.getConfiguration())
        config.fontScale = Resources.getSystem().getConfiguration().fontScale * scale
        resources.updateConfiguration(config, resources.getDisplayMetrics())
        toga.App.app._impl.android_onConfigurationChanged(config)
        self.text_scale = scale

    def assert_font_options(self, weight=NORMAL, style=NORMAL, variant=NORMAL):
        assert (BOLD if self.typeface.isBold() else NORMAL) == weight

        if style == OBLIQUE:
            print("Interpreting OBLIQUE font as ITALIC")
            assert self.typeface.isItalic()
        else:
            assert (ITALIC if self.typeface.isItalic() else NORMAL) == style

        if variant == SMALL_CAPS:
            print("Ignoring SMALL CAPS font test")
        else:
            assert variant == NORMAL

    def assert_font_size(self, expected):
        if expected == SYSTEM_DEFAULT_FONT_SIZE:
            expected = self.default_font_size * (72 / 96)
        else:
            # The display metrics below already include the font scale that
            # change_text_size() set, so take that scale back out of the size.
            expected /= self.text_scale
        assert round(self.text_size) == round(
            TypedValue.applyDimension(
                TypedValue.COMPLEX_UNIT_SP,
                expected * (96 / 72),
                self.native.getResources().getDisplayMetrics(),
            )
        )

    def assert_font_family(self, expected):
        if not SYSTEM_FONTS:
            load_fontmap()

        if actual := SYSTEM_FONTS.get(self.typeface):
            assert actual == {
                SYSTEM: self.default_font_family,
                MESSAGE: "sans-serif",
            }.get(expected, expected)
        else:
            if not nativeGetFamily:
                reflect_font_methods()
            family_ptr = nativeGetFamily.invoke(
                None, self.typeface.native_instance, jint(0)
            )
            family = new_FontFamily.newInstance(family_ptr)
            assert family.getSize() == 1

            font = TTFont(family.getFont(0).getFile().getPath())
            assert font["name"].getDebugName(1) == expected
