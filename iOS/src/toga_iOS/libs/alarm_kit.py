##########################################################################
# System/Library/Frameworks/AlarmKit.framework
##########################################################################
from rubicon.objc import ObjCClass

######################################################################
# AlarmKit can only be used from Swift, so Toga provides a Swift class that wraps it,
# in deploy/files/Native/TogaAlarmKit.swift. Briefcase adds that file to the app's
# Xcode project; the class doesn't exist in a project that was generated without it.
try:
    TogaAlarmKit = ObjCClass("TogaAlarmKit")
except NameError:  # pragma: no cover
    TogaAlarmKit = None
