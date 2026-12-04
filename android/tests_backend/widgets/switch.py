from java import jclass

from .label import LabelProbe


# On Android, a Switch is a TextView that draws a Material switch next to its text.
class SwitchProbe(LabelProbe):
    native_class = jclass("com.google.android.material.materialswitch.MaterialSwitch")
