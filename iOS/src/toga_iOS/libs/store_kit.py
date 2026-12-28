##########################################################################
# System/Library/Frameworks/StoreKit.framework
##########################################################################
from rubicon.objc import ObjCClass

######################################################################
# StoreKit 2 can only be used from Swift, so Toga provides a Swift class that wraps it,
# in deploy/files/Native/TogaStoreKit.swift. Briefcase adds that file to the app's
# Xcode project; the class doesn't exist in a project that was generated without it.
try:
    TogaStoreKit = ObjCClass("TogaStoreKit")
except NameError:  # pragma: no cover
    TogaStoreKit = None
