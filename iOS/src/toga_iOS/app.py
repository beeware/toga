from rubicon.objc import SEL, objc_method, objc_property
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


class PythonAppDelegate(UIResponder):
    @objc_method
    def application_configurationForConnectingSceneSession_options_(
        self, application, connectingSceneSession, options
    ):
        configuration = UISceneConfiguration.alloc().initWithName_sessionRole_(
            "Default Configuration", UIWindowSceneSessionRoleApplication
        )
        configuration.delegateClass = PythonSceneDelegate
        return configuration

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
