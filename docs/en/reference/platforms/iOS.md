# iOS

The Toga backend for iOS is [`toga-iOS`](https://github.com/beeware/toga/tree/main/iOS).

## Prerequisites

`toga-iOS` requires iOS 12 or newer.

## Installation

`toga-iOS` must be manually installed into an iOS project; The recommended approach for deploying `toga-iOS` is to use [Briefcase](https://briefcase.readthedocs.org) to package your app.

## Implementation details

The `toga-iOS` backend uses the [UIKit Objective-C API](https://developer.apple.com/documentation/uikit).

The native APIs are accessed using [Rubicon Objective-C](https://rubicon-objc.readthedocs.io/).

## Platform-specific APIs

### App lifecycle hooks

iOS notifies an app of app-level lifecycle events (launch, memory warnings, termination, etc.) by calling methods on a `UIApplicationDelegate`. Toga's implementation of this delegate hands off each lifecycle method it receives to a same-named method on the iOS `App` implementation class, prefixed with `uikit_`. For example, the `applicationDidReceiveMemoryWarning:` notification is handled by `uikit_applicationDidReceiveMemoryWarning()` on the iOS App class.

An app can hook into a lifecycle event by defining a custom subclass of the iOS App implementation class, and registering it with [`toga.register_impl()`][toga.platform.register_impl]:

```python
import toga

if toga.backend == "toga_iOS":
    from toga_iOS.app import App as iOSApp

    @toga.register_impl("App")
    class MyiOSApp(iOSApp):
        def uikit_application_didFinishLaunchingWithOptions(
            self, application, launchOptions
        ):
            # ... custom logic before default Toga implementation ...
            result = super().uikit_application_didFinishLaunchingWithOptions(
                application, launchOptions
            )
            # ... custom logic after default Toga implementation ...
            return result
```

See [Registering implementations at runtime][register-impl-at-runtime] for more details.

Each hook receives the same arguments as the underlying delegate method (the `UIApplication` instance, plus any additional arguments). `uikit_application_didFinishLaunchingWithOptions()` already implements behavior required by Toga's cross-platform API (creating the app and showing the main window); if you override it, call the base implementation and return its result, as shown in the example above.

Toga uses the scene-based lifecycle, so iOS does not deliver the deprecated app-level activation and background notifications (such as `applicationDidBecomeActive:` or `applicationDidEnterBackground:`). Instead, iOS delivers them to each scene, as described below.

### Scene lifecycle hooks

Toga uses the scene-based lifecycle. Each Toga window is displayed by a `UIWindowScene`, and iOS notifies the app of that scene's events (activation, moving between the foreground and background, URLs sent to the app, changes to its size and orientation, etc.) by calling methods on a `UIWindowSceneDelegate`. Because a scene belongs to a window, Toga's scene delegate hands off each method it receives to a same-named method on the iOS **Window** implementation class (not the App), prefixed with `uikit_`. For example, `sceneDidEnterBackground:` is handled by `uikit_sceneDidEnterBackground()` on the window that the scene displays.

An app can hook into a scene event by subclassing the iOS window implementation class that it uses (on iOS, this is usually `MainWindow`), and registering it with [`toga.register_impl()`][toga.platform.register_impl]:

```python
import toga

if toga.backend == "toga_iOS":
    from toga_iOS.window import MainWindow as iOSMainWindow

    @toga.register_impl("MainWindow")
    class MyiOSMainWindow(iOSMainWindow):
        def uikit_scene_openURLContexts(self, scene, URLContexts):
            for context in URLContexts.allObjects():
                print("Asked to open", context.URL.absoluteString)
```

Each hook receives the same arguments as the underlying delegate method (the scene, plus any additional arguments). Some hooks implement behavior required by Toga's cross-platform API, and an override must call the base implementation:

* `uikit_scene_willConnectToSession_options()` attaches the window to the scene, replacing its `UIWindow` with one created for the scene, which is the first to hold the window's content (so `native` is a different object afterwards). It also receives the scene delegate as its first argument, so that the window can be assigned to the delegate's `window` property. URLs that launched the app are in the `URLContexts` of its `options`.
* `uikit_sceneDidBecomeActive()`, `uikit_sceneWillResignActive()`, `uikit_sceneWillEnterForeground()` and `uikit_sceneDidEnterBackground()` deliver the window's `on_gain_focus`, `on_lose_focus`, `on_show` and `on_hide` events.

Hooks whose delegate method takes a completion handler receive it as a Python callable, which must be called exactly once; the base implementations call it with a neutral value. Hooks that return a value to iOS return what iOS would assume if the method were not implemented.

iOS apps currently have a single window, so the scene that connects is bound to the main window. `preferredWindowingControlStyleForScene:` is not implemented, because implementing it at all changes how UIKit behaves, and it has no neutral default.

## Reference

<!-- rumdl-disable MD013 MD022 MD023 -->
::: toga_iOS.app.App
    options:
        show_root_heading: false
        show_root_toc_entry: false
        members:
            - uikit_application_willFinishLaunchingWithOptions
            - uikit_application_didFinishLaunchingWithOptions
            - uikit_applicationDidReceiveMemoryWarning
            - uikit_applicationSignificantTimeChange
            - uikit_applicationProtectedDataWillBecomeUnavailable
            - uikit_applicationProtectedDataDidBecomeAvailable
            - uikit_applicationWillTerminate

::: toga_iOS.window.Window
    options:
        show_root_heading: false
        show_root_toc_entry: false
        members:
            - uikit_scene_willConnectToSession_options
            - uikit_sceneDidDisconnect
            - uikit_scene_openURLContexts
            - uikit_sceneDidBecomeActive
            - uikit_sceneWillResignActive
            - uikit_sceneDidEnterBackground
            - uikit_sceneWillEnterForeground
            - uikit_stateRestorationActivityForScene
            - uikit_scene_restoreInteractionStateWithUserActivity
            - uikit_scene_willContinueUserActivityWithType
            - uikit_scene_continueUserActivity
            - uikit_scene_didFailToContinueUserActivityWithType_error
            - uikit_scene_didUpdateUserActivity
            - uikit_windowScene_didUpdateCoordinateSpace_interfaceOrientation_traitCollection
            - uikit_windowScene_didUpdateEffectiveGeometry
            - uikit_windowScene_performActionForShortcutItem_completionHandler
            - uikit_windowScene_userDidAcceptCloudKitShareWithMetadata
