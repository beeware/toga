##########################################################################
# System/Library/Frameworks/UserNotifications.framework
##########################################################################
from enum import IntEnum, IntFlag

from rubicon.objc import ObjCClass, ObjCProtocol
from rubicon.objc.runtime import load_library

######################################################################
user_notifications = load_library("UserNotifications")
######################################################################

######################################################################
# UNNotificationContent.h
UNMutableNotificationContent = ObjCClass("UNMutableNotificationContent")


class UNNotificationInterruptionLevel(IntEnum):
    Passive = 0
    Active = 1
    TimeSensitive = 2
    Critical = 3


######################################################################
# UNNotificationRequest.h
UNNotificationRequest = ObjCClass("UNNotificationRequest")

######################################################################
# UNNotificationSettings.h


class UNAuthorizationStatus(IntEnum):
    NotDetermined = 0
    Denied = 1
    Authorized = 2
    Provisional = 3
    Ephemeral = 4


######################################################################
# UNNotificationSound.h
UNNotificationSound = ObjCClass("UNNotificationSound")

######################################################################
# UNNotificationTrigger.h
UNCalendarNotificationTrigger = ObjCClass("UNCalendarNotificationTrigger")
UNPushNotificationTrigger = ObjCClass("UNPushNotificationTrigger")

######################################################################
# UNUserNotificationCenter.h
UNUserNotificationCenter = ObjCClass("UNUserNotificationCenter")
UNUserNotificationCenterDelegate = ObjCProtocol("UNUserNotificationCenterDelegate")


class UNAuthorizationOptions(IntFlag):
    Badge = 1 << 0
    Sound = 1 << 1
    Alert = 1 << 2


class UNNotificationPresentationOptions(IntFlag):
    Badge = 1 << 0
    Sound = 1 << 1
    List = 1 << 3
    Banner = 1 << 4
