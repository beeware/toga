from android.view import View
from java import jclass

from .base import SimpleProbe


class ActivityIndicatorProbe(SimpleProbe):
    native_class = jclass(
        "com.google.android.material.progressindicator.CircularProgressIndicator"
    )

    def assert_spinner_is_hidden(self, value):
        is_visible = self.native.getVisibility() == View.VISIBLE
        assert is_visible == (not value)
