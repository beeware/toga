from rubicon.objc import (
    SEL,
    NSInteger,
    NSUInteger,
    ObjCBlock,
    ObjCInstance,
    objc_method,
    objc_property,
)
from rubicon.objc.eventloop import RubiconEventLoop, iOSLifecycle

import toga
from toga_iOS.libs import (
    NSNotificationCenter,
    UIContentSizeCategoryDidChangeNotification,
    UIResponder,
    UISceneConfiguration,
    UIScreen,
    UIWindowScene,
    UIWindowSceneDelegate,
    UIWindowSceneSessionRoleApplication,
    av_foundation,
)

from .screens import Screen as ScreenImpl


class PythonSceneDelegate(UIResponder, protocols=(UIWindowSceneDelegate,)):
    # UIWindowSceneDelegate requires a 'window' property
    window = objc_property()

    @objc_method
    def scene_willConnectToSession_options_(self, scene, session, options) -> None:
        App.app.uikit_scene_willConnectToSession_options(self, scene, session, options)

    @objc_method
    def sceneDidDisconnect_(self, scene) -> None:  # pragma: no cover
        App.app.uikit_sceneDidDisconnect(scene)

    @objc_method
    def scene_openURLContexts_(self, scene, URLContexts) -> None:  # pragma: no cover
        App.app.uikit_scene_openURLContexts(scene, URLContexts)

    @objc_method
    def sceneDidBecomeActive_(self, scene) -> None:
        App.app.uikit_sceneDidBecomeActive(scene)

    @objc_method
    def sceneWillResignActive_(self, scene) -> None:
        App.app.uikit_sceneWillResignActive(scene)

    @objc_method
    def sceneDidEnterBackground_(self, scene) -> None:
        App.app.uikit_sceneDidEnterBackground(scene)

    @objc_method
    def sceneWillEnterForeground_(self, scene) -> None:
        App.app.uikit_sceneWillEnterForeground(scene)

    @objc_method
    def stateRestorationActivityForScene_(
        self, scene
    ) -> ObjCInstance:  # pragma: no cover
        return App.app.uikit_stateRestorationActivityForScene(scene)

    @objc_method
    def scene_restoreInteractionStateWithUserActivity_(
        self, scene, stateRestorationActivity
    ) -> None:  # pragma: no cover
        App.app.uikit_scene_restoreInteractionStateWithUserActivity(
            scene, stateRestorationActivity
        )

    @objc_method
    def scene_willContinueUserActivityWithType_(
        self, scene, userActivityType
    ) -> None:  # pragma: no cover
        App.app.uikit_scene_willContinueUserActivityWithType(
            scene, str(userActivityType)
        )

    @objc_method
    def scene_continueUserActivity_(
        self, scene, userActivity
    ) -> None:  # pragma: no cover
        App.app.uikit_scene_continueUserActivity(scene, userActivity)

    @objc_method
    def scene_didFailToContinueUserActivityWithType_error_(
        self, scene, userActivityType, error
    ) -> None:  # pragma: no cover
        App.app.uikit_scene_didFailToContinueUserActivityWithType_error(
            scene, str(userActivityType), error
        )

    @objc_method
    def scene_didUpdateUserActivity_(
        self, scene, userActivity
    ) -> None:  # pragma: no cover
        App.app.uikit_scene_didUpdateUserActivity(scene, userActivity)

    @objc_method
    def windowScene_didUpdateCoordinateSpace_interfaceOrientation_traitCollection_(
        self,
        windowScene,
        previousCoordinateSpace,
        previousInterfaceOrientation: NSInteger,
        previousTraitCollection,
    ) -> None:  # pragma: no cover
        App.app.uikit_windowScene_didUpdateCoordinateSpace_interfaceOrientation_traitCollection(
            windowScene,
            previousCoordinateSpace,
            previousInterfaceOrientation,
            previousTraitCollection,
        )

    @objc_method
    def windowScene_didUpdateEffectiveGeometry_(
        self, windowScene, previousEffectiveGeometry
    ) -> None:  # pragma: no cover
        App.app.uikit_windowScene_didUpdateEffectiveGeometry(
            windowScene, previousEffectiveGeometry
        )

    @objc_method
    def windowScene_performActionForShortcutItem_completionHandler_(
        self, windowScene, shortcutItem, completionHandler
    ) -> None:  # pragma: no cover
        App.app.uikit_windowScene_performActionForShortcutItem_completionHandler(
            windowScene,
            shortcutItem,
            ObjCBlock(completionHandler, None, bool),
        )

    @objc_method
    def windowScene_userDidAcceptCloudKitShareWithMetadata_(
        self, windowScene, cloudKitShareMetadata
    ) -> None:  # pragma: no cover
        App.app.uikit_windowScene_userDidAcceptCloudKitShareWithMetadata(
            windowScene, cloudKitShareMetadata
        )


class PythonAppDelegate(UIResponder):
    @objc_method
    def application_configurationForConnectingSceneSession_options_(
        self, application, connectingSceneSession, options
    ) -> ObjCInstance:
        return App.app.uikit_application_configurationForConnectingSceneSession_options(
            application, connectingSceneSession, options
        )

    @objc_method
    def application_willFinishLaunchingWithOptions_(
        self, application, launchOptions
    ) -> bool:
        return App.app.uikit_application_willFinishLaunchingWithOptions(
            application, launchOptions
        )

    @objc_method
    def application_didFinishLaunchingWithOptions_(
        self, application, launchOptions
    ) -> bool:
        return App.app.uikit_application_didFinishLaunchingWithOptions(
            application, launchOptions
        )

    @objc_method
    def contentSizeCategoryDidChange_(self, notification) -> None:
        App.app.update_fonts()

    @objc_method
    def applicationDidReceiveMemoryWarning_(
        self, application
    ) -> None:  # pragma: no cover
        App.app.uikit_applicationDidReceiveMemoryWarning(application)

    @objc_method
    def applicationSignificantTimeChange_(
        self, application
    ) -> None:  # pragma: no cover
        App.app.uikit_applicationSignificantTimeChange(application)

    @objc_method
    def applicationProtectedDataWillBecomeUnavailable_(
        self, application
    ) -> None:  # pragma: no cover
        App.app.uikit_applicationProtectedDataWillBecomeUnavailable(application)

    @objc_method
    def applicationProtectedDataDidBecomeAvailable_(
        self, application
    ) -> None:  # pragma: no cover
        App.app.uikit_applicationProtectedDataDidBecomeAvailable(application)

    @objc_method
    def applicationWillTerminate_(self, application) -> None:
        App.app.uikit_applicationWillTerminate(application)

    @objc_method
    def application_didDiscardSceneSessions_(
        self, application, sceneSessions
    ) -> None:  # pragma: no cover
        App.app.uikit_application_didDiscardSceneSessions(application, sceneSessions)

    @objc_method
    def application_didRegisterForRemoteNotificationsWithDeviceToken_(
        self, application, deviceToken
    ) -> None:  # pragma: no cover
        App.app.uikit_application_didRegisterForRemoteNotificationsWithDeviceToken(
            application, deviceToken
        )

    @objc_method
    def application_didFailToRegisterForRemoteNotificationsWithError_(
        self, application, error
    ) -> None:  # pragma: no cover
        App.app.uikit_application_didFailToRegisterForRemoteNotificationsWithError(
            application, error
        )

    @objc_method
    def application_didReceiveRemoteNotification_fetchCompletionHandler_(
        self, application, userInfo, completionHandler
    ) -> None:  # pragma: no cover
        App.app.uikit_application_didReceiveRemoteNotification_fetchCompletionHandler(
            application, userInfo, ObjCBlock(completionHandler, None, NSUInteger)
        )

    @objc_method
    def application_handleEventsForBackgroundURLSession_completionHandler_(
        self, application, identifier, completionHandler
    ) -> None:  # pragma: no cover
        App.app.uikit_application_handleEventsForBackgroundURLSession_completionHandler(
            application, str(identifier), ObjCBlock(completionHandler, None)
        )

    @objc_method
    def application_shouldAllowExtensionPointIdentifier_(
        self, application, extensionPointIdentifier
    ) -> bool:  # pragma: no cover
        return App.app.uikit_application_shouldAllowExtensionPointIdentifier(
            application, str(extensionPointIdentifier)
        )

    @objc_method
    def application_handlerForIntent_(
        self, application, intent
    ) -> ObjCInstance:  # pragma: no cover
        return App.app.uikit_application_handlerForIntent(application, intent)

    @objc_method
    def applicationShouldRequestHealthAuthorization_(
        self, application
    ) -> None:  # pragma: no cover
        App.app.uikit_applicationShouldRequestHealthAuthorization(application)

    @objc_method
    def application_shouldAutomaticallyLocalizeKeyCommands_(
        self, application
    ) -> bool:  # pragma: no cover
        return App.app.uikit_application_shouldAutomaticallyLocalizeKeyCommands(
            application
        )


class App:
    # iOS apps exit when the last window is closed
    CLOSE_ON_LAST_WINDOW = True
    # iOS doesn't have command line handling;
    # but saying it does shortcuts the default handling
    HANDLES_COMMAND_LINE = True

    def __init__(self, interface):
        self.interface = interface
        self.interface._impl = self

        # Native instance doesn't exist until the lifecycle completes.
        self.native = None

        # Add a reference for the PythonAppDelegate class to use.
        App.app = self

        self._exiting_presentation = False

        self.loop = RubiconEventLoop()

    def create(self):
        """Calls the startup method on the interface."""
        self.interface._startup()

    ######################################################################
    # Platform-specific app lifecycle hooks
    ######################################################################

    def uikit_application_willFinishLaunchingWithOptions(
        self, application, launchOptions
    ) -> bool:
        """Invoked by `application:willFinishLaunchingWithOptions:`.

        Returns `True` by default. The return value is passed back to iOS.
        """
        return True

    def uikit_application_didFinishLaunchingWithOptions(
        self, application, launchOptions
    ) -> bool:
        """Invoked by `application:didFinishLaunchingWithOptions:`.

        By default, this creates the app and shows the main window. An override
        must call the base implementation and return its result.
        """
        self.native = application
        # Follow changes to the user's preferred text size.
        NSNotificationCenter.defaultCenter.addObserver(
            application.delegate,
            selector=SEL("contentSizeCategoryDidChange:"),
            name=UIContentSizeCategoryDidChangeNotification,
            object=None,
        )
        self.create()
        self.interface.current_window.on_show()
        return True

    def uikit_applicationDidReceiveMemoryWarning(self, application):
        """Invoked by `applicationDidReceiveMemoryWarning:`. No-op by default."""

    def uikit_applicationSignificantTimeChange(self, application):
        """Invoked by `applicationSignificantTimeChange:`. No-op by default."""

    def uikit_applicationProtectedDataWillBecomeUnavailable(self, application):
        """Invoked by `applicationProtectedDataWillBecomeUnavailable:`. No-op by
        default."""

    def uikit_applicationProtectedDataDidBecomeAvailable(self, application):
        """Invoked by `applicationProtectedDataDidBecomeAvailable:`. No-op by
        default."""

    def uikit_applicationWillTerminate(self, application):
        """Invoked by `applicationWillTerminate:`. No-op by default."""

    def uikit_application_configurationForConnectingSceneSession_options(
        self, application, connectingSceneSession, options
    ):
        """Invoked by `application:configurationForConnectingSceneSession:options:`.

        By default, this returns a `UISceneConfiguration` whose delegate class is
        Toga's scene delegate. An override should call the base implementation
        and return (or modify) its result; without Toga's scene delegate, the
        main window is never shown.
        """
        configuration = UISceneConfiguration.alloc().initWithName_sessionRole_(
            "Default Configuration", UIWindowSceneSessionRoleApplication
        )
        configuration.delegateClass = PythonSceneDelegate
        return configuration

    def uikit_application_didDiscardSceneSessions(self, application, sceneSessions):
        """Invoked by `application:didDiscardSceneSessions:`. No-op by default."""

    def uikit_application_didRegisterForRemoteNotificationsWithDeviceToken(
        self, application, deviceToken
    ):
        """Invoked by `application:didRegisterForRemoteNotificationsWithDeviceToken:`.
        No-op by default."""

    def uikit_application_didFailToRegisterForRemoteNotificationsWithError(
        self, application, error
    ):
        """Invoked by `application:didFailToRegisterForRemoteNotificationsWithError:`.
        No-op by default."""

    def uikit_application_didReceiveRemoteNotification_fetchCompletionHandler(
        self, application, userInfo, completionHandler
    ):
        """Invoked by
        `application:didReceiveRemoteNotification:fetchCompletionHandler:`.

        `completionHandler` is a callable that must be called exactly once, with a
        `UIBackgroundFetchResult` value. By default, it is called with
        `UIBackgroundFetchResultNoData` (1).
        """
        completionHandler(1)

    def uikit_application_handleEventsForBackgroundURLSession_completionHandler(
        self, application, identifier, completionHandler
    ):
        """Invoked by
        `application:handleEventsForBackgroundURLSession:completionHandler:`.

        `identifier` is a `str`. `completionHandler` is a callable that must be
        called (with no arguments) once the session's events have been handled.
        By default, it is called immediately.
        """
        completionHandler()

    def uikit_application_shouldAllowExtensionPointIdentifier(
        self, application, extensionPointIdentifier
    ) -> bool:
        """Invoked by `application:shouldAllowExtensionPointIdentifier:`.

        `extensionPointIdentifier` is a `str`. Returns `True` by default, which
        allows all extension points, as iOS does when this method is not
        implemented.
        """
        return True

    def uikit_application_handlerForIntent(self, application, intent):
        """Invoked by `application:handlerForIntent:`.

        Returns `None` (no handler) by default.
        """

    def uikit_applicationShouldRequestHealthAuthorization(self, application):
        """Invoked by `applicationShouldRequestHealthAuthorization:`. No-op by
        default."""

    def uikit_application_shouldAutomaticallyLocalizeKeyCommands(
        self, application
    ) -> bool:
        """Invoked by `application:shouldAutomaticallyLocalizeKeyCommands:`.

        Returns `True` by default, as iOS does when this method is not
        implemented.
        """
        return True

    ######################################################################
    # Platform-specific scene lifecycle hooks
    ######################################################################

    def uikit_scene_willConnectToSession_options(
        self, delegate, scene, session, options
    ):
        """Invoked by `scene:willConnectToSession:options:`.

        By default, this attaches the main window to the scene, assigns it to the
        scene delegate's `window` property, and makes it key and visible. An
        override must call the base implementation.

        Unlike the other scene hooks, this also receives the `UIWindowSceneDelegate`
        instance as `delegate`, because the window must be assigned to it.
        """
        assert isinstance(scene, UIWindowScene), "iOS should provide UIWindowScene"

        # Associate pre-created single main window with the scene
        window = self.interface.current_window._impl.native
        window.windowScene = scene

        delegate.window = window
        window.makeKeyAndVisible()

    def uikit_sceneDidDisconnect(self, scene):
        """Invoked by `sceneDidDisconnect:`. No-op by default."""

    def uikit_scene_openURLContexts(self, scene, URLContexts):
        """Invoked by `scene:openURLContexts:`. No-op by default.

        iOS calls this when the app is asked to open one or more URLs (for
        example, a document sent from Files) while the scene is already
        connected. `URLContexts` is an `NSSet` of `UIOpenURLContext`. URLs that
        launch the app are instead in the `URLContexts` of the connection
        options passed to `uikit_scene_willConnectToSession_options()`.
        """

    def uikit_sceneDidBecomeActive(self, scene):
        """Invoked by `sceneDidBecomeActive:`.

        By default, this tells the main window it has gained focus. An override
        must call the base implementation.
        """
        self.interface.current_window.on_gain_focus()

    def uikit_sceneWillResignActive(self, scene):
        """Invoked by `sceneWillResignActive:`.

        By default, this tells the main window it has lost focus. An override must
        call the base implementation.
        """
        self.interface.current_window.on_lose_focus()

    def uikit_sceneDidEnterBackground(self, scene):
        """Invoked by `sceneDidEnterBackground:`.

        By default, this tells the main window it has been hidden. An override must
        call the base implementation.
        """
        self.interface.current_window.on_hide()

    def uikit_sceneWillEnterForeground(self, scene):
        """Invoked by `sceneWillEnterForeground:`.

        By default, this tells the main window it is being shown. An override must
        call the base implementation.
        """
        self.interface.current_window.on_show()

    def uikit_stateRestorationActivityForScene(self, scene):
        """Invoked by `stateRestorationActivityForScene:`.

        Returns `None` (nothing to restore) by default.
        """

    def uikit_scene_restoreInteractionStateWithUserActivity(
        self, scene, stateRestorationActivity
    ):
        """Invoked by `scene:restoreInteractionStateWithUserActivity:`. No-op by
        default."""

    def uikit_scene_willContinueUserActivityWithType(self, scene, userActivityType):
        """Invoked by `scene:willContinueUserActivityWithType:`. No-op by default.

        `userActivityType` is a `str`.
        """

    def uikit_scene_continueUserActivity(self, scene, userActivity):
        """Invoked by `scene:continueUserActivity:`. No-op by default."""

    def uikit_scene_didFailToContinueUserActivityWithType_error(
        self, scene, userActivityType, error
    ):
        """Invoked by `scene:didFailToContinueUserActivityWithType:error:`. No-op by
        default.

        `userActivityType` is a `str`.
        """

    def uikit_scene_didUpdateUserActivity(self, scene, userActivity):
        """Invoked by `scene:didUpdateUserActivity:`. No-op by default."""

    def uikit_windowScene_didUpdateCoordinateSpace_interfaceOrientation_traitCollection(
        self,
        windowScene,
        previousCoordinateSpace,
        previousInterfaceOrientation,
        previousTraitCollection,
    ):
        """Invoked by
        `windowScene:didUpdateCoordinateSpace:interfaceOrientation:traitCollection:`,
        when the scene's size, orientation or traits change. No-op by default.

        The arguments are the *previous* values; read the new ones from
        `windowScene`. `previousInterfaceOrientation` is an `int`
        (`UIInterfaceOrientation`).
        """

    def uikit_windowScene_didUpdateEffectiveGeometry(
        self, windowScene, previousEffectiveGeometry
    ):
        """Invoked by `windowScene:didUpdateEffectiveGeometry:` (iOS 26 and later).
        No-op by default."""

    def uikit_windowScene_performActionForShortcutItem_completionHandler(
        self, windowScene, shortcutItem, completionHandler
    ):
        """Invoked by `windowScene:performActionForShortcutItem:completionHandler:`,
        when the user picks a Home Screen quick action.

        `completionHandler` is a callable that must be called exactly once, with a
        `bool` saying whether the action was handled. By default, it is called
        with `False`.
        """
        completionHandler(False)

    def uikit_windowScene_userDidAcceptCloudKitShareWithMetadata(
        self, windowScene, cloudKitShareMetadata
    ):
        """Invoked by `windowScene:userDidAcceptCloudKitShareWithMetadata:`. No-op by
        default."""

    ######################################################################
    # Commands and menus
    ######################################################################

    def create_standard_commands(self):
        pass

    def create_menus(self):
        # No menus on an iOS app (for now)
        pass

    ######################################################################
    # App lifecycle
    ######################################################################

    def exit(self):  # pragma: no cover
        # Mobile apps can't be exited, but the entry point needs to exist
        pass

    def main_loop(self):
        # Main loop is non-blocking on iOS. The app loop is integrated with the
        # main iOS event loop, so this call will return; however, it will leave
        # the app in a state such that asyncio events will be scheduled on the
        # iOS event loop.
        self.loop.run_forever_cooperatively(lifecycle=iOSLifecycle())

    def set_icon(self, icon):
        # iOS apps don't have runtime icons, so this can't be invoked
        pass  # pragma: no cover

    def set_main_window(self, window):
        if window is None or window == toga.App.BACKGROUND:
            raise ValueError("Apps without main windows are not supported on iOS")

    ######################################################################
    # App resources
    ######################################################################

    def get_screens(self):
        return [ScreenImpl(UIScreen.mainScreen)]

    ######################################################################
    # App state
    ######################################################################

    def update_fonts(self):
        # The user has changed their preferred text size. The cached fonts were scaled
        # for the old size, so discard them, then reapply every widget's font so that
        # it's rebuilt at the new size and the layout is refreshed.
        toga.Font._clear_cache()
        for widget in self.interface.widgets:
            widget.style.apply("font_size")

    def get_dark_mode_state(self):
        # UIUserInterfaceStyle is an enum with the following values:
        # 0: Unspecified
        # 1: Light
        # 2: Dark
        return UIScreen.mainScreen.traitCollection.userInterfaceStyle == 2

    def get_high_contrast_state(self):
        # UIAccessibilityContrast is an enum with the following values:
        # -1: Unspecified
        # 0: Normal
        # 1: High (the "Increase Contrast" accessibility setting)
        return UIScreen.mainScreen.traitCollection.accessibilityContrast == 1

    ######################################################################
    # App capabilities
    ######################################################################

    def beep(self):
        # 1013 is a magic constant that is the "SMS RECEIVED 5" sound,
        # sounding like a single strike of a bell.
        av_foundation.AudioServicesPlayAlertSound(1013)

    def open_document(self, fileURL):  # pragma: no cover
        """Add a new document to this app."""

    def show_about_dialog(self):
        self.interface.factory.not_implemented("App.show_about_dialog()")

    ######################################################################
    # Cursor control
    ######################################################################

    def hide_cursor(self):
        # No-op; mobile doesn't support cursors
        pass

    def show_cursor(self):
        # No-op; mobile doesn't support cursors
        pass

    ######################################################################
    # Window control
    ######################################################################

    def get_current_window(self):
        # iOS only has a main window.
        return self.interface.main_window._impl

    def set_current_window(self, window):
        # iOS only has a main window, so this is a no-op
        pass
